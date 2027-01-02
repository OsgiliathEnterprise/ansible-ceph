# Design

## Context

See `proposal.md` for motivation. The pinned upstream `ceph-nfs` unit always includes an RGW keyring bind mount, but `tasks/nfs-container-prerequisites.yml` currently creates gateway keyrings only for declared export backends. A CephFS-only deployment therefore lacks the mount source and Podman exits before Ganesha starts.

## Goals / Non-Goals

**Goals:**

- Make CephFS-only gateway provisioning satisfy the upstream mount contract without changing the upstream role.
- Keep reconvergence idempotent and preserve existing RGW behavior.

**Non-Goals:**

- No vendored upstream edits, new CephX principal for an unused RGW, export-policy changes, image changes, or live-cluster operations.

## Decisions

1. **Create a placeholder mount source only for CephFS-only gateways.** When `ceph_nfs_has_rgw_exports` is false, create the RGW keyring parent directory and an empty `keyring` file with `copy` and `force: false`, using the existing Ceph ownership and modes. This satisfies Podman's mount-source check without creating an unused RGW CephX principal. Always creating a real RGW key was rejected because it grants unnecessary capabilities; editing or replacing the upstream systemd template was rejected because it duplicates vendored behavior.
2. **Leave RGW-export deployments unchanged.** When RGW exports exist, the existing `ceph_key` path creates and reconciles the real keyring. If RGW exports are added later, that path replaces the placeholder with the real key.
3. **Verify behavior at both levels.** Add synthetic checks for the conditional, idempotent mount-source tasks and run the host-OS Molecule convergence/reconvergence checks for a CephFS-only gateway.

## Risks / Trade-offs

- [An empty file could be mistaken for a real keyring] → It is created only when no RGW exports are declared, is never used for RGW authentication, and is replaced by `ceph_key` if RGW exports are added later.
- [The upstream unit may change its mount contract] → Keep the placeholder scoped to the pinned upstream behavior and cover it with synthetic and Molecule checks.

## Migration Plan

Converge the role to create the placeholder on affected gateways. Rollback is to remove the new tasks; any existing placeholder is harmless and is not deleted.
