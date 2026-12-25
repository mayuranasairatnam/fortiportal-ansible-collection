#!/usr/bin/python
# -*- coding: utf-8 -*-
"""
Assign FortiPortal reports to an organization by report name.

input:
- fortiportal_host (str): FortiPortal host address
- fortiportal_username (str): FortiPortal username
- fortiportal_password (str): FortiPortal password
- org_id (int): FortiPortal organization ID
- report_names (list[str]): Names of reports to assign

output:
- result (dict): Ansible JSON response with assignment state, report IDs,
  report names, and a result message
"""

from typing import Any, Dict, List, Optional, cast

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.netauto.fortiportal.plugins.module_utils.client import (
    FortiPortalClient,
    common_argument_spec,
    connection_options,
)

DOCUMENTATION = r"""
---
module: organization_report
short_description: Assign FortiPortal reports by name
description:
- Resolves FortiPortal report names to their internal IDs.
- Assigns the selected reports to an organization.
options:
  org_id:
    description:
    - FortiPortal organization ID.
    required: true
    type: int
  report_names:
    description:
    - Exact names of the reports to assign.
    required: true
    type: list
    elements: str
author:
- Mayuran Asairatnam
version_added: 1.0.0
extends_documentation_fragment:
- netauto.fortiportal.connection
"""


EXAMPLES = r"""
- name: configure report templates for an organization
  netauto.fortiportal.organization_report:
    fortiportal_host: "portal.example.com"
    fortiportal_username: "{{ fortiportal_username }}"
    fortiportal_password: "{{ fortiportal_password }}"
    org_id: "{{ org_result.org_id }}"
    report_names:
      - VPN Report
      - Threat Report
      - 360 Security Report
"""


RETURN = r"""
{}
"""


class FortiPortal(FortiPortalClient):
    """
    FortiPortal API client for report assignment.
    """

    def _auth_headers(
        self,
        org_id: Optional[int] = None,
        include_csrf: bool = False,
    ) -> Dict[str, str]:
        """
        Build authenticated FortiPortal API headers.
        """

        referer = f"https://{self.host}/"
        if org_id is not None:
            referer = (
                f"https://{self.host}/fpc/app/provider/"
                f"organizations/{org_id}/edit/reports"
            )

        headers = {
            "Authorization": f"Token {self.api_token}",
            "Content-Type": "application/json",
            "Referer": referer,
            "Origin": f"https://{self.host}",
        }
        csrf_token = self.session.cookies.get("__Host-csrftoken")
        if include_csrf and csrf_token:
            headers["X-CSRFToken"] = csrf_token
        return headers

    def get_reports(self, org_id: int) -> List[Dict[str, Any]]:
        """
        Retrieve reports available to a FortiPortal organization.
        """

        response = self.session.get(
            f"https://{self.host}/fpc/v1/api/device/report/{org_id}/",
            headers=self._auth_headers(org_id=org_id),
        )
        if not response.ok:
            raise RuntimeError(
                f"Report lookup failed with HTTP {response.status_code}: "
                f"{response.text}"
            )
        return cast(
            List[Dict[str, Any]],
            response.json().get("data", {}).get("results", []),
        )

    def initialize_report_session(self, org_id: int) -> None:
        """
        Initialize FortiPortal session cookies for report assignment.
        """

        self.session.get(
            (
                f"https://{self.host}/fpc/app/provider/"
                f"organizations/{org_id}/edit/reports"
            ),
            headers=self._auth_headers(org_id=org_id),
        )

    def assign_reports(self, org_id: int, report_ids: List[int]) -> None:
        """
        Assign resolved report IDs to a FortiPortal organization.
        """

        self.initialize_report_session(org_id)
        if not self.session.cookies.get("__Host-csrftoken"):
            raise RuntimeError(
                "FortiPortal did not provide a CSRF token for report assignment"
            )
        response = self.session.post(
            f"https://{self.host}/fpc/v1/api/device/report/assign/",
            json={
                "customerId": org_id,
                "reports": report_ids,
            },
            headers=self._auth_headers(
                org_id=org_id,
                include_csrf=True,
            ),
        )
        if not response.ok:
            raise RuntimeError(
                f"Report assignment failed with HTTP {response.status_code}: "
                f"{response.text}"
            )


def resolve_reports(
    reports: List[Dict[str, Any]],
    requested_names: List[str],
) -> List[Dict[str, Any]]:
    """
    Resolve requested report names case-insensitively and exactly.
    """

    resolved: List[Dict[str, Any]] = []
    missing_names: List[str] = []
    ambiguous_names: List[str] = []

    for requested_name in requested_names:
        matches = [
            report
            for report in reports
            if str(report.get("name", "")).casefold() == requested_name.casefold()
        ]
        if not matches:
            missing_names.append(requested_name)
        elif len(matches) > 1:
            ambiguous_names.append(requested_name)
        else:
            resolved.append(matches[0])

    if missing_names:
        raise ValueError(f"Reports not found: {', '.join(missing_names)}")
    if ambiguous_names:
        raise ValueError(f"Report names are ambiguous: {', '.join(ambiguous_names)}")

    return resolved


def main() -> None:
    """
    Run the FortiPortal report assignment Ansible module.
    """

    module = AnsibleModule(
        argument_spec={
            **common_argument_spec(),
            "org_id": {"type": "int", "required": True},
            "report_names": {
                "type": "list",
                "elements": "str",
                "required": True,
            },
        },
        supports_check_mode=True,
    )

    params = cast(Dict[str, Any], module.params)
    org_id = int(params["org_id"])
    requested_names = list(dict.fromkeys(params["report_names"]))
    result: Dict[str, Any] = {
        "changed": False,
        "report_ids": [],
        "assigned_reports": requested_names,
        "message": "",
    }

    if not requested_names:
        module.fail_json(
            msg="report_names must contain at least one report name",
            **result,
        )

    client = FortiPortal(
        host=str(params["fortiportal_host"]),
        **connection_options(module),
    )

    try:
        if not client.login(
            username=str(params["fortiportal_username"]),
            password=str(params["fortiportal_password"]),
        ):
            module.fail_json(msg="FortiPortal login failed", **result)

        available_reports = client.get_reports(org_id)
        selected_reports = resolve_reports(
            available_reports,
            requested_names,
        )
        selected_ids = [int(report["id"]) for report in selected_reports]
        current_ids = [
            int(report["id"])
            for report in available_reports
            if org_id in report.get("customer", [])
        ]

        result["report_ids"] = selected_ids
        result["changed"] = set(selected_ids) != set(current_ids)

        if result["changed"] and not module.check_mode:
            client.assign_reports(org_id, selected_ids)

        result["message"] = (
            f"Reports assigned to organization {org_id}"
            if result["changed"]
            else f"Reports already assigned to organization {org_id}"
        )
        client.logout()
        module.exit_json(**result)
    except Exception as error:
        client.logout()
        module.fail_json(msg=str(error), **result)


if __name__ == "__main__":
    main()
