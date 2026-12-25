# Development, tests and releases

[Back to README](../README.md)

The `netauto.fortiportal` collection contains seven Ansible modules and example
playbooks for customer onboarding and offboarding. Run the unit tests and
collection checks below before submitting a change.

## Source layout, tests and reproducible package build

### Development setup

Run these commands from the collection directory. Use Python 3.12–3.14;
the CI workflow checks all three versions with Ansible Core.

```sh
python3 -m venv .venv
source .venv/bin/activate
core_spec=$(awk -F"'" '/^requires_ansible:/ {print $2}' meta/runtime.yml)
python3 -m pip install "ansible-core${core_spec}" 'requests>=2.31.0,<3.0.0' \
  'pytest>=7.4' 'PyYAML>=6.0'
python3 -m pytest -q tests/unit
python3 tools/check_collection.py
```

Development dependencies include Ansible Core, Requests, pytest and PyYAML.
Keep generated archives, virtual environments and Python caches out of commits.
See [Contributing](../CONTRIBUTING.md) for pull request guidelines.

### Source layout

```text
.
├── galaxy.yml                     # Collection metadata and version
├── meta/runtime.yml               # Ansible requirements and action groups
├── plugins/
│   ├── modules/                   # Seven public modules
│   ├── module_utils/client.py      # Authentication and HTTP transport
│   └── doc_fragments/connection.py # Shared connection documentation
├── playbooks/                     # Onboarding, offboarding and example variables
├── docs/                          # User and developer guides
├── tests/unit/                    # Unit and regression tests
└── tools/                         # Collection checks and release preparation
```

Public module names use the `netauto.fortiportal` prefix. Shared Python code is
imported from `ansible_collections.netauto.fortiportal.plugins.module_utils`.
Keep resource-specific endpoints and payloads in the relevant module.

The shared client defines connection arguments, certificate verification,
request timeouts and the login/logout lifecycle. Modules log in with a username
and password, use the returned token for API requests and attempt logout during
cleanup. Logout network errors must not hide the original operation result.
Reserve module stdout for Ansible JSON output.

When changing module arguments, update the argument specification, documentation
fragments, module examples and affected playbooks together. Backend IDs must be
supplied explicitly; modules and playbooks must not assume deployment-specific
FortiManager or FortiAnalyzer IDs.

### Tests and collection checks

The checks run locally without connecting to FortiPortal.

| Check | Coverage |
| --- | --- |
| Authentication and transport tests | Username/password login, token headers, logout cleanup, TLS settings, host validation and timeouts |
| Module tests | Required backend IDs, organization and site cleanup, preservation of unrelated assignments, missing VDOMs and partial polling failures |
| Documentation tests | Documented arguments, types and defaults match module specifications; passwords remain marked `no_log` |
| Release tests | Version selection, tag reuse, retry recovery and handling of newer commits using temporary Git repositories |
| `tools/check_collection.py` | Build and install the archive, load documentation for all seven modules and syntax-check both playbooks |

The collection check installs into a temporary directory and validates against
that installed copy. Unit tests use simulated API responses; playbook syntax
checks do not execute tasks.

### Compatibility and live testing

| Component | Validation scope |
| --- | --- |
| FortiPortal 7.4.8 through 7.4.12, inclusive | Live testing reported by the maintainer |
| FortiManager and FortiAnalyzer | Live-tested versions not recorded |

The username/password-only login is covered by offline regression tests. A live
run of this authentication change has not yet been recorded. The reported
FortiPortal version range therefore does not establish live validation of every
change or every combination of backend versions.

### Workflow behavior

Check mode is supported by `organization`, `site`, `organization_report` and
`license_usage_info`. These modules can authenticate and read API data in check
mode while skipping resource writes. `device_refresh`, `organization_adom` and
`site_device` do not support check mode. Complete workflow dry runs are
unavailable because later tasks depend on IDs returned by resource creation.

Device and report assignments replace the corresponding selections. Organization
and site removal also updates user relationships. Review these behaviors when
changing payloads or cleanup logic. The collection does not provide device
detachment or transactions across multiple API requests.

See the [module reference](modules.md), [onboarding](onboarding.md) and
[offboarding](offboarding.md) guides for the operation-specific behavior.

## CI and releases

Build a local archive with:

```sh
ansible-galaxy collection build --output-path dist
```

The archive is named `netauto-fortiportal-VERSION.tar.gz`, using the version from
`galaxy.yml`. Collection versions are maintained independently of any previous
standalone module versions.

The GitHub Actions workflow runs validation for pushes and pull requests. After
successful validation, a push to `main` can publish a versioned collection
archive to GitHub Releases. See [Releases](releases.md) for version selection,
repository permissions and retry handling.

For installation and migration, see [Installation](installation.md). For
credentials, TLS trust and session handling, see
[Authentication and API access](authentication.md).

## Lint checks

The CI workflow defines Ruff and yamllint versions and rules directly in
`.github/workflows/ci.yml`. To repeat these checks locally, install the
listed tools and run the commands from the corresponding workflow steps.
Ansible-Lint also checks both playbooks with a temporary installed collection.
