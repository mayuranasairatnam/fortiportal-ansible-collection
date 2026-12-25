# Installation and configuration

[Back to README](../README.md)

## Requirements

| Component | Requirement |
| --- | --- |
| Ansible Core | See [runtime requirements](../meta/runtime.yml) |
| Python | 3.12–3.14 on the controller |
| Python dependency | `requests>=2.31.0,<3.0.0` on the module execution host |
| Network | HTTPS access from the execution host to FortiPortal |
| Authentication | Username and password |

The example playbooks use `hosts: localhost` and `connection: local`. Install
Python dependencies in the environment used to execute Ansible. The maintainer reports live testing with FortiPortal **7.4.8 through 7.4.12,
inclusive**. FortiManager and FortiAnalyzer versions were not specified; see
[development](development.md) for the validation scope.

## Install the collection

### Install a release

Download the collection `.tar.gz` asset from
[GitHub Releases](https://github.com/mayuranasairatnam/fortiportal-ansible-collection/releases/latest).
Install a compatible Ansible Core release first. Replace `VERSION` with the downloaded version.

```sh
python3 -m pip install 'requests>=2.31.0,<3.0.0'
ansible-galaxy collection install ./netauto-fortiportal-VERSION.tar.gz
ansible-doc netauto.fortiportal.organization
```

Use the collection asset, rather than GitHub's generated source archives.
No publication to Ansible Galaxy is configured. Use the fully qualified module
names such as `netauto.fortiportal.organization` in playbooks.

### Build from source

```sh
git clone https://github.com/mayuranasairatnam/fortiportal-ansible-collection.git
cd fortiportal-ansible-collection
core_spec=$(awk -F"'" '/^requires_ansible:/ {print $2}' meta/runtime.yml)
python3 -m pip install "ansible-core${core_spec}" 'requests>=2.31.0,<3.0.0'
ansible-galaxy collection build --output-path dist
ansible-galaxy collection install dist/netauto-fortiportal-*.tar.gz --force
```

Install the archive as a collection. Shared imports and documentation fragments
require the collection layout; keep modules in `plugins/modules`.
When several archives exist in `dist`, select the intended version explicitly.

## Configure the playbook

From a source checkout, copy [playbooks/vars/example.yml](../playbooks/vars/example.yml)
to a private customer variables file. Set the host, username, customer, device
and site values for your deployment. For onboarding and offboarding, replace
the `null` values for `fortimanager_id` and `fortianalyzer_id` with the backend
IDs from FortiPortal. Both must be configured explicitly; no default IDs are
assumed. The host is a hostname/IP with an optional
port, for example `portal.example.com:8443`, without a scheme or path.

```sh
ansible-vault create /secure/path/fortiportal-vault.yml
```

Add these values inside the encrypted file:

```yaml
vault_fortiportal_password: "replace-with-password"
```

The example customer variables reference these Vault values. Pass both files
when running a playbook:

```sh
ansible-playbook playbooks/onboarding.yml -e @/secure/path/customer.yml -e @/secure/path/fortiportal-vault.yml --ask-vault-pass
```

See [authentication](authentication.md) for TLS trust and connection options,
and the [onboarding](onboarding.md) and [offboarding](offboarding.md) guides
for workflow-specific inputs.

## Connection settings

Use a FortiPortal username and password. Each module requests a session token and attempts logout after use. See [connection settings](authentication.md#connection-settings).

## First run

Check the installed module documentation with `ansible-doc netauto.fortiportal.organization` before running the onboarding playbook.

## Updates and migration

### Namespace migration

Install a newer archive with `ansible-galaxy collection install <archive> --force`.
The collection namespace is **`netauto`** and the collection name is
**`fortiportal`**. Update older playbooks from `fortinet.fortiportal.<module>`
to `netauto.fortiportal.<module>`. Python extensions must import from
`ansible_collections.netauto.fortiportal`. Archive names now start with
`netauto-fortiportal-`.

For older standalone modules, use the resource names listed in the
[module reference](modules.md). Connection parameters and example variables
retain the `fortiportal_` prefix. Resource-specific parameter names are retained.

### Authentication migration

The collection now obtains its API session token using only
`fortiportal_username` and `fortiportal_password`. Remove the old
`fortiportal_bearer_token` argument from custom tasks and its Vault variable
from inventories and encrypted files. The argument is no longer supported.
Session tokens are generated at login and invalidated at logout; no manually
created API key is required.

## TLS certificate verification

Keep certificate verification enabled. Check the hostname and trust chain on the execution host if a connection fails.
