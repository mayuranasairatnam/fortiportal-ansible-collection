# Customer onboarding

[Back to README](../README.md)

## Workflow

[playbooks/onboarding.yml](../playbooks/onboarding.yml) implements the supplied onboarding sequence with collection-qualified module names and explicit connection parameters in each FortiPortal task.

## Prerequisites and inputs

Required inputs are the connection variables, `customerid`, `device_name`, `site_name`, `fortimanager_id`, and `fortianalyzer_id`. Set `device_name` to the exact FortiGate device name and `site_name` to the intended site label, for example `customer-fw-001,Zurich`. Set the FortiManager and FortiAnalyzer IDs explicitly to the backend IDs in your FortiPortal deployment; no default IDs are assumed. Override `fortiportal_report_names` to select different reports; names must exist in FortiPortal.

## Run the playbook

```sh
ansible-playbook playbooks/onboarding.yml -e @customer.yml -e @vault.yml --ask-vault-pass
```

## Execution and retries

### Provisioning sequence

1. Validate the customer ID, device name, and site name.
2. Trigger FortiManager and FortiAnalyzer polling.
3. Create the organization, or reuse its existing ID.
4. Assign the customer ADOM.
5. Create the named site, or reuse its existing ID.
6. Wait for available VDOMs matching the exact FortiGate device name and assign them to the site.
7. Assign the configured reports to the organization.

### Synchronization and retries

Most operations retry 12 times with a 10-second delay. Refresh requests start polling; their successful response does not prove that synchronization has completed. Device assignment uses one internal availability attempt per Ansible retry, avoiding nested long polling. A missing matching VDOM now fails the module, so `until: device_result is succeeded` is sufficient and no `failed_when` override is needed.

## Check mode and limitations

Organization and site creation reuse existing resources. Refresh, ADOM assignment, device assignment, and report assignment can repeat API writes. The workflow is not transactional and cannot be used end to end in check mode: newly created organization/site IDs are unavailable until creation, and three modules do not support check mode.

Device assignment retains the supplied module's replacement semantics: its site PUT sends the selected VDOM IDs and empty AP/switch lists. Use it for the intended new firewall site; review existing site assignments before reusing it on a populated site. An empty device name selects all available VDOMs when calling the module directly; the onboarding playbook requires a nonempty name.

## Related guides

See [installation](installation.md) for the customer and Vault files,
[authentication](authentication.md) for connection settings and the
[module reference](modules.md) for module behavior.
