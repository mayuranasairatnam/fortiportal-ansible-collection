#!/usr/bin/python
# -*- coding: utf-8 -*-
# pyright: reportArgumentType=false
"""
Create FortiPortal organizations or delete them when they are empty.

input:
- fortiportal_host (str): FortiPortal host address
- fortiportal_username (str): FortiPortal username
- fortiportal_password (str): FortiPortal password
- state (str): Desired organization state, present or absent
- customer_name (str): Organization name used for lookup and creation
- org_ids (list[int]): Optional organization IDs used for deletion
- fortimanager_id (int): FortiManager ID assigned during creation

output:
- result (dict): Ansible JSON response with changed status, organization ID, deleted IDs, and message
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.netauto.fortiportal.plugins.module_utils.client import (
    FortiPortalClient,
    common_argument_spec,
    connection_options,
)
from typing import Optional, List
import requests  # type: ignore[reportMissingModuleSource]

DOCUMENTATION = r"""
---
module: organization
short_description: Manage FortiPortal organizations
description:
- Creates a FortiPortal organization when C(state=present).
- Looks up an organization ID by name when C(state=lookup).
- Deletes selected organizations when C(state=absent), but only when they have no sites or only sites
  without VDOMs.
- Supports check mode for creation and deletion.
version_added: 1.0.0
options:
  state:
    description:
    - Desired organization state.
    - C(absent) removes the organization only when it is empty.
    choices:
    - present
    - lookup
    - absent
    default: present
    type: str
  customer_name:
    description:
    - Organization name used for lookup and creation.
    - Required when I(state=present) or I(state=lookup).
    - Can be used instead of I(org_ids) when I(state=absent).
    type: str
  org_ids:
    description:
    - Organization IDs to inspect and delete when empty.
    - Used only when I(state=absent).
    type: list
    elements: int
    default: []
  fortimanager_id:
    description:
    - FortiManager ID assigned to a newly created organization.
    - Required when I(state=present); no default ID is assumed.
    type: int
author:
- Mayuran Asairatnam
extends_documentation_fragment:
- netauto.fortiportal.connection
"""

EXAMPLES = r"""
- name: resolve an organization identifier from its customer name
  netauto.fortiportal.organization:
    fortiportal_host: "portal.example.com"
    fortiportal_username: "{{ fortiportal_username }}"
    fortiportal_password: "{{ fortiportal_password }}"
    customer_name: "{{ customerid | string }}"
    state: lookup

- name: delete organizations without assigned vdoms
  netauto.fortiportal.organization:
    fortiportal_host: "portal.example.com"
    fortiportal_username: "{{ fortiportal_username }}"
    fortiportal_password: "{{ fortiportal_password }}"
    org_ids: ["{{ org_lookup.org_id | int }}"]
    state: absent

- name: ensure a customer organization exists
  netauto.fortiportal.organization:
    fortiportal_host: "portal.example.com"
    fortiportal_username: "{{ fortiportal_username }}"
    fortiportal_password: "{{ fortiportal_password }}"
    customer_name: "{{ customerid }}"
    fortimanager_id: "{{ fortimanager_id }}"
    state: present
"""

RETURN = r"""
org_id:
  description: Org id.
  returned: always
  type: str
deleted_org_ids:
  description: Deleted org ids.
  returned: always
  type: list
skipped_org_ids_not_empty:
  description: Skipped org ids not empty.
  returned: always
  type: list
users_updated:
  description: Users updated.
  returned: always
  type: list
users_deleted:
  description: Users deleted.
  returned: always
  type: list
message:
  description: Message.
  returned: always
  type: str
