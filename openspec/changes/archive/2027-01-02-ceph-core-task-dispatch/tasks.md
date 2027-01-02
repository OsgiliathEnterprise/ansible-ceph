# Tasks

## 1. Defaults and canonical inventory groups

- [x] 1.1 Add `ceph_core_orchestration: false` and canonical Ceph inventory group variables while retaining existing upstream group-name variables; verify the default is false and all group variables resolve through Ansible syntax checking.
- [x] 1.2 Replace inline group-name defaults and hardcoded group lookups in role tasks with the canonical variables; verify no divergent group derivation remains and `ansible-lint` passes.

## 2. Hybrid play and core dispatcher

- [x] 2.1 Restructure `playbooks/deploy.yml` into the linear core play with `ceph_core_orchestration=true`, followed by the existing RGW and NFS plays with `serial: 1`; verify syntax checking succeeds and the parsed play order, host targets, error policy, and serial values match the design.
- [x] 2.2 Add default-off, group-conditional dispatch to `tasks/main.yml` for bootstrap, monitors, managers, OSDs, and metadata servers in dependency order while preserving phase privilege boundaries; verify syntax checking succeeds and a focused dispatch test selects only the phases applicable to each synthetic host group.
- [x] 2.3 Insert explicit handler flushes between every core phase; verify the rendered task sequence contains each flush boundary and `ansible-lint` passes.

## 3. Mixed-group correctness and focused tests

- [x] 3.1 Derive OSD host lists and the finalization host from the OSD inventory group instead of `ansible_play_hosts_all`; add local assertions using synthetic OSD and non-OSD hosts to `tests/orchestration-dispatch.yml` and verify `ansible-playbook tests/orchestration-dispatch.yml` passes.
- [x] 3.2 Audit and guard group-scoped `run_once` actions in monitor, OSD, and gateway tasks; extend `tests/orchestration-dispatch.yml` to prove each action selects an intended group member and verify the test plus `ansible-lint` pass.
- [x] 3.3 Verify default role inclusion remains preparation-only and opt-in dispatch skips non-member daemon groups in the focused test; confirm the test covers both modes without changing the three-VM Molecule topology.

## 4. Documentation and platform synchronization

- [x] 4.1 Update `README.md` and `AGENTS.md` with the opt-in orchestration boundary, hybrid play structure, and remaining serial gateway plays; verify the documented entry points and task-flow graph match the implementation.
- [x] 4.2 Apply the platform documentation update workflow for affected role documentation, topology, and variable references; verify `npm run docs:build` from the platform root succeeds, generates `build/site/search-index.js`, and passes the required structure and personal-detail scans.

## 5. Integration verification

- [x] 5.1 Run Ansible syntax checks and the role lint environment for all changed playbooks and focused tests; verify every command exits successfully.
- [x] 5.2 Run the host-OS-matched Molecule destroy, `converge-monorepo`, `idempotence-monorepo`, and `verify-monorepo` cycle; verify monitor quorum, active manager, healthy OSDs, IdM-trusted S3 HTTPS operations, Kerberized NFS mounts, zero unexpected reconvergence changes, and no more than three VMs.
- [x] 5.3 Destroy the Molecule scenario after verification is green; verify no scenario VMs remain running.
