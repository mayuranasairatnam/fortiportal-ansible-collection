# Module reference

[Back to README](../README.md)

## Automation scope

Use organization and site IDs from the target deployment. Review assignment and polling behavior before combining modules.

## Connection and parameters

All modules belong to **`netauto.fortiportal`**, for example
`netauto.fortiportal.organization`. Shared connection parameters are listed
in [authentication](authentication.md). Read the installed module documentation
for full argument types, defaults, examples and return values:

```sh
ansible-doc netauto.fortiportal.organization
ansible-doc netauto.fortiportal.site_device
```

## Modules and results

The names below use the `netauto.fortiportal` prefix. Result fields depend
on the operation performed.

| Module | Resource parameters | Behavior and main results | Check mode |
| --- | --- | --- | --- |
| `device_refresh` | `fortimanager_id`, `fortianalyzer_id` | Trigger backend polling; return `polls` | No |
| `organization` | `state`, `customer_name`, `org_ids`, `fortimanager_id` | Create/reuse, look up or remove empty organizations; return `org_id`, deletion and user-cleanup results | Yes |
| `organization_adom` | `adom_name`, `org_id` | Resolve and assign an ADOM; return `adom_id` | No |
| `site` | `state`, `org_id`, `customer_name`, `site_name` | Create/reuse or remove empty sites; return `site_id`, empty/deleted site and user-update results | Yes |
| `site_device` | `org_id`, `site_id`, `device_name`, `poll_retries`, `poll_delay` | Assign matching available VDOMs; return `device_ids` | No |
| `organization_report` | `org_id`, `report_names` | Resolve templates and replace the report selection; return `assigned_reports` | Yes |
| `license_usage_info` | Shared connection parameters only | Read capacity and backend status; return license dictionaries, distribution, top organizations and raw `widget` | Yes |

### Backend IDs

`device_refresh` requires both `fortimanager_id` and `fortianalyzer_id`.
`organization` requires `fortimanager_id` when `state: present`; lookup and
removal do not require it. No default backend IDs are assumed. Use the IDs
of the intended backends in your FortiPortal deployment.

### Creation and removal

Organization and site creation reuse existing resources. Use organization
`state: lookup` to resolve an existing organization without creating it.
Organization `state: absent` removes only empty organizations selected by the
module's arguments. Site `state: absent` with `site_name` restricts cleanup to
that named empty site; omitting the name considers every empty site in the
organization.

Emptiness is based on the modules' VDOM checks. Review AP/switch assignments
separately. Removal also changes user relationships and may delete users; see
[offboarding](offboarding.md) before running cleanup.

### Assignment and polling behavior

Polling requests start synchronization without waiting for the backend to
finish. The example playbooks use Ansible retries; `site_device` uses one
internal availability attempt per playbook retry. Its standalone polling controls
are `poll_retries` and `poll_delay`.

Device matching uses the exact FortiGate device name. An empty name selects all
available VDOMs when the module is called directly; the onboarding playbook
requires a nonempty name. Missing matching VDOMs cause failure.

Device assignment replaces site device lists with the selected VDOM IDs and
empty AP/switch lists. Report assignment replaces the organization's report
selection. Refresh and assignment operations can repeat writes. Review existing
assignments before applying these operations to populated resources.

## Check mode and limitations

Modules that support check mode can still authenticate and read FortiPortal;
they skip resource writes. `device_refresh`, `organization_adom` and
`site_device` do not support check mode. Complete onboarding/offboarding dry
runs are not supported, and simulated creation cannot supply new resource IDs
for later tasks.

Workflows do not provide transactions across API requests or device detachment.
See [onboarding](onboarding.md) and [offboarding](offboarding.md) for
sequencing and operational limits.
