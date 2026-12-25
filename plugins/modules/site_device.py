#!/usr/bin/python
# -*- coding: utf-8 -*-
# pyright: reportArgumentType=false
"""
Assign FortiPortal VDOM devices to a site.

input:
- fortiportal_host (str): FortiPortal host address
- fortiportal_username (str): FortiPortal username
- fortiportal_password (str): FortiPortal password
- org_id (int): FortiPortal organization ID
- site_id (int): FortiPortal site ID
- device_name (str): FortiGate name used to filter available VDOMs

output:
- result (dict): Ansible JSON response with changed status, assigned device IDs, and message
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.netauto.fortiportal.plugins.module_utils.client import (
    FortiPortalClient,
    common_argument_spec,
    connection_options,
)
from typing import Optional, List
import requests  # type: ignore[reportMissingModuleSource]
import time

DOCUMENTATION = r"""
---
module: site_device
short_description: Assign FortiPortal VDOM devices to a site
description:
- Assign FortiPortal VDOM devices to a site.
version_added: 1.0.0
options:
  org_id:
    description:
    - FortiPortal organization ID.
    required: true
    type: int
  site_id:
    description:
    - FortiPortal site ID.
    required: true
    type: int
  device_name:
    description:
    - Value used for device name.
    type: str
    default: ''
  poll_retries:
    description:
    - Maximum count of attempts to wait for matching VDOMs.
    type: int
    default: 30
  poll_delay:
    description:
    - Seconds to wait between availability requests.
    type: int
    default: 10
author:
- Mayuran Asairatnam
extends_documentation_fragment:
- netauto.fortiportal.connection
"""

EXAMPLES = r"""
- name: attach available firewall vdoms to a site
  netauto.fortiportal.site_device:
    fortiportal_host: "portal.example.com"
    fortiportal_username: "{{ fortiportal_username }}"
    fortiportal_password: "{{ fortiportal_password }}"
    org_id: "{{ org_result.org_id }}"
    site_id: "{{ site_result.site_id }}"
    device_name: "{{ hostvars['fwaas-fmg-001'].devicename | default('') }}"
"""

RETURN = r"""
device_ids:
  description: Device ids.
  returned: always
  type: list
message:
  description: Message.
  returned: always
  type: str
"""


class FortiPortal(FortiPortalClient):
    """
    FortiPortal API client for device and VDOM management.
    """

    def get_site_name(self, customer_id: int, site_id: int) -> Optional[str]:
        """
        Get site name for a specific customer + site ID.
        """

        url = f"https://{self.host}/fpc/v1/api/device/site/customer/{customer_id}/"

        try:
            r = self.session.get(url, headers=self._auth_headers())

            if r.ok:
                for site in r.json().get("data", {}).get("results", []):
                    if site.get("id") == site_id:
                        return site.get("name")

            return None

        except requests.exceptions.RequestException:
            return None


def get_available_vdoms(
    fpt: FortiPortal,
    org_id: int,
    site_id: int,
    device_name: str,
    poll_retries: int,
    poll_delay: int,
) -> Optional[dict]:
    """
    Get VDOM list and filter for a specific FortiGate.
    """

    url = f"https://{fpt.host}/fpc/v1/api/device/vdom/site/available/"
    params = {"customerId": org_id, "siteId": site_id}

    for attempt in range(1, poll_retries + 1):
        try:
            r = fpt.session.get(
                url,
                params=params,
                headers=fpt._auth_headers(),
            )

            if r.ok:
                all_vdoms = r.json().get("data", {}).get("results", [])
                filtered = [
                    v
                    for v in all_vdoms
                    if not device_name or v.get("fortigate_name") == device_name
                ]
                if filtered:
                    return {"data": {"results": filtered}}
            else:
                pass
        except (requests.exceptions.RequestException, ValueError):
            pass

        if attempt < poll_retries:
            time.sleep(poll_delay)

    return {"data": {"results": []}}


def extract_device_ids(vdom_response: dict) -> List[int]:
    """
    Extract device IDs from VDOM response.
    """

    return [entry["id"] for entry in vdom_response.get("data", {}).get("results", [])]


def update_site_devices(
    fpt: FortiPortal,
    site_name: str,
    site_id: int,
    customer_id: int,
    device_ids: List[int],
) -> None:
    """
    Assign devices to site via PUT.
    """

    url = f"https://{fpt.host}/fpc/v1/api/device/site/{site_id}/"

    payload = {
        "customerId": customer_id,
        "name": site_name,
        "vdoms": device_ids,
        "aps": [],
        "switches": [],
    }

    r = fpt.session.put(
        url,
        json=payload,
        headers=fpt._auth_headers(),
    )

    r.raise_for_status()


def main() -> None:
    # Define Ansible module inputs.
    module_args = dict(
        **common_argument_spec(),
        org_id=dict(type="int", required=True),
        site_id=dict(type="int", required=True),
        device_name=dict(type="str", required=False, default=""),
        poll_retries=dict(type="int", required=False, default=30),
        poll_delay=dict(type="int", required=False, default=10),
    )

    result = dict(
        changed=False,
        device_ids=[],
        message="",
    )

    module = AnsibleModule(argument_spec=module_args, supports_check_mode=False)

    fortiportal_host = module.params["fortiportal_host"]
    fortiportal_username = module.params["fortiportal_username"]
    fortiportal_password = module.params["fortiportal_password"]
    org_id = module.params["org_id"]
    site_id = module.params["site_id"]
    device_name = module.params["device_name"]
    poll_retries = module.params["poll_retries"]
    poll_delay = module.params["poll_delay"]

    if poll_retries < 1:
        module.fail_json(msg="poll_retries must be at least 1", **result)
    if poll_delay < 0:
        module.fail_json(msg="poll_delay must be at least 0", **result)

    fpt = None
    try:
        fpt = FortiPortal(
            host=fortiportal_host, **connection_options(module)
        )

        # Login is required before site lookup and VDOM assignment.
        token = fpt.login(fortiportal_username, fortiportal_password)
        if not token:
            module.fail_json(msg="Login failed", **result)

        site_name = fpt.get_site_name(org_id, site_id)
        if not site_name:
            module.fail_json(msg="Could not retrieve site name", **result)

        vdom_data = get_available_vdoms(
            fpt,
            org_id,
            site_id,
            device_name,
            poll_retries,
            poll_delay,
        )
        if vdom_data and site_name:
            # Convert the filtered VDOM response into FortiPortal device IDs.
            device_ids = extract_device_ids(vdom_data)
            result["device_ids"] = [str(d) for d in device_ids]

            if device_ids:
                update_site_devices(fpt, site_name, site_id, org_id, device_ids)
                result["changed"] = True
                result["message"] = (
                    f"Assigned {len(device_ids)} devices to site {site_id}"
                )
            else:
                module.fail_json(msg="No VDOM devices found", **result)
        else:
            module.fail_json(msg="Could not retrieve VDOM data", **result)

        module.exit_json(**result)

    except Exception as e:
        module.fail_json(msg=f"Error: {str(e)}", **result)
    finally:
        if fpt is not None:
            fpt.logout()


if __name__ == "__main__":
    main()
