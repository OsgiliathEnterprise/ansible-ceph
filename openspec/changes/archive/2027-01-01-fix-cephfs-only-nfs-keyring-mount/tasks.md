# Tasks

## 1. CephFS-only mount-source reconciliation

- [x] 1.1 Add conditional RGW mount-parent and empty-keyring tasks for gateways without RGW exports, preserving existing RGW keyring reconciliation; verify the task definitions have the intended paths, conditions, ownership, modes, and `force: false` behavior.
- [x] 1.2 Add focused synthetic coverage for CephFS-only and RGW-export cases; verify the tests pass and repeated placeholder reconciliation is idempotent.

## 2. Integration verification

- [x] 2.1 Run `tox -e lint` and the host-OS Molecule converge, reconverge, and verify workflow; verify Ganesha remains active, port 2049 listens, and reconvergence reports no unexpected changes.

## Workflow follow-up

- Archive the change after review and completion of the tracked tasks.
