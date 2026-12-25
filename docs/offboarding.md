# Customer offboarding

[Back to README](../README.md)

## Workflow

[playbooks/offboarding.yml](../playbooks/offboarding.yml) refreshes FortiManager/FortiAnalyzer data, looks up the customer organization by name, and removes empty resources using the resolved organization ID.

## Prerequisites and inputs

First decommission or detach devices through your established FortiManager/FortiPortal process. The collection does not implement device detachment. Emptiness follows the existing modules' VDOM-based check; review AP/switch resources separately where applicable.

## Run the playbook

```sh
ansible-playbook playbooks/offboarding.yml -e @customer.yml -e @vault.yml --ask-vault-pass
```

## Execution and retries

### Synchronization and cleanup

The playbook first triggers polling for FortiManager and FortiAnalyzer (using the explicitly configured `fortimanager_id` and `fortianalyzer_id`), then looks up `customerid`. A successful poll request starts synchronization; cleanup tasks retry while the appliance updates its data. Each API task retries 12 times with a 10-second delay.

If lookup reports the organization as not found, the playbook displays an informational message and skips cleanup. Other lookup errors still fail. When the organization exists, the playbook removes all its empty sites, cleans their references from multi-organization users, then removes the organization if it has no remaining VDOMs. It fails if FortiPortal still reports the organization as nonempty. Repeated offboarding runs still perform refresh and lookup, but skip deletion when the organization is already absent.

### Remove a single site

For a single empty site, call `netauto.fortiportal.site` with `state: absent`, `org_id`, and `site_name`. With `site_name` omitted, the module considers every empty site in that organization. Named deletion restricts removal to the matching empty site.

### User relationships

Organization deletion also cleans up user assignments. Users referencing the organization through their legacy `customer` field, or users with no remaining multi-organization assignment, are deleted by the existing workflow. Other multi-organization assignments are preserved when the user can be patched. Review these relationships before deleting a customer organization.

## Check mode and limitations

Review the [module limitations](modules.md#check-mode-and-limitations) before cleanup. Backend polling requires a live request.

## Related guides

See [installation](installation.md) for the customer and Vault files,
[authentication](authentication.md) for connection settings and the
[module reference](modules.md) for module behavior.
