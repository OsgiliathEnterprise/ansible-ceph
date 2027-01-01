# Design

## Context

`tcharl.ceph/tasks/nfss.yml` delegates Ganesha configuration to the pinned `ceph-nfs` role. Its upstream template renders `NFS_Core_Param` from `ganesha_core_param_overrides`, currently `Protocols = 4;`. The pinned `quay.io/ceph/ceph:v21.2.2` image contains Ganesha 9.16, and the Molecule logs show that its unprivileged Podman container cannot set `PR_SET_IO_FLUSHER` (`EPERM`). The existing three-VM topology and all export, Kerberos, image, and mount declarations must remain unchanged.

## Goals / Non-Goals

**Goals:**

- Provide an explicit boolean compatibility setting and render Ganesha's supported EPERM-tolerance option only for an enabled containerized NFS deployment.
- Enable that setting in the shared Molecule configuration and prove Ganesha startup, stable reconvergence, and preservation of the existing NFS policy.

**Non-Goals:**

- No live Ceph or NFS daemon changes, no maintenance-window action, and no production migration.
- No container capability escalation, Kerberos security-policy workaround, export-policy change, pool-policy change, image-pin change, monitor-topology change, or dependency-pin change.

## Decisions

1. **Add a role-owned default-off boolean.** Define `ceph_nfs_allow_set_io_flusher_fail: false` in `tcharl.ceph/defaults/main.yml`. When it is true and `containerized_deployment` is true, compose the existing core overrides with `Allow_Set_Io_Flusher_Fail = true;`; otherwise retain only the existing `Protocols = 4;` override. This reuses the upstream template and pinned role instead of editing vendored code. Unconditionally enabling the option or adding `CAP_SYS_RESOURCE` was rejected because those approaches silently change deployment behavior or privilege.
2. **Opt in only in Molecule.** Set the boolean to true in `molecule/common/cluster-vars.yml`, which is used by the containerized Molecule scenarios. Non-Molecule callers retain the safe default and must explicitly choose the compatibility behavior after reviewing its trade-off.
3. **Verify externally visible behavior.** Extend the shared Molecule checks to assert the rendered core option and a running Ganesha service, while retaining the existing version, Kerberos identity, export-policy, CIDR, and client I/O checks. Add local synthetic rendering checks for both enabled and default-disabled inputs so the default-off contract is tested without a cluster.
4. **Validate without live resources.** Run lint and synthetic checks, then the host-OS Parallels destroy → converge-monorepo → verify-monorepo → reconverge → destroy workflow. Do not run any live-cluster phase.

5. **Correct the round-trip test without changing NFS configuration.** Remove the assertion that expects a newly created directory to contain an entry named after itself. Retain the parent-directory assertion and the later file-listing assertion. This is a test-only correction and does not alter exports, automount configuration, Kerberos, or daemon settings.
6. **Correct the CIDR test without weakening its denial contract.** Use the gateway's non-loopback IPv4 address rather than the duplicate loopback hostname resolution. Accept only Ganesha's server-reported `No such file or directory` response as an additional expected denial, retain explicit permission errors, and retain the unauthorized-write check. The allowed consumer mount remains the positive control; no export ACL or security setting changes.
7. **Start the GSS service after keytab enrollment.** Add an idempotent `ansible.builtin.systemd` task for `rpc-gssd.service` during normal NFS gateway provisioning, after keytab enrollment or validation. Do not set `enabled` because the unit is static; the existing NFS client target handles subsequent boots once the keytab exists. This is service lifecycle provisioning, not a live-cluster action or a Kerberos security-policy change.

## Risks / Trade-offs

- **Ignoring `EPERM` can lose the IO-flusher protection** → keep the setting default-off, document the unprivileged-container assumption, and enable it only as an explicit Molecule compatibility choice.
- **String composition can drop existing core parameters** → preserve `Protocols = 4;` and test both enabled and disabled rendering.
- **A configuration change can trigger unnecessary restarts** → make rendering deterministic and require no unexpected changes on reconvergence.

## Migration Plan

The role default remains unchanged for existing callers. Molecule opts in explicitly; rollback is to remove that test override or revert the role change. There is no live migration or rollback action in this change.
