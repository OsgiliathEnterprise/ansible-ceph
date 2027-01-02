# Proposal

## Why

Ceph currently schedules every daemon phase through separate plays in `playbooks/deploy.yml`, while `tcharl.ansible_orchestration` demonstrates a group-based dispatch pattern in `tasks/main.yml`. Ceph needs the reusable task-dispatch pattern for its core phases without losing its strict play-level ordering, serial gateway handling, or compatibility for consumers that include the role only for preparation.

## What Changes

- Add an explicit, opt-in core orchestration mode to `tasks/main.yml`. When enabled by the deployment playbook, it schedules bootstrap and the monitor, manager, OSD, and metadata-server phases according to each host's inventory groups after common preparation.
- Restructure `playbooks/deploy.yml` so its core play invokes that orchestration mode, while the RGW and NFS phases remain separate plays with `serial: 1` in their existing dependency order.
- Preserve preparation-only behavior for direct default role inclusion when core orchestration is not explicitly enabled. The reusable `playbooks/deploy.yml` entry point remains the public full-cluster deployment interface.
- Centralize inventory group names and adjust group-sensitive task assumptions, including OSD play-host calculations, `run_once` targeting, and handler flushing, so the new dispatch does not change deployment semantics.
- Update Molecule convergence and role documentation to exercise and explain the hybrid orchestration.

## Capabilities

### New Capabilities

- `ceph-role-orchestration`: opt-in, group-scoped dispatch of Ceph core phases through the role's main task entry point while retaining playbook-level gateway orchestration and preparation-only default inclusion.

### Modified Capabilities

None. The existing `ceph-storage-provisioning` requirements continue to define the required cluster, storage, gateway, and Molecule behavior; this change changes how that behavior is orchestrated rather than those outcomes.

## Impact

Affected files include `tasks/main.yml`, `playbooks/deploy.yml`, role group-name variables, group-sensitive tasks under `tasks/`, Molecule convergence playbooks, and role documentation. No role dependencies or inventory topology changes are planned. The change must preserve monitor quorum, OSD health, RGW credential handoff to NFS, idempotence, and the existing three-VM scenarios.
