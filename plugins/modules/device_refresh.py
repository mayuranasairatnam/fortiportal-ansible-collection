#!/usr/bin/python
# -*- coding: utf-8 -*-
# pyright: reportArgumentType=false
"""
Trigger FortiPortal FortiManager and FortiAnalyzer polls.

input:
- fortiportal_host (str): FortiPortal host address
- fortiportal_username (str): FortiPortal username
- fortiportal_password (str): FortiPortal password
- fortimanager_id (int): FortiManager ID to poll
- fortianalyzer_id (int): FortiAnalyzer ID to poll

output:
- result (dict): Ansible JSON response with changed status and message
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.netauto.fortiportal.plugins.module_utils.client import (
    FortiPortalClient,
    common_argument_spec,
    connection_options,
)
from typing import Optional
import requests  # type: ignore[reportMissingModuleSource]

DOCUMENTATION = r"""
---
module: device_refresh
short_description: Trigger FortiPortal FortiManager and FortiAnalyzer polls
description:
- Trigger FortiPortal FortiManager and FortiAnalyzer polls in one run.
version_added: 1.0.0
options:
  fortimanager_id:
    description:
    - Value used for fortimanager id.
    type: int
    required: true
  fortianalyzer_id:
    description:
    - Value used for FortiAnalyzer ID.
    type: int
    required: true
author:
- Mayuran Asairatnam
extends_documentation_fragment:
- netauto.fortiportal.connection
"""

EXAMPLES = r"""
- name: request inventory updates from both backend systems
  netauto.fortiportal.device_refresh:
    fortiportal_host: "{{ fortiportal_host }}"
    fortiportal_username: "{{ fortiportal_username }}"
    fortiportal_password: "{{ fortiportal_password }}"
    fortimanager_id: "{{ fortimanager_id }}"
    fortianalyzer_id: "{{ fortianalyzer_id }}"
"""

RETURN = r"""
message:
  description: Message.
  returned: always
  type: str
polls:
  description: Polls.
  returned: always
  type: dict
"""


class FortiPortal(FortiPortalClient):
    """
    FortiPortal API client for device polling with session authentication.
    """

    def _auth_headers(
        self,
        include_csrf: bool = True,
        device_type: str = "fortimanager",
    ) -> dict:
        """
        Build headers for authenticated API requests.
        """

        headers = {
            "Authorization": f"Token {self.api_token}",
            "Content-Type": "application/json",
            "Referer": f"https://{self.host}/fpc/app/provider/devices/{device_type}",
            "Origin": f"https://{self.host}",
        }
        if include_csrf and self.csrftoken:
            headers["X-CSRFToken"] = self.csrftoken
        return headers

    def _ensure_csrf_and_session(self) -> None:
        """
        Ensure CSRF and session cookies are present.
        """

        # Try reading existing cookies first.
        self._update_cookies()
        if self.csrftoken and self.sessionid:
            return

        # Visit the app page to trigger cookie creation with token authentication.
        url = f"https://{self.host}/fpc/app/provider/devices/fortimanager"
        self.session.get(url, headers=self._auth_headers(include_csrf=False))
        self._update_cookies()

    def device_poll(
        self,
        device_type: str,
        device_id: int,
    ) -> Optional[requests.Response]:
        """
        Trigger a FortiPortal device poll using dynamic cookies and CSRF.
        """

        if not self.api_token:
            return None

        # Make sure CSRF and session cookies are available before polling.
        self._ensure_csrf_and_session()

        url = f"https://{self.host}/fpc/v1/api/device/{device_type}/poll/"

        payload = {"id": device_id}

        try:
            r = self.session.post(
                url,
                json=payload,
                headers=self._auth_headers(
                    include_csrf=True,
                    device_type=device_type,
                ),
            )
            return r
        except requests.exceptions.RequestException:
            return None


def main() -> None:
    # Define Ansible module inputs.
    module_args = dict(
        **common_argument_spec(),
        fortimanager_id=dict(type="int", required=True),
        fortianalyzer_id=dict(type="int", required=True),
    )

    result = dict(
        changed=False,
        message="",
        polls={},
    )

    module = AnsibleModule(argument_spec=module_args, supports_check_mode=False)

    fortiportal_host = module.params["fortiportal_host"]
    fortiportal_username = module.params["fortiportal_username"]
    fortiportal_password = module.params["fortiportal_password"]
    fortimanager_id = module.params["fortimanager_id"]
    fortianalyzer_id = module.params["fortianalyzer_id"]

    fp = None
    try:
        fp = FortiPortal(
            host=fortiportal_host, **connection_options(module)
        )

        # Login once before triggering both device polls.
        token = fp.login(username=fortiportal_username, password=fortiportal_password)
        if not token:
            module.fail_json(msg="Login failed", **result)

        poll_targets = {
            "fortimanager": fortimanager_id,
            "fortianalyzer": fortianalyzer_id,
        }
        failed_polls = []

        for device_type, device_id in poll_targets.items():
            response = fp.device_poll(
                device_type=device_type,
                device_id=device_id,
            )
            result["polls"][device_type] = {
                "id": device_id,
                "status_code": response.status_code if response is not None else None,
                "response": response.text if response is not None else "",
            }
            if response is None or not response.ok:
                failed_polls.append(device_type)
            else:
                result["changed"] = True

        if failed_polls:
            module.fail_json(
                msg=f"FortiPortal poll failed for: {', '.join(failed_polls)}",
                **result,
            )

        result["changed"] = True
        result["message"] = (
            f"FortiManager {fortimanager_id} and "
            f"FortiAnalyzer {fortianalyzer_id} polls successful"
        )
        module.exit_json(**result)

    except Exception as e:
        module.fail_json(msg=f"Error: {str(e)}", **result)
    finally:
        if fp is not None:
            fp.logout()


if __name__ == "__main__":
    main()