"""


class FortiPortal(FortiPortalClient):
    """
    FortiPortal API client for managing and deleting empty organizations.
    """

    def _ensure_csrf_and_session(self):
        """
        Ensure CSRF and session tokens are available by visiting a protected page.
        """

        if not self.csrftoken or not self.sessionid:
            visit_url = f"https://{self.host}/fpc/app/provider/devices/fortimanager/"
            self.session.get(visit_url, headers=self._auth_headers(include_csrf=False))
            self._update_cookies()

    def get_organization_sites(self, org_id: int) -> Optional[List[dict]]:
        """
        Get all sites for an organization.
        """

        self._ensure_csrf_and_session()
        url = f"https://{self.host}/fpc/v1/api/device/site/list/customer/{org_id}/"
        r = self.session.get(url, headers=self._auth_headers())
        r.raise_for_status()
        return r.json().get("data", {}).get("results", [])

    def get_organizations(self) -> List[dict]:
        """
        Return all organizations visible to the authenticated account.
        """

        self._ensure_csrf_and_session()
        url = f"https://{self.host}/fpc/v1/api/account/organizations/"
        response = self.session.get(url, headers=self._auth_headers())
        response.raise_for_status()
        return response.json().get("data", {}).get("results", [])

    def get_organization(self, customer_name: str) -> Optional[dict]:
        """
        Return an organization matched by case-insensitive name.
        """

        normalized_name = customer_name.casefold()
        return next(
            (
                organization
                for organization in self.get_organizations()
                if str(organization.get("name", "")).casefold() == normalized_name
            ),
            None,
        )

    def create_organization(self, customer_name: str, fortimanager_id: int) -> dict:
        """
        Create an organization and return the decoded API response.
        """

        self._ensure_csrf_and_session()
        url = f"https://{self.host}/fpc/v1/api/account/organizations/"
        payload = {
            "name": customer_name,
            "email": f"{customer_name}@example.com",
            "fortiManager": fortimanager_id,
        }
        response = self.session.post(url, json=payload, headers=self._auth_headers())
        response.raise_for_status()
        return response.json()

    def is_org_empty(self, org_id: int) -> bool:
        """
        Check if an organization has no sites or only empty sites with no VDOMs.
        """

        sites = self.get_organization_sites(org_id)
        if not sites:
            return True
        return all(not s.get("vdoms") for s in sites)

    def list_users(self) -> List[dict]:
        """
        Return all FortiPortal multi-organization users.
        """

        self._ensure_csrf_and_session()
        users: List[dict] = []
        start = 0
        page_size = 100
        while True:
            url = f"https://{self.host}/fpc/v1/api/account/multiorganization/user/"
            response = self.session.get(
                url,
                params={
                    "start": start,
                    "size": page_size,
                    "ordering": "id",
                    "search": "",
                },
                headers=self._auth_headers(),
            )
            response.raise_for_status()
            data = response.json()
            container = data.get("data", data)
            page = container.get("results", [])
            total = int(container.get("totalResultsCount", len(page)))
            users.extend(page)
            start += len(page)
            if not page or start >= total:
                return users

    def update_user(self, user_id: int, payload: dict) -> None:
        """
        Update a user after removing one organization assignment.
        """

        self._ensure_csrf_and_session()
        url = (
            f"https://{self.host}/fpc/v1/api/account/"
            f"multiorganization/user/{user_id}/"
        )
        response = self.session.patch(url, json=payload, headers=self._auth_headers())
        response.raise_for_status()

    def delete_user(self, user_id: int) -> None:
        """
        Delete a user that has no organization assignments left.
        """

        self._ensure_csrf_and_session()
        url = f"https://{self.host}/fpc/v1/api/account/multiorganization/user/group/"
        response = self.session.delete(
            url, json={"users": [user_id]}, headers=self._auth_headers()
        )
        response.raise_for_status()

    def delete_organizations(self, org_ids: List[int]) -> bool:
        """
        Delete multiple organizations by their IDs.
        """

        self._ensure_csrf_and_session()
        url = f"https://{self.host}/fpc/v1/api/account/organizations/group/"
        r = self.session.delete(
            url, json={"organizations": org_ids}, headers=self._auth_headers()
        )
        r.raise_for_status()
        return True


def user_assignments_without_orgs(user: dict, org_ids: List[int]) -> tuple:
    """
    Return PATCH assignments excluding the requested organizations.
    """

    assignments = []
    assigned = False
    removed = set(org_ids)
    for current in user.get("multiorg", []):
        current_org_id = int(current["organization_id"])
        if current_org_id in removed:
            assigned = True
            continue
        assignments.append(
            {
                "id": current.get("id"),
                "organization": current_org_id,
                "profile": current.get("profile_id"),
                "profileName": current.get("profile__name"),
                "sites": current.get("sites"),
            }
        )
    return assignments, assigned


def build_user_patch(user: dict, assignments: List[dict]) -> dict:
    """
    Build the complete user representation expected by FortiPortal PATCH.
    """

    payload = {
        key: value
        for key, value in user.items()
        if key not in {"multiorg", "all_sites"}
    }
    payload["multi_organizations"] = assignments
    payload.setdefault("change_password_enabled", False)
    payload["_is_sso_remote"] = user.get("auth_backend") == "sso"
    return payload


def main() -> None:
    """
    Run the Ansible module for looking up, creating, or deleting organizations.
    """

    module_args = dict(
        **common_argument_spec(),
        state=dict(
            type="str", choices=["present", "lookup", "absent"], default="present"
        ),
        customer_name=dict(type="str"),
        org_ids=dict(type="list", elements="int", default=[]),
        fortimanager_id=dict(type="int"),
    )

    result = dict(
        changed=False,
        org_id=None,
        deleted_org_ids=[],
        skipped_org_ids_not_empty=[],
        users_updated=[],
        users_deleted=[],
        message="",
    )

    module = AnsibleModule(
        argument_spec=module_args,
        supports_check_mode=True,
        required_if=[("state", "present", ["fortimanager_id"])],
    )

    fpt = FortiPortal(
        module.params["fortiportal_host"],
        **connection_options(module),
    )

    try:
        if not fpt.login(module.params["fortiportal_username"], module.params["fortiportal_password"]):
            module.fail_json(msg="Login failed", **result)
        if module.params["state"] == "lookup":
            customer_name = module.params["customer_name"]
            if not customer_name:
                module.fail_json(
                    msg="customer_name is required when state=lookup", **result
                )
            organization = fpt.get_organization(customer_name)
            if organization is None:
                module.fail_json(
                    msg=f'Organization "{customer_name}" not found', **result
                )
            result["org_id"] = str(organization.get("id"))
            result["message"] = (
                f'Organization ID for "{customer_name}" is {result["org_id"]}'
            )
            module.exit_json(**result)

        if module.params["state"] == "present":
            customer_name = module.params["customer_name"]
            if not customer_name:
                module.fail_json(
                    msg="customer_name is required when state=present", **result
                )

            organization = fpt.get_organization(customer_name)
            if organization is not None:
                result["org_id"] = str(organization.get("id"))
                result["message"] = (
                    f"Organization '{customer_name}' already exists with ID "
                    f"{result['org_id']}"
                )
                module.exit_json(**result)

            result["changed"] = True
            result["message"] = f"Organization '{customer_name}' would be created"
            if not module.check_mode:
                organization = fpt.create_organization(
                    customer_name, module.params["fortimanager_id"]
                )
                result["org_id"] = str(organization.get("id"))
                result["message"] = (
                    f"Organization '{customer_name}' created with ID {result['org_id']}"
                )
            module.exit_json(**result)

        org_ids = list(module.params["org_ids"])
        if not org_ids and module.params["customer_name"]:
            organization = fpt.get_organization(module.params["customer_name"])
            if organization is not None:
                org_ids = [int(organization["id"])]
            else:
                result["message"] = "Organization is already absent"
                module.exit_json(**result)
        if not org_ids:
            module.fail_json(
                msg="org_ids or customer_name is required when state=absent", **result
            )

        to_delete = []
        skipped = []

        for oid in org_ids:
            if fpt.is_org_empty(oid):
                to_delete.append(oid)
            else:
                skipped.append(oid)

        result["skipped_org_ids_not_empty"] = skipped

        if not to_delete:
            result["message"] = "No empty organizations to delete."
        else:
            if module.check_mode:
                result["changed"] = True
                result["message"] = (
                    f"Would delete {len(to_delete)} empty organization(s)."
                )
            else:
                # FortiPortal refuses to delete an organization while a
                # multi-organization user still references it. Preserve users
                # assigned elsewhere and delete only users that would have no
                # organization assignment remaining.
                users = fpt.list_users()
                for user in users:
                    assignments, assigned = user_assignments_without_orgs(
                        user, to_delete
                    )
                    customer = user.get("customer")
                    primary_org = customer is not None and int(customer) in set(
                        to_delete
                    )
                    if not assigned and not primary_org:
                        continue

                    user_id = int(user["id"])
                    user_summary = {
                        "id": user_id,
                        "username": user.get("username"),
                    }
                    if primary_org or not assignments:
                        fpt.delete_user(user_id)
                        result["users_deleted"].append(user_summary)
                    else:
                        fpt.update_user(user_id, build_user_patch(user, assignments))
                        result["users_updated"].append(user_summary)

                if not fpt.delete_organizations(to_delete):
                    module.fail_json(msg="Deletion failed", **result)
                result["changed"] = True
                result["deleted_org_ids"] = to_delete
                result["message"] = f"Deleted {len(to_delete)} empty organization(s)."

    except requests.exceptions.RequestException as error:
        response = getattr(error, "response", None)
        details = response.text if response is not None else str(error)
        module.fail_json(msg=f"FortiPortal API request failed: {details}", **result)
    except (KeyError, TypeError, ValueError) as error:
        module.fail_json(msg=f"Invalid FortiPortal API response: {error}", **result)

    finally:
        fpt.logout()

    module.exit_json(**result)


if __name__ == "__main__":
    main()
