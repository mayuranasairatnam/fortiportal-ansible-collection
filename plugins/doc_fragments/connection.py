"""
Shared FortiPortal connection documentation.
"""


class ModuleDocFragment:
    DOCUMENTATION = r"""
options:
  fortiportal_host:
    description: FortiPortal hostname or IP address, optionally with a port, without
      a scheme or path.
    type: str
    required: true
  fortiportal_username:
    description: FortiPortal username.
    type: str
    required: true
  fortiportal_password:
    description: FortiPortal password.
    type: str
    required: true
  validate_certs:
    description: Verify the FortiPortal TLS certificate.
    type: bool
    default: true
  timeout:
    description: HTTP request timeout in seconds. Must be greater than zero.
    type: int
    default: 30
notes:
- The requests Python library must be installed on the host executing the module.
- The password is marked no_log. Session tokens are generated automatically.
"""
