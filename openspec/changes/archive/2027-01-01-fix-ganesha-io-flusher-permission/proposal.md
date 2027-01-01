# Proposal

## Why

The containerized Molecule deployment reaches Ceph monitor quorum, but NFS-Ganesha 9.16 exits before listening on port 2049 because `PR_SET_IO_FLUSHER` returns `EPERM` in the unprivileged container. The role does not currently expose Ganesha's supported compatibility option, so the required end-to-end verification cannot pass.

## What Changes

- Add an explicit `ceph_nfs_allow_set_io_flusher_fail` compatibility variable, defaulting to `false`, and render Ganesha's `Allow_Set_Io_Flusher_Fail = true;` core parameter only when that variable is enabled for a containerized NFS deployment.
- Enable the variable in the containerized Molecule scenario and add coverage for Ganesha startup, the rendered core configuration, reconvergence, and the existing Kerberos/export policy.
- Preserve the pinned Ceph image, export declarations, Kerberos security, client restrictions, pool policy, and daemon mount arguments. This planning change does not authorize live daemon changes.

- Correct the Molecule NFS round-trip assertion so it verifies the parent export and created files without expecting a directory to contain an entry named after itself; this is a test-only correction and does not change server or mount configuration.
- Correct the Molecule CIDR check to use the gateway's non-loopback IPv4 address and recognize Ganesha's server-reported `No such file or directory` response as an expected denial while retaining explicit denial and unauthorized-write checks, and start `rpc-gssd.service` after normal keytab enrollment so the verification can exercise the export rather than fail during client option parsing. These corrections do not change the export ACL, Kerberos security policy, or live-cluster state.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ceph-storage-provisioning`: add reliable Ganesha startup in explicitly enabled unprivileged-container deployments while preserving the declared NFS and identity policy.

## Impact

Affects `tcharl.ceph` role defaults, NFS-Ganesha configuration rendering, and the Molecule verification scenario. No live Ceph or NFS daemon state is changed by the proposal itself.
