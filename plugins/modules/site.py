#!/usr/bin/python
# -*- coding: utf-8 -*-
# pyright: reportArgumentType=false
"""
Create FortiPortal sites or delete them when they are empty.

input:
- fortiportal_host (str): FortiPortal host address
- fortiportal_username (str): FortiPortal username
- fortiportal_password (str): FortiPortal password
- state (str): Desired site state, present or absent
- org_id (int): FortiPortal organization ID
- customer_name (str): Optional organization name used to resolve the ID
- site_name (str): Site name used for lookup and creation

output:
- result (dict): Ansible JSON response with changed status, site ID, empty sites, updated users,
  and deleted site IDs
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.netauto.fortiportal.plugins.module_utils.client import (
    FortiPortalClient,
    common_argument_spec,
    connection_options,
)
from typing import Optional, List, Tuple
import requests  # type: ignore[reportMissingModuleSource]

DOCUMENTATION = r"""
---
module: site
short_description: Manage FortiPortal sites
description:
- Creates a FortiPortal site when C(state=present).
- Deletes all empty sites of an organization when C(state=absent).
- Removes deleted site IDs from multi-organization user assignments before deletion.
- Supports check mode for creation and deletion.
version_added: 1.0.0
options:
  state:
    description:
    - Desired site state.
    - C(absent) deletes all sites without assigned VDOMs in the organization.
    choices:
    - present
    - absent
    default: present
    type: str
  org_id:
    description:
    - FortiPortal organization ID containing the site.
    - Required unless I(customer_name) resolves to an existing organization.
    type: int
  customer_name:
    description:
    - Organization name used to resolve I(org_id) when no ID is supplied.
    type: str
  site_name:
    description:
    - Site name used for lookup and creation.
    - Required when I(state=present).
    type: str
author:
- Mayuran Asairatnam
extends_documentation_fragment:
- netauto.fortiportal.connection
"""

EXAMPLES = r"""
- name: delete sites without assigned vdoms
  netauto.fortiportal.site:
    fortiportal_host: "portal.example.com"
    fortiportal_username: "{{ fortiportal_username }}"
    fortiportal_password: "{{ fortiportal_password }}"
    org_id: "{{ org_lookup.org_id | int }}"
    state: absent

- name: ensure a named site exists in the organization
  netauto.fortiportal.site:
    fortiportal_host: "portal.example.com"
    fortiportal_username: "{{ fortiportal_username }}"
    fortiportal_password: "{{ fortiportal_password }}"
    org_id: "{{ org_result.org_id }}"
    site_name: "{{ hostvars['fwaas-fmg-001'].devicename }},{{ location }}"
    state: present
"""

RETURN = r"""
site_id:
  description: Site id.
  returned: always
  type: str
empty_sites:
  description: Empty sites.
  returned: always
  type: list
users_updated:
  description: Users updated.
  returned: always
  type: list
deleted_site_ids:
  description: Deleted site ids.
  returned: always
  type: list
