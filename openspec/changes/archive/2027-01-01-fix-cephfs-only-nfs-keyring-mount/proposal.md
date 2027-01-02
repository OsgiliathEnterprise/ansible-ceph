# Proposal

## Why

A CephFS-only NFS gateway fails before Ganesha starts because the upstream `ceph-nfs` systemd unit unconditionally bind-mounts an RGW keyring path, while the role creates that path only when RGW exports are declared. The running Molecule VM confirmed Podman status `125` for the missing mount source; creating an empty mount source allowed Ganesha to initialize and listen on port 2049.

## What Changes

- Ensure CephFS-only gateways provision an idempotent empty RGW keyring mount source without creating an unused RGW CephX principal.
- Preserve the existing RGW keyring behavior when RGW exports are declared and preserve all export, Kerberos, image, and daemon settings.
- Add synthetic and Molecule coverage for CephFS-only startup and reconvergence.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ceph-storage-provisioning`: CephFS-only NFS gateways must start and remain idempotent without requiring an RGW export or RGW keyring.

## Impact

Affects `tcharl.ceph` NFS prerequisite tasks and verification. It does not modify the upstream `ceph-ansible` checkout or authorize live-cluster changes.
