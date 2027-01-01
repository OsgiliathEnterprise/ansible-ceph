# Tasks

## 1. Role compatibility behavior

- [x] 1.1 Add `ceph_nfs_allow_set_io_flusher_fail: false` to the role defaults and compose Ganesha's core overrides so an enabled containerized deployment renders `Allow_Set_Io_Flusher_Fail = true;` alongside `Protocols = 4;`; verify enabled and default-disabled synthetic rendering and run `tox -e lint` successfully.
- [x] 1.2 Add focused synthetic checks for the enabled and default-disabled rendering contracts and verify they pass without provisioning a cluster.

## 2. Molecule opt-in and verification

- [x] 2.1 Enable the compatibility setting only in the shared Molecule cluster variables and extend the shared checks to assert the rendered option, running Ganesha service, and port 2049 while retaining the existing Kerberos, export, CIDR, image, and confinement checks; verify the checks are collected successfully.
- [x] 2.2 Add a local synthetic check that the Molecule opt-in is present and the non-Molecule default remains disabled, and verify it passes.

## 3. Operator documentation

- [x] 3.1 Document the new default-off variable and its unprivileged-container compatibility trade-off in `docs/modules/ROOT/pages/how/reference/role-variables.adoc`; verify the Antora documentation build succeeds and the personal-detail and auto-generated-marker gates pass.

## 4. Isolated integration verification

- [x] 4.1 Run the macOS Parallels destroy → converge-monorepo → verify-monorepo → reconverge → destroy workflow; verify converge and verification exit 0, reconvergence is idempotent, and `vagrant global-status` reports no active environments. Do not run any live-cluster phase.
- [x] 4.2 Correct the Molecule NFS round-trip assertion by removing the self-named directory check and retaining the parent-directory and created-file checks; verify the corrected check is collected and flake8 passes.

- [x] 4.3 Correct the Molecule CIDR check to use the gateway's non-loopback IPv4 address and accept only Ganesha's server-reported `No such file or directory` response as an additional denial, while retaining explicit denial and unauthorized-write checks; verify test collection and flake8 pass.
- [x] 4.4 Start `rpc-gssd.service` after normal keytab enrollment or validation with an idempotent `ansible.builtin.systemd` task and without changing export or Kerberos security settings; verify `tox -e lint` passes. Full isolated workflow verification remains task 4.1.
