# Authentication and API access

[Back to README](../README.md)

## Required account and permissions

Grant the FortiPortal account access to the organizations and backend resources used by the playbook.

## Authentication methods

Every module requires a FortiPortal username and password. Connection
parameters are supplied explicitly in each example task. Store the password in
Ansible Vault as described in [installation](installation.md).

The shared client sends the username and password in a JSON body to
`/fpc/api/auth/tokenlogin/`, without an Authorization header. It requests a
session token with a 15-minute lifetime. Subsequent API calls use
`Authorization: Token <token>` and session cookies; a CSRF header is included
when available. Each module invocation creates its own session. No bootstrap
bearer token or manually generated API key is required.

Logout is attempted through `/fpc/api/auth/tokenlogout/` after operations,
including failure cleanup. A logout network error does not replace the operation
result. Session state is cleared and the HTTP session is closed.

## Connection settings

| Module parameter | Required / default | Meaning |
| --- | --- | --- |
| `fortiportal_host` | Required | Hostname/IP, optional port, no scheme or path |
| `fortiportal_username` | Required | FortiPortal account username |
| `fortiportal_password` | Required | Account password; marked `no_log` |
| `validate_certs` | `true` | Verify the HTTPS certificate |
| `timeout` | `30` | Per-request timeout in seconds; must be positive |

The example playbooks map `fortiportal_validate_certs` and `fortiportal_timeout`
variables to the module parameters `validate_certs` and `timeout`. The timeout
applies to each HTTP request; workflow retries can extend the total runtime.

### TLS trust

Use a trusted server certificate. For a private CA, configure the Requests
trust store on the module execution host:

```sh
export REQUESTS_CA_BUNDLE=/path/to/ca-bundle.pem
```

An existing deployment that deliberately uses an untrusted certificate can set
`fortiportal_validate_certs: false` in its private playbook variables. Every
request uses the same configured TLS policy, including login and logout.

## API endpoints

The modules access organization/user, ADOM, site/VDOM, report, backend polling
and system-information routes under `/fpc/v1/api/`. Some modules also visit
provider pages under `/fpc/app/provider/`. The account needs access to the
resources used by its workflow; a minimum FortiPortal role matrix has not been
validated against a live appliance.

## Error handling and password protection

Remove credentials, cookies, session tokens and customer data before sharing
errors or API responses. Offline authentication tests validate mocked transport
behavior; they do not establish compatibility with a particular appliance version.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Login fails or returns no session token | Username, password and account/API access |
| TLS verification fails | Certificate validity, hostname and CA bundle on the execution host |
| Host validation fails | Remove `https://`, paths, embedded credentials and query strings |
| Requests time out | Network access, appliance response time and positive timeout setting |
| Device assignment finds no VDOM | Exact device name, available VDOMs and completed backend synchronization |
| Cleanup reports a nonempty organization | Remaining VDOM assignments and the [offboarding prerequisites](offboarding.md) |
