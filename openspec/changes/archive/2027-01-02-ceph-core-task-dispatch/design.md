# Design

## Context

The current full-cluster entry point is `playbooks/deploy.yml`. Its first play invokes the role's default tasks for preparation, and separate plays then run bootstrap, monitors, managers, OSDs, metadata servers, RGWs, and NFSs. The separate plays provide phase barriers, handler flushing, privilege boundaries, and `serial: 1` gateway execution.

`tcharl.ansible_orchestration` instead invokes its role once from a play targeting a union of host groups and uses `group_names` conditions in `tasks/main.yml` to select host-specific subtasks. Its single-play approach is appropriate there because cross-host readiness gates make convergence order-tolerant. Ceph currently relies on explicit phase ordering and must not be converted into a fully order-tolerant design as part of this change.

## Goals / Non-Goals

**Goals:**

- Reuse group-based dispatch in `tasks/main.yml` for Ceph core phases.
- Preserve the existing full-cluster outcomes, phase dependencies, handler behavior, and serial gateway execution.
- Preserve preparation-only behavior for consumers that include the role without opting into core orchestration.

**Non-Goals:**

- No fully single-play RGW/NFS deployment and no replacement of play-level `serial: 1` with task-level throttling.
- No change to Ceph container images, inventory topology, role dependencies, storage declarations, or gateway export semantics.
- No change to the existing `ceph-storage-provisioning` capability's required outcomes.

## Decisions

### D1 — Use an explicit opt-in orchestration variable

Introduce `ceph_core_orchestration`, defaulting to `false`. `playbooks/deploy.yml` sets it to `true` only in the core play. `tasks/main.yml` performs core phase dispatch only when this variable is true.

This preserves the documented behavior of direct default role inclusion. Unconditionally making `tasks/main.yml` deploy core daemons was rejected because it would silently change existing consumers from preparation-only to deployment.

### D2 — Keep a hybrid play structure

Use one core play targeting the union of the Ceph and core daemon groups, followed by the existing RGW and NFS plays:

```text
Core play: ceph + mons + mgrs + osds + mdss
    |
    +--> tcharl.ceph with ceph_core_orchestration=true
            Common preparation
            Bootstrap
            Monitors
            Managers
            OSDs
            Metadata servers

RGW play: rgws, serial=1
NFS play: nfss, serial=1
```

Set `strategy: linear` explicitly on the core play. Ordered top-level phase includes then retain linear task lockstep across hosts whose included task lists differ. Keep `any_errors_fatal: true`. Do not make privilege escalation global to the core play; preserve the existing privilege requirements on bootstrap and daemon phases.

The RGW and NFS plays remain separate so their serial semantics and RGW-to-NFS host-fact handoff stay intact. A fully merged play was rejected because Ansible play-level `serial` cannot be scoped to only those phases.

### D3 — Dispatch core phases in `tasks/main.yml`

Leave common prerequisites, OSD validation, CRUSH derivation, and requirements in their current order. When `ceph_core_orchestration` is true, dispatch the following phases in this order:

1. `bootstrap.yml` on all core-play hosts.
2. `mons.yml` only on hosts in the monitor group.
3. `mgrs.yml` only on hosts in the manager group.
4. `osds.yml` only on hosts in the OSD group.
5. `mdss.yml` only on hosts in the metadata-server group.

Insert `meta: flush_handlers` after each phase. This reproduces the handler boundary previously supplied by the end of each separate play. The existing gateway task files and their explicit flushes remain unchanged unless a group-name cleanup requires a mechanical adjustment.

### D4 — Centralize groups and correct union-play host assumptions

Add role-level canonical inventory group variables, retaining the existing upstream names where they are already used (`mon_group_name`, `mgr_group_name`, `osd_group_name`, `mds_group_name`, `rgw_group_name`, and `nfs_group_name`). Replace inline defaults and hardcoded group lookups with those shared values.

Before merging core daemon phases into one play, audit group-sensitive tasks:

- Replace OSD calculations based on `ansible_play_hosts_all` with the OSD group's host list.
- Select OSD finalization and health-check hosts from the OSD group, not from the last host in the union play.
- Use group-scoped dynamic includes so `run_once` actions only receive hosts from the intended daemon group; retain existing delegation and the separate serial gateway plays.
- Preserve delegated monitor and IdM operations and their required facts.

These corrections are necessary for mixed-group inventories; the current Molecule topology alone does not exercise all of them.

### D5 — Retain the existing Molecule entry chain and prove parity

Keep `molecule/*/converge.yml` importing `molecule/common/converge.yml`, which imports `playbooks/deploy.yml`. The deployment entry point therefore remains stable for Molecule and other consumers. Scenario files need changes only if the new orchestration variable must be scenario-scoped.

Validate the change with syntax/lint checks and the host-OS-matched Molecule destroy, converge, idempotence, and verify cycle. Update the role README and agent task-flow documentation to describe the opt-in core dispatch and the remaining serial gateway plays.

## Risks / Trade-offs

- [Dynamic includes produce different task lists on different hosts] → Use explicit linear strategy, ordered top-level includes, and phase-boundary handler flushes; prove the sequence with fresh convergence and idempotence runs.
- [Union-play host lists change OSD or `run_once` behavior] → Derive host sets from inventory groups and add focused mixed-group validation where the existing topology does not cover them.
- [Handlers run later than in separate plays] → Flush handlers explicitly between every core phase and verify service readiness before dependents start.
- [Direct role consumers unexpectedly start deploying daemons] → Default `ceph_core_orchestration` to false and document the opt-in boundary.
- [RGW credentials are not available to NFS] → Retain separate RGW and NFS plays with `serial: 1` and preserve their order.
- [The refactor becomes harder to verify than the original plays] → Keep the public playbook entry chain and use the existing cluster, S3, NFS, and idempotence tests as the parity gate.

## Migration Plan

1. Add the default-off orchestration variable and canonical group variables without changing deployment behavior.
2. Restructure the core play and add ordered, group-conditional dispatch to `tasks/main.yml`; leave RGW and NFS plays intact.
3. Apply handler flushes and correct OSD, `run_once`, and other union-play host assumptions.
4. Update documentation and run syntax/lint plus the full host-OS-matched Molecule lifecycle, including reconvergence for idempotence.

Rollback is to restore the previous core plays and default task entry point. No data migration is required. Because orchestration is default-off, direct role consumers require no migration.
