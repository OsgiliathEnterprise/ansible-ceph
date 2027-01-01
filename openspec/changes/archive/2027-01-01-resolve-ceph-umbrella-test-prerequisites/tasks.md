# Tasks

## 1. Dependency resolution

- [x] 1.1 Correct role-local dependency and role-path resolution so the pinned `ceph-ansible` commit `77af0127270f5094a65f4dc2fc4ef43c4e9367ee` is selected even when a Squid-only installation already exists; verify a fresh `molecule dependency` run and the resolved role revision without modifying tracked upstream files or editing another role directly.
- [x] 1.2 Add a fail-closed pre-converge check for an incompatible selected role; verify a synthetic stale-role case fails before any daemon or storage task and run playbook syntax and lint checks.

## 2. Architecture and Molecule verification

- [x] 2.1 Add architecture-aware Umbrella image selection and compatibility checks; verify an ARM/aarch64 target selects an ARM image, an x86-64 target selects an x86-64 image, and a missing or mismatched image fails before daemon or storage tasks without running a live storage phase.
- [x] 2.2 Update Molecule scenario documentation and verification guidance for architecture-specific images while preserving the three-VM topology; run the relevant lint and documentation checks.
- [x] 2.3 On a compatible target/image combination, run destroy, create, `converge-monorepo`, `verify-monorepo`, `idempotence-monorepo`, and destroy; verify every stage exits 0, replay has no unexpected changes, all Testinfra assertions pass, and `vagrant global-status` reports no active environments. If no compatible target/image combination is available, document the blocker and leave this task incomplete.
  **Verification:** The ARM64 Parallels lifecycle passed with `quay.io/ceph/ceph:v21.2.2` and the pinned role. `create-monorepo`, `converge-monorepo`, `verify-monorepo` (17 passed, 28 applicability skips, 0 failed), and `idempotence-monorepo` (zero changes) all exited 0. Final destroy exited 0; `vagrant global-status` and `prlctl list` show no active VMs.

## Workflow follow-up

- Archive this change after review and completion of all tracked tasks.
