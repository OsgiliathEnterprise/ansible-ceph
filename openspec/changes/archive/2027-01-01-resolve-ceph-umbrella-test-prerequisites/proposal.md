# Proposal

## Why

The Ceph Umbrella role cannot be verified if dependency resolution leaves an older Squid-only `ceph-ansible` role in use, or if an incompatible guest architecture/CPU is used. The official `quay.io/ceph/ceph:v21.2.2` index is verified for both amd64 (requiring x86-64-v3) and arm64/v8. Verification must use a compatible target/image combination and must not treat an interrupted or incompatible scenario as successful verification.

## What Changes

- Ensure dependency installation and Molecule convergence resolve the pinned Umbrella-compatible `ceph-ansible` commit `77af0127270f5094a65f4dc2fc4ef43c4e9367ee`, failing explicitly if a preexisting Squid-only installation would be selected instead.
- Select a verified Umbrella-compatible OCI image matching the target architecture using explicit per-architecture reference/platform entries. The verified v21.2.2 index provides amd64 and arm64/v8; missing or mismatched references fail rather than substituting another architecture.
- Preserve the existing three-VM test ceiling and keep all implementation and verification away from the live Ceph cluster. Any amendment to another role must use that role's own OpenSpec process.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ceph-storage-provisioning`: dependency resolution must honor the pinned compatible role, and Molecule verification must select an architecture-compatible image rather than claiming success on an unsupported guest.

## Impact

Affects `tcharl.ceph` dependency/path configuration, system/architecture validation in `tasks/check_system.yml`, reusable `playbooks/deploy.yml`, and Molecule verification documentation. It does not authorize live daemon, storage, export, or mount changes.
