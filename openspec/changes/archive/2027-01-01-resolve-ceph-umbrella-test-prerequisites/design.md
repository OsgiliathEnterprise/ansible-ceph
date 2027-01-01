# Design

## Context

On this macOS host, both the controller and earlier Parallels guests reported ARM (`arm64`/`aarch64`). `molecule dependency` reported the old `ceph-ansible` commit `3e582329b0433c8a91b3f69c7709714c7e5824a2` as already installed and did not force the Umbrella pin. The local and installed role files were identical Squid-only copies. The official `quay.io/ceph/ceph:v21.2.2` OCI index was subsequently verified to contain amd64 and arm64/v8 manifests, and both layers contain the required monitor, manager, OSD, MDS, RGW, and Ganesha binaries. Earlier create attempts were interrupted or failed during FreeIPA preparation and their VMs were destroyed. A later ARM64 Parallels lifecycle passed with the verified arm64 manifest; final cleanup left no active VMs. See `proposal.md` for motivation.

## Goals / Non-Goals

**Goals:**

- Make the role-local dependency and role-path configuration honor the pinned Umbrella-compatible `ceph-ansible` revision.
- Select and validate an Umbrella-compatible image matching the target guest architecture.
- Verify the complete VM lifecycle on a compatible target/image combination, without touching live storage.

**Non-Goals:**

- No direct edit to `community/ceph-ansible` or another role; those require their own OpenSpec change.
- No silent cross-architecture fallback or claim that an unsupported/skipped test passed.
- No live daemon, storage, export, or mount operation and no change to the three-VM test ceiling.

## Decisions

1. **Fix role resolution in `tcharl.ceph`, not the upstream checkout.** Adjust the role-local dependency/path setup so the pinned revision is selected, and verify the selected source revision before convergence. Fail with an actionable version-mismatch error if a Squid-only role remains selected. Forcing a Galaxy reinstall alone is rejected because an existing local role can still shadow it.
2. **Validate target architecture and CPU features in `tasks/check_system.yml`.** Enforce explicit image tags (rejecting `latest`), `ceph_release_num.umbrella == 21`, Fedora on `x86_64` or `aarch64`, and `x86-64-v3` CPU features on `x86_64` targets directly inside `tasks/check_system.yml` so both production deployments and Molecule fail closed before daemon deployment.
3. **Use a bounded, clean VM workflow.** After the prerequisites pass, run destroy, create, converge-monorepo, verify-monorepo, idempotence-monorepo, and destroy on a compatible target/image combination with enough time for FreeIPA preparation. Interruption or timeout must trigger cleanup and must not mark the task complete.

## Risks / Trade-offs

- [A preexisting role shadows the pin] → [Check role-path precedence and selected revision; fail closed before convergence].
- [An image does not match the target architecture] → [Select a verified ARM or x86-64 image for the target and fail closed if neither is available; never cross-substitute].
- [FreeIPA preparation can exceed ten minutes] → [Use a longer background run and destroy the scenario on interruption].

## Migration Plan

1. Implement the role-local resolution and architecture-aware image selection/guards; run lint, syntax, and synthetic ARM, x86, and missing-image checks.
2. On a compatible target/image combination, run the complete destroy/create/converge/verify/idempotence/destroy workflow and inspect the results.
3. If the pinned role or compatible image/guest is unavailable, document the blocker and leave verification incomplete. No live-cluster phase is authorized by this change.
