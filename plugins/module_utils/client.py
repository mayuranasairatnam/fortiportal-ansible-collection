"""
Shared FortiPortal authentication and HTTP transport.
"""

from urllib.parse import urlsplit

import requests


def common_argument_spec():
    """
    Connection arguments shared by every module.
    """
    return dict(
        fortiportal_host=dict(type="str", required=True),
        fortiportal_username=dict(type="str", required=True),
        fortiportal_password=dict(type="str", required=True, no_log=True),
        validate_certs=dict(type="bool", default=True),
        timeout=dict(type="int", default=30),
    )


def connection_options(module):
    """
    Validate transport configuration before opening a session.
    """
    if module.params["timeout"] <= 0:
        module.fail_json(msg="timeout must be greater than zero")
    host = module.params["fortiportal_host"]
    parsed = urlsplit("https://" + host)
    if (
        not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
    ):
        module.fail_json(
            msg="fortiportal_host must be a hostname or IP address, optionally with a port, without a scheme or path"
        )
    return dict(
        validate_certs=module.params["validate_certs"], timeout=module.params["timeout"]
    )


class FortiPortalSession(requests.Session):
    """
    Use one TLS policy and a finite timeout for all HTTP methods.
    """

    def __init__(self, validate_certs=True, timeout=30):
        super().__init__()
        self.verify = validate_certs
        self.timeout = timeout

    def request(self, method, url, **kwargs):
        kwargs.setdefault("timeout", self.timeout)
        # Modules cannot accidentally override the configured TLS policy.
        kwargs["verify"] = self.verify
        return super().request(method, url, **kwargs)


class FortiPortalClient:
    """
    Base client for resource-specific FortiPortal API operations.
    """

    def __init__(self, host, validate_certs=True, timeout=30):
        self.host = host
        self.session = FortiPortalSession(validate_certs, timeout)
        self.api_token = None
        self.csrftoken = None
        self.sessionid = None

    def _login_headers(self):
        return {
            "Content-Type": "application/json",
            "Referer": "https://" + self.host + "/",
            "Origin": "https://" + self.host,
        }

    def _auth_headers(self, include_csrf=True):
        headers = self._login_headers()
        headers["Authorization"] = "Token " + str(self.api_token)
        headers["Accept"] = "application/json, text/plain, */*"
        if include_csrf and self.csrftoken:
            headers["X-CSRFToken"] = self.csrftoken
        return headers

    def _update_cookies(self):
        self.csrftoken = self.session.cookies.get("__Host-csrftoken")
        self.sessionid = self.session.cookies.get("__Host-sessionid")

    def login(self, username, password, ttl_minutes=15):
        response = self.session.post(
            "https://" + self.host + "/fpc/api/auth/tokenlogin/",
            json=dict(
                username=username,
                password=password,
                ttl_days=0,
                ttl_hours=0,
                ttl_minutes=ttl_minutes,
            ),
            headers=self._login_headers(),
        )
        self._update_cookies()
        if response.ok:
            self.api_token = response.json().get("token")
        return self.api_token

    def logout(self):
        """
        Best-effort logout must not mask the original operation result.
        """
        try:
            if self.api_token:
                self.session.post(
                    "https://" + self.host + "/fpc/api/auth/tokenlogout/",
                    headers=self._auth_headers(include_csrf=False),
                )
        except requests.exceptions.RequestException:
            pass
        finally:
            self.api_token = self.csrftoken = self.sessionid = None
            self.session.close()
