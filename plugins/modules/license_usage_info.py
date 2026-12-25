#!/usr/bin/python
# -*- coding: utf-8 -*-
# pyright: reportArgumentType=false
"""
Read FortiPortal license and system widget utilization.

input:
- fortiportal_host (str): FortiPortal host address
- fortiportal_username (str): FortiPortal username
- fortiportal_password (str): FortiPortal password

output:
- result (dict): Ansible JSON response with changed status and FortiPortal widget values
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.netauto.fortiportal.plugins.module_utils.client import (
    FortiPortalClient,
    common_argument_spec,
    connection_options,
)
from typing import Optional

DOCUMENTATION = r"""
---
module: license_usage_info
short_description: Read FortiPortal license and system widget utilization
description:
- Read FortiPortal license and system widget utilization.
version_added: 1.0.0
options: {}
author:
- Mayuran Asairatnam
extends_documentation_fragment:
- netauto.fortiportal.connection
"""

EXAMPLES = r"""
- name: retrieve current portal license statistics
  netauto.fortiportal.license_usage_info:
    fortiportal_host: "{{ fortiportal_host }}"
    fortiportal_username: "{{ fortiportal_username }}"
    fortiportal_password: "{{ fortiportal_password }}"
"""

RETURN = r"""
message:
  description: Message.
  returned: always
  type: str
firewall_license_status:
  description: Firewall license status.
  returned: always
  type: dict
endpoint_license_status:
  description: Endpoint license status.
  returned: always
  type: dict
device_distribution:
  description: Device distribution.
  returned: always
  type: dict
fortimanager_status:
  description: Fortimanager status.
  returned: always
  type: dict
fortianalyzer_status:
  description: Fortianalyzer status.
  returned: always
  type: dict
top_organizations:
  description: Top organizations.
  returned: always
  type: list
widget:
  description: Widget.
  returned: always
  type: dict
"""


class FortiPortal(FortiPortalClient):
    """
    FortiPortal API client for license widget lookup.
    """

    def _ensure_csrf_and_session(self) -> None:
        """
        Ensure CSRF and session cookies are available.
        """

        self._update_cookies()
        if self.csrftoken and self.sessionid:
            return

        # Visit the dashboard page to initialize browser-style CSRF/session cookies.
        url = f"https://{self.host}/fpc/app/provider/dashboard"
        self.session.get(url, headers=self._auth_headers(include_csrf=False))
        self._update_cookies()

    def get_system_information_widget(self) -> Optional[dict]:
        """
        Read FortiPortal system information widget.
        """

        self._ensure_csrf_and_session()
        url = f"https://{self.host}/fpc/v1/api/system/information/widget/"
        resp = self.session.get(url, headers=self._auth_headers())

        if resp.status_code != 200:
            return None

        data = resp.json()
        return data.get("data", data)


def main():
    """
    Run the Ansible module for FortiPortal license widget lookup.
    """

    module_args = dict(
        **common_argument_spec(),
    )

    result = dict(
        changed=False,
        message="",
        firewall_license_status={},
        endpoint_license_status={},
        device_distribution={},
        fortimanager_status={},
        fortianalyzer_status={},
        top_organizations=[],
        widget={},
    )

    module = AnsibleModule(
        argument_spec=module_args,
        supports_check_mode=True,
    )

    fpt = FortiPortal(
        host=module.params["fortiportal_host"],
        **connection_options(module),
    )

    try:
        # Authenticate with FortiPortal before reading the dashboard widget.
        token = fpt.login(
            username=module.params["fortiportal_username"],
            password=module.params["fortiportal_password"],
        )
        if not token:
            module.fail_json(msg="Login failed", **result)
        widget = fpt.get_system_information_widget()
        if widget is None:
            module.fail_json(
                msg="FortiPortal system information widget could not be read", **result
            )

        result["widget"] = widget
        result["firewall_license_status"] = widget.get("firewall_license_status", {})
        result["endpoint_license_status"] = widget.get("endpoint_license_status", {})
        result["device_distribution"] = widget.get("device_distribution", {})
        result["fortimanager_status"] = widget.get("fortimanager_status", {})
        result["fortianalyzer_status"] = widget.get("fortianalyzer_status", {})
        result["top_organizations"] = widget.get("top_organizations", [])
        result["message"] = "FortiPortal system information widget returned"
    except Exception as e:
        module.fail_json(msg=f"Error: {str(e)}", **result)
    finally:
        fpt.logout()

    module.exit_json(**result)


if __name__ == "__main__":
    main()
