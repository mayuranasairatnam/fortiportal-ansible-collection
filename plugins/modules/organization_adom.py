#!/usr/bin/python
# -*- coding: utf-8 -*-
# pyright: reportArgumentType=false
"""
Assign a FortiPortal ADOM to an organization.

input:
- fortiportal_host (str): FortiPortal host address
- fortiportal_username (str): FortiPortal username
- fortiportal_password (str): FortiPortal password
- adom_name (str): ADOM name to find
- org_id (int): Organization ID that receives the ADOM assignment

output:
- result (dict): Ansible JSON response with changed status, ADOM ID, and message
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.netauto.fortiportal.plugins.module_utils.client import (
    FortiPortalClient,
    common_argument_spec,
    connection_options,
)
from typing import Any, Dict, Optional, List, cast
import requests  # type: ignore[reportMissingModuleSource]

DOCUMENTATION = r"""
---
module: organization_adom
short_description: Assign a FortiPortal ADOM to an organization
description:
- Assign a FortiPortal ADOM to an organization.
version_added: 1.0.0
options:
  adom_name:
    description:
    - Value used for adom name.
    required: true
    type: str
  org_id:
    description:
    - FortiPortal organization ID.
    required: true
    type: int
author:
- Mayuran Asairatnam
extends_documentation_fragment:
- netauto.fortiportal.connection
"""

EXAMPLES = r"""
- name: link a management domain to an organization
  netauto.fortiportal.organization_adom:
    fortiportal_host: "portal.example.com"
    fortiportal_username: "{{ fortiportal_username }}"
    fortiportal_password: "{{ fortiportal_password }}"
    adom_name: "{{ customerid }}"
    org_id: "{{ org_result.org_id }}"
"""

RETURN = r"""
adom_id:
  description: Adom id.
  returned: always
  type: str
message:
  description: Message.
  returned: always
  type: str
"""


class FortiPortal(FortiPortalClient):
    """
    FortiPortal API client for ADOM and organization management.
    """

    def get_adoms(self) -> Optional[List]:
        """
        Retrieve ADOM list from FortiPortal.
        """

        if not self.api_token:
            return None

        url = f"https://{self.host}/fpc/v1/api/device/adom/"

        try:
            r = self.session.get(url, headers=self._auth_headers())

            if r.ok:
                return r.json().get("data", {}).get("results", [])

            return None

        except requests.exceptions.RequestException:
            return None

    def find_adom(self, name: str) -> Optional[int]:
        """
        Find ADOM ID by name.
        """

        adoms = self.get_adoms()

        if not adoms:
            return None

        for adom in adoms:
            if adom.get("name", "").lower() == name.lower():
                return adom["id"]

        return None

    def assign_adom_to_org(self, adom_id: int, org_id: int) -> bool:
        """
        Assign ADOM to an organization.
        """

        if not self.api_token:
            return False

        url = f"https://{self.host}/fpc/v1/api/device/adom/customer/{org_id}/"

        payload = {"adoms": [adom_id]}

        try:
            r = self.session.post(url, json=payload, headers=self._auth_headers())

            if r.ok:
                return True

            return False

        except requests.exceptions.RequestException:
            return False


def main() -> None:
    # Define Ansible module inputs.
    module_args = dict(
        **common_argument_spec(),
        adom_name=dict(type="str", required=True),
        org_id=dict(type="int", required=True),
    )

    result = dict(
        changed=False,
        adom_id=None,
        message="",
    )

    module = AnsibleModule(argument_spec=module_args, supports_check_mode=False)

    params = cast(Dict[str, Any], module.params)
    fortiportal_host = str(params.get("fortiportal_host", ""))
    fortiportal_username = str(params.get("fortiportal_username", ""))
    fortiportal_password = str(params.get("fortiportal_password", ""))
    adom_name = str(params.get("adom_name", ""))
    org_id = int(params.get("org_id", 0))

    fpt = None
    try:
        fpt = FortiPortal(
            host=fortiportal_host, **connection_options(module)
        )

        # Login is required before ADOM lookup or assignment.
        token = fpt.login(fortiportal_username, fortiportal_password)
        if not token:
            module.fail_json(msg="Login failed", **result)

        adom_id = fpt.find_adom(adom_name)
        if adom_id:
            result["adom_id"] = str(adom_id)
            # Assign the resolved ADOM ID to the requested organization.
            success = fpt.assign_adom_to_org(adom_id, org_id)
            if success:
                result["changed"] = True
                result["message"] = (
                    f"ADOM '{adom_name}' (ID: {adom_id}) assigned to organization {org_id}"
                )
            else:
                module.fail_json(msg="Failed to assign ADOM to organization", **result)
        else:
            module.fail_json(msg=f"ADOM '{adom_name}' not found", **result)

        module.exit_json(**result)

    except Exception as e:
        module.fail_json(msg=f"Error: {str(e)}", **result)
    finally:
        if fpt is not None:
            fpt.logout()


if __name__ == "__main__":
    main()
