# FortiPortal Ansible Collection

[<img src="docs/assets/octicons/download-16.svg" width="16" height="16" alt=""> Download Collection](https://github.com/mayuranasairatnam/fortiportal-ansible-collection/releases/latest) · [<img src="docs/assets/octicons/book-16.svg" width="16" height="16" alt=""> Installation](#installation)

[<img src="docs/assets/octicons/bug-16.svg" width="16" height="16" alt=""> Report a Bug](https://github.com/mayuranasairatnam/fortiportal-ansible-collection/issues/new?title=Bug%3A%20) · [<img src="docs/assets/octicons/light-bulb-16.svg" width="16" height="16" alt=""> Request a Feature](https://github.com/mayuranasairatnam/fortiportal-ansible-collection/issues/new?title=Feature%3A%20) · [<img src="docs/assets/octicons/git-pull-request-16.svg" width="16" height="16" alt=""> Contribute](CONTRIBUTING.md)

---

Author: **Mayuran Asairatnam** · Collection: **netauto.fortiportal**

Manage FortiPortal organizations, ADOM assignments, sites, devices, reports and
license usage through the HTTPS API. Seven native Ansible modules and two
example playbooks cover customer onboarding and offboarding.

## Automation scope

All module names use the `netauto.fortiportal` prefix.

| Module | Purpose | Check mode |
| --- | --- | --- |
| `device_refresh` | Trigger FortiManager and FortiAnalyzer polling | No |
| `organization` | Create, look up or remove empty organizations | Yes |
| `organization_adom` | Assign an ADOM to an organization | No |
| `site` | Create sites or remove empty sites | Yes |
| `site_device` | Assign available VDOMs matching a device name | No |
| `organization_report` | Resolve and assign report templates | Yes |
| `license_usage_info` | Read license usage and backend status | Yes |

Organization and site creation reuse existing resources. Assignment operations
can repeat API writes; the complete onboarding workflow does not support check
mode. See the [module reference](docs/modules.md) for parameters and limitations.

## Authentication methods

TLS verification is enabled. Authentication requires a username and password;
each module obtains an API session token automatically and
attempts logout after use. See [authentication](docs/authentication.md) for connection settings.

## Installation

1. Download a collection `.tar.gz` from [Latest release](https://github.com/mayuranasairatnam/fortiportal-ansible-collection/releases/latest), or build with `ansible-galaxy collection build --output-path dist`.
2. Install it with `ansible-galaxy collection install netauto-fortiportal-VERSION.tar.gz`.
3. Install `requests` on the host executing the modules.
4. Copy [the example variables](playbooks/vars/example.yml) to a private file and store the password in Ansible Vault.
5. Run the required [onboarding](docs/onboarding.md) or [offboarding](docs/offboarding.md) playbook.

See [Installation and configuration](docs/installation.md) for setup instructions.

## Playbooks

| Playbook | Purpose |
| --- | --- |
| [offboarding.yml](playbooks/offboarding.yml) | Decommission unused customer portal resources. |
| [onboarding.yml](playbooks/onboarding.yml) | Provision customer portal resources. |

## Compatibility and validation

The onboarding and offboarding playbooks can change customer resources. Review backend IDs and synchronization behavior before running them. See [Development, tests and releases](docs/development.md).

## Tested environments

| Component | Tested versions |
| --- | --- |
| FortiPortal | 7.4.8, 7.4.9, 7.4.10, 7.4.11, 7.4.12 |

## Documentation

| Guide | Contents |
| --- | --- |
| [Installation](docs/installation.md) | Requirements, package installation, variables, CLI and migration |
| [Authentication and API access](docs/authentication.md) | Credentials, sessions, TLS, connection settings and errors |
| [Module reference](docs/modules.md) | Modules, parameters, results, check mode and assignment behavior |
| [Customer onboarding](docs/onboarding.md) | Organization, ADOM, site, VDOM and report provisioning |
| [Customer offboarding](docs/offboarding.md) | Empty-site cleanup, organization removal and user relationships |
| [Development](docs/development.md) | Source layout, offline tests, collection validation and boundaries |
| [Releases](docs/releases.md) | Automatic versions, GitHub release assets and retry handling |

## Contributing and license

This project is independently developed and maintained. It is not affiliated with, sponsored by, or endorsed by the vendors of the products it integrates with.

See the [Contributing Guidelines](CONTRIBUTING.md) and [Code of Conduct](CODE_OF_CONDUCT.md).

Licensed under [GPL-2.0-or-later](LICENSE). Copyright (C) 2026 Mayuran Asairatnam. The collection archive includes the license text. Device and service subscriptions are separate. This software is provided without warranty.

[GitHub Octicons](https://github.com/primer/octicons) are licensed under [MIT](docs/assets/octicons/LICENSE).
