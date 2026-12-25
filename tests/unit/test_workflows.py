from unittest.mock import Mock

import pytest

from ansible_collections.netauto.fortiportal.plugins.modules import organization as org
from ansible_collections.netauto.fortiportal.plugins.modules import site as site


class Result(BaseException):
    def __init__(self, data):
        self.data = data


class Module:
    def __init__(self, **params):
        self.params = dict(
            fortiportal_host="portal.example.com",
            fortiportal_username="admin",
            fortiportal_password="secret",
            timeout=30,
            validate_certs=True,
            **params
        )
        self.check_mode = False

    def exit_json(self, **data):
        raise Result(data)

    def fail_json(self, **data):
        raise Result(dict(failed=True, **data))


def test_absent_organization_by_name_is_idempotent(monkeypatch):
    client = Mock()
    client.get_organization.return_value = None
    monkeypatch.setattr(org, "FortiPortal", Mock(return_value=client))
    monkeypatch.setattr(
        org,
        "AnsibleModule",
        Mock(return_value=Module(state="absent", customer_name="missing", org_ids=[])),
    )
    with pytest.raises(Result) as result:
        org.main()
    assert result.value.data["changed"] is False
    client.delete_organizations.assert_not_called()
    client.logout.assert_called_once()


def test_absent_sites_of_missing_org_are_idempotent(monkeypatch):
    client = Mock()
    client.get_org_id.return_value = None
    monkeypatch.setattr(site, "FortiPortal", Mock(return_value=client))
    monkeypatch.setattr(
        site,
        "AnsibleModule",
        Mock(return_value=Module(state="absent", customer_name="missing", org_id=None)),
    )
    with pytest.raises(Result) as result:
        site.main()
    assert result.value.data["changed"] is False
    client.delete_sites.assert_not_called()


def test_named_site_deletion_preserves_other_empty_sites(monkeypatch):
    client = Mock()
    client.find_empty_sites.return_value = [
        {"id": 1, "name": "target"},
        {"id": 2, "name": "other"},
    ]
    client.list_sites.return_value = [{"id": 1}, {"id": 2}]
    client.list_users.return_value = []
    monkeypatch.setattr(site, "FortiPortal", Mock(return_value=client))
    monkeypatch.setattr(
        site,
        "AnsibleModule",
        Mock(return_value=Module(state="absent", org_id=7, site_name="TARGET")),
    )
    with pytest.raises(Result) as result:
        site.main()
    assert result.value.data["deleted_site_ids"] == [1]
    client.delete_sites.assert_called_once_with([1])


def test_org_assignment_cleanup_preserves_other_orgs():
    assignments, changed = org.user_assignments_without_orgs(
        {
            "multiorg": [
                {"organization_id": 7, "sites": "*"},
                {"organization_id": 8, "sites": [9], "profile_id": 10},
            ]
        },
        [7],
    )
    assert changed
    assert [item["organization"] for item in assignments] == [8]
    assert assignments[0]["sites"] == [9]


def test_missing_vdoms_fail_and_release_session(monkeypatch):
    from ansible_collections.netauto.fortiportal.plugins.modules import (
        site_device as device,
    )

    client = Mock()
    client.get_site_name.return_value = "site"
    monkeypatch.setattr(device, "FortiPortal", Mock(return_value=client))
    monkeypatch.setattr(
        device, "get_available_vdoms", Mock(return_value={"data": {"results": []}})
    )
    monkeypatch.setattr(
        device,
        "AnsibleModule",
        Mock(
            return_value=Module(
                org_id=7, site_id=1, device_name="fw", poll_retries=1, poll_delay=0
            )
        ),
    )
    with pytest.raises(Result) as result:
        device.main()
    assert result.value.data["failed"] is True
    assert result.value.data["msg"] == "No VDOM devices found"
    client.logout.assert_called_once()


