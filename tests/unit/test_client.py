from unittest.mock import Mock, patch

import pytest
import requests

from ansible_collections.netauto.fortiportal.plugins.module_utils.client import (
    FortiPortalClient,
    FortiPortalSession,
    connection_options,
)


def test_all_requests_apply_timeout_and_tls_policy():
    session = FortiPortalSession(validate_certs=True, timeout=17)
    with patch.object(requests.Session, "request") as request:
        session.get("https://portal.example.com/test", verify=False)
    assert request.call_args.kwargs["timeout"] == 17
    assert request.call_args.kwargs["verify"] is True


def test_explicit_self_signed_configuration():
    session = FortiPortalSession(validate_certs=False, timeout=9)
    with patch.object(requests.Session, "request") as request:
        session.post("https://portal.example.com/test")
    assert request.call_args.kwargs["verify"] is False
    assert request.call_args.kwargs["timeout"] == 9


def test_login_uses_credentials_without_authorization_header(capsys):
    client = FortiPortalClient("portal.example.com")
    client.session = Mock()
    client.session.cookies.get.side_effect = lambda key: {
        "__Host-csrftoken": "csrf",
        "__Host-sessionid": "session",
    }.get(key)
    client.session.post.return_value.ok = True
    client.session.post.return_value.json.return_value = {"token": "session-token"}
    assert client.login("admin", "secret") == "session-token"
    call = client.session.post.call_args
    assert call.args == ("https://portal.example.com/fpc/api/auth/tokenlogin/",)
    assert "Authorization" not in call.kwargs["headers"]
    assert call.kwargs["json"] == {
        "username": "admin",
        "password": "secret",
        "ttl_days": 0,
        "ttl_hours": 0,
        "ttl_minutes": 15,
    }
    assert client._auth_headers()["Authorization"] == "Token session-token"
    assert client._auth_headers()["X-CSRFToken"] == "csrf"
    client.logout()
    logout = client.session.post.call_args
    assert logout.args == ("https://portal.example.com/fpc/api/auth/tokenlogout/",)
    assert logout.kwargs["headers"]["Authorization"] == "Token session-token"
    assert "X-CSRFToken" not in logout.kwargs["headers"]
    assert client.api_token is None
    assert client.csrftoken is None
    assert client.sessionid is None
    client.session.close.assert_called_once()
    assert capsys.readouterr().out == ""


def test_logout_failure_does_not_mask_result_and_closes_session():
    client = FortiPortalClient("portal.example.com")
    client.api_token = "token"
    client.session = Mock()
    client.session.post.side_effect = requests.Timeout("timeout")
    client.logout()
    assert client.api_token is None
    client.session.close.assert_called_once()


@pytest.mark.parametrize(
    "host",
    [
        "https://portal.example.com",
        "user:secret@portal.example.com",
        "portal.example.com/path",
        "portal.example.com?x=1",
    ],
)
def test_invalid_host_rejected(host):
    module = Mock(params={"fortiportal_host": host, "timeout": 30, "validate_certs": True})
    module.fail_json.side_effect = ValueError("invalid host")
    with pytest.raises(ValueError):
        connection_options(module)


def test_nonpositive_timeout_rejected():
    module = Mock(
        params={"fortiportal_host": "portal.example.com", "timeout": 0, "validate_certs": True}
    )
    module.fail_json.side_effect = ValueError("invalid timeout")
    with pytest.raises(ValueError):
        connection_options(module)