"""


class FortiPortal(FortiPortalClient):
    """
    FortiPortal API client for finding and deleting empty sites.
    """

    def _ensure_csrf_and_session(self):
        """
        Ensure CSRF token and session are available.
        """

        if not self.csrftoken or not self.sessionid:
            visit_url = f"https://{self.host}/fpc/app/provider/devices/fortimanager/"
            self.session.get(visit_url, headers=self._auth_headers())
            self._update_cookies()

    def get_organizations(self) -> Optional[List[dict]]:
        """
        Retrieve list of organizations.
        """

        url = f"https://{self.host}/fpc/v1/api/account/organizations/"
        r = self.session.get(url, headers=self._auth_headers())
        if r.ok:
            return r.json().get("data", {}).get("results", [])
        return None

    def get_org_id(self, name: str) -> Optional[int]:
        """
        Get organization ID by name.
        """

        orgs = self.get_organizations()
        if not orgs:
            return None
        for org in orgs:
            if org.get("name", "").lower() == name.lower():
                return org.get("id")
        return None

    def list_sites(self, customerid: int) -> Optional[List[dict]]:
        """
        List all sites for a given customer ID.
        """

        url = f"https://{self.host}/fpc/v1/api/device/site/list/customer/{customerid}/"
        r = self.session.get(url, headers=self._auth_headers())
        if r.ok:
            return r.json().get("data", {}).get("results", [])
        return None

    def find_empty_sites(self, customerid: int) -> List[dict]:
        """
        Find and return list of empty sites (no VDOMs) for a given customer ID.
        """

        sites = self.list_sites(customerid)
        if not sites:
            return []
        return [
            {"id": s.get("id"), "name": s.get("name")}
            for s in sites
            if not s.get("vdoms")
        ]

    def get_site(self, org_id: int, site_name: str) -> Optional[dict]:
        """
        Return a site matched by case-insensitive name within an organization.
        """

        normalized_name = site_name.strip().casefold()
        return next(
            (
                site
                for site in (self.list_sites(org_id) or [])
                if str(site.get("name", "")).strip().casefold() == normalized_name
            ),
            None,
        )

    def create_site(self, org_id: int, site_name: str) -> dict:
        """
        Create a site and return the decoded API response.
        """

        self._ensure_csrf_and_session()
        url = f"https://{self.host}/fpc/v1/api/device/site/"
        response = self.session.post(
            url,
            json={"customerId": org_id, "name": site_name},
            headers=self._auth_headers(),
        )
        response.raise_for_status()
        return response.json()

    def list_users(self) -> List[dict]:
        """
        Return all FortiPortal multi-organization users, including pagination.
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
        Patch a multi-organization user before deleting assigned sites.
        """

        self._ensure_csrf_and_session()
        url = (
            f"https://{self.host}/fpc/v1/api/account/"
            f"multiorganization/user/{user_id}/"
        )
        response = self.session.patch(url, json=payload, headers=self._auth_headers())
        response.raise_for_status()
        if response.content:
            data = response.json()
            # FortiPortal versions differ here: some return an object with a
            # status member, while others return a JSON success-message string.
            # HTTP errors have already been handled by raise_for_status().
            if isinstance(data, dict):
                status = data.get("status", {})
                if isinstance(status, dict) and status.get("code") not in (None, 0):
                    raise ValueError(status.get("message", "Failed to update user"))

    def delete_sites(self, ids: List[int]) -> bool:
        """
        Delete sites by their IDs.
        """

        if not ids:
            return True
        self._ensure_csrf_and_session()
        url = f"https://{self.host}/fpc/v1/api/device/site/group/"
        r = self.session.delete(url, json={"sites": ids}, headers=self._auth_headers())
        if not r.ok:
            r.raise_for_status()
        if r.content:
            data = r.json()
            if isinstance(data, dict):
                status = data.get("status", {})
                if isinstance(status, dict) and status.get("code") not in (None, 0):
                    raise ValueError(status.get("message", "Failed to delete sites"))
        return True


def normalize_site_ids(value) -> List[int]:
    """
    Normalize FortiPortal site objects or IDs to a sorted integer list.
    """

    if not isinstance(value, list):
        return []
    ids = []
    for site in value:
        site_id = site.get("id") if isinstance(site, dict) else site
        if site_id is not None:
            ids.append(int(site_id))
    return sorted(set(ids))


def assignments_without_sites(
    user: dict,
    organization_id: int,
    deleted_site_ids: List[int],
    remaining_site_ids: List[int],
) -> Tuple[List[dict], bool]:
    """
    Build PATCH assignments and remove deleted sites from the target org.
    """

    assignments = []
    changed = False
    deleted = set(deleted_site_ids)

    for current in user.get("multiorg", []):
        current_org_id = int(current["organization_id"])
        current_sites = current.get("sites")
        if current_org_id == organization_id:
            if current_sites == "*" or current.get("all_sites") is True:
                desired_sites = remaining_site_ids
                changed = True
            else:
                existing_ids = normalize_site_ids(current_sites)
                desired_sites = [
                    site_id for site_id in existing_ids if site_id not in deleted
                ]
                changed = changed or desired_sites != existing_ids
        else:
            desired_sites = current_sites

        assignments.append(
            {
                "id": current.get("id"),
                "organization": current_org_id,
                "profile": current.get("profile_id"),
                "profileName": current.get("profile__name"),
                "sites": desired_sites,
            }
        )

    return assignments, changed


def build_user_patch(
    user: dict,
    assignments: List[dict],
    organization_id: int,
    remaining_site_ids: List[int],
) -> dict:
    """
    Build the complete representation expected by the user PATCH endpoint.
    """

    payload = {
        key: value
        for key, value in user.items()
        if key not in {"multiorg", "all_sites"}
    }
    payload["multi_organizations"] = assignments
    if user.get("customer") is not None and int(user["customer"]) == organization_id:
        payload["sites"] = remaining_site_ids
    payload.setdefault("change_password_enabled", False)
    payload["_is_sso_remote"] = user.get("auth_backend") == "sso"
    return payload


def main() -> None:
    """
    Run the Ansible module for creating or deleting FortiPortal sites.
    """

    module_args = dict(
        **common_argument_spec(),
        state=dict(type="str", choices=["present", "absent"], default="present"),
        org_id=dict(type="int"),
        customer_name=dict(type="str"),
        site_name=dict(type="str"),
    )

    users_updated: List[dict] = []
    result = dict(
        changed=False,
        site_id=None,
        empty_sites=[],
        users_updated=users_updated,
        deleted_site_ids=[],
    )

    module = AnsibleModule(argument_spec=module_args, supports_check_mode=True)

    fpt = FortiPortal(
        module.params["fortiportal_host"],
        **connection_options(module),
    )

    try:
        if not fpt.login(module.params["fortiportal_username"], module.params["fortiportal_password"]):
            module.fail_json(msg="Login failed", **result)
        org_id = module.params["org_id"]
        if org_id is None and module.params["customer_name"]:
            org_id = fpt.get_org_id(module.params["customer_name"])
            if org_id is None and module.params["state"] == "absent":
                result["message"] = "Organization is already absent"
                module.exit_json(**result)

        if not org_id:
            module.fail_json(
                msg="org_id or an existing customer_name is required", **result
            )

        if module.params["state"] == "present":
            site_name = module.params["site_name"]
            if not site_name:
                module.fail_json(
                    msg="site_name is required when state=present", **result
                )

            site = fpt.get_site(int(org_id), site_name)
            if site is not None:
                result["site_id"] = str(site.get("id"))
                result["message"] = (
                    f"Site '{site_name}' already exists with ID {result['site_id']}"
                )
                module.exit_json(**result)

            result["changed"] = True
            result["message"] = f"Site '{site_name}' would be created"
            if not module.check_mode:
                site = fpt.create_site(int(org_id), site_name)
                site_data = site.get("data", {})
                result["site_id"] = str(site.get("id") or site_data.get("id"))
                if result["site_id"] == "None":
                    module.fail_json(
                        msg="FortiPortal created the site without returning its ID",
                        **result,
                    )
                result["message"] = (
                    f"Site '{site_name}' created with ID {result['site_id']}"
                )
            module.exit_json(**result)

        empty_sites = fpt.find_empty_sites(int(org_id))
        if module.params["site_name"]:
            empty_sites = [
                site
                for site in empty_sites
                if site["name"].casefold() == module.params["site_name"].casefold()
            ]
        result["empty_sites"] = empty_sites

        if empty_sites:
            # FortiPortal refuses to delete sites that are still assigned to a
            # multi-organization user. Remove the IDs (or expand "*") first.
            ids = [int(s["id"]) for s in empty_sites]
            remaining_site_ids = sorted(
                int(site["id"])
                for site in (fpt.list_sites(org_id) or [])
                if int(site["id"]) not in set(ids)
            )

            for user in fpt.list_users():
                assignments, needs_update = assignments_without_sites(
                    user, int(org_id), ids, remaining_site_ids
                )
                if not assignments or not needs_update:
                    continue

                user_id = int(user["id"])
                users_updated.append({"id": user_id, "username": user.get("username")})
                if not module.check_mode:
                    fpt.update_user(
                        user_id,
                        build_user_patch(
                            user, assignments, int(org_id), remaining_site_ids
                        ),
                    )

            if module.check_mode:
                result["changed"] = True
            else:
                if not fpt.delete_sites(ids):
                    module.fail_json(msg="Failed to delete sites", **result)

                result["changed"] = True
                result["deleted_site_ids"] = ids

        if module.check_mode and empty_sites:
            result["message"] = f"Would delete {len(empty_sites)} empty site(s)."
        elif result["deleted_site_ids"]:
            result["message"] = (
                f"Deleted {len(result['deleted_site_ids'])} empty site(s)."
            )
        else:
            result["message"] = "No empty sites to delete."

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