def test_partial_refresh_reports_change_when_second_poll_fails(monkeypatch):
    from ansible_collections.netauto.fortiportal.plugins.modules import (
        device_refresh as refresh,
    )

    client = Mock()
    client.device_poll.side_effect = [
        Mock(ok=True, status_code=200, text="ok"),
        Mock(ok=False, status_code=503, text="unavailable"),
    ]
    monkeypatch.setattr(refresh, "FortiPortal", Mock(return_value=client))
    monkeypatch.setattr(
        refresh,
        "AnsibleModule",
        Mock(return_value=Module(fortimanager_id=2, fortianalyzer_id=1)),
    )
    with pytest.raises(Result) as result:
        refresh.main()
    assert result.value.data["failed"] is True
    assert result.value.data["changed"] is True
    client.logout.assert_called_once()


@pytest.mark.parametrize(
    "module_name",
    [
        "device_refresh", "organization", "organization_adom", "site",
        "site_device", "organization_report", "license_usage_info",
    ],
)
def test_all_modules_login_without_bootstrap_token(monkeypatch, module_name):
    from importlib import import_module
    from ansible_collections.netauto.fortiportal.plugins.module_utils.client import (
        FortiPortalSession,
    )

    entrypoint = import_module(
        "ansible_collections.netauto.fortiportal.plugins.modules." + module_name
    )
    module = Module(
        state="present", customer_name="customer", org_ids=[], org_id=7,
        site_id=1, site_name="site", device_name="fw", adom_name="customer",
        poll_retries=1, poll_delay=0, fortimanager_id=2, fortianalyzer_id=1,
        report_names=["VPN Report"],
    )
    # Exercise the real client construction and login, stopping before resource writes.
    post = Mock(return_value=Mock(ok=False))
    monkeypatch.setattr(FortiPortalSession, "post", post)
    monkeypatch.setattr(entrypoint, "AnsibleModule", Mock(return_value=module))
    with pytest.raises(Result) as result:
        entrypoint.main()
    assert result.value.data["failed"] is True
    assert "login failed" in result.value.data["msg"].lower()
    post.assert_called_once()
    assert post.call_args.args == (
        "https://portal.example.com/fpc/api/auth/tokenlogin/",
    )
    assert "Authorization" not in post.call_args.kwargs["headers"]
    assert post.call_args.kwargs["json"] == {
        "username": "admin", "password": "secret",
        "ttl_days": 0, "ttl_hours": 0, "ttl_minutes": 15,
    }


@pytest.mark.parametrize(
    "module_name,resource_params,missing",
    [
        ("device_refresh", {"fortianalyzer_id": 43}, "fortimanager_id"),
        ("device_refresh", {"fortimanager_id": 42}, "fortianalyzer_id"),
        ("organization", {"state": "present", "customer_name": "customer"}, "fortimanager_id"),
    ],
)
def test_missing_backend_ids_fail_before_login(monkeypatch, capsys, module_name, resource_params, missing):
    from importlib import import_module
    import json
    from ansible.module_utils import basic

    entrypoint = import_module(
        "ansible_collections.netauto.fortiportal.plugins.modules." + module_name
    )
    params = dict(
        fortiportal_host="portal.example.com",
        fortiportal_username="admin",
        fortiportal_password="secret",
        **resource_params,
    )
    monkeypatch.setattr(
        basic, "_ANSIBLE_ARGS", json.dumps({"ANSIBLE_MODULE_ARGS": params}).encode()
    )
    monkeypatch.setattr(basic, "_ANSIBLE_PROFILE", "legacy")
    monkeypatch.setattr(basic, "_PARSED_MODULE_ARGS", None)
    client = Mock()
    monkeypatch.setattr(entrypoint, "FortiPortal", client)
    with pytest.raises(SystemExit) as result:
        entrypoint.main()
    assert result.value.code == 1
    output = json.loads(capsys.readouterr().out)
    assert output["failed"] is True
    assert missing in output["msg"]
    client.assert_not_called()
