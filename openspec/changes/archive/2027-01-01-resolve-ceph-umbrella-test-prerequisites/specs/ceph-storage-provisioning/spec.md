# Spec Delta

## ADDED Requirements

### Requirement: Umbrella dependency resolution rejects incompatible roles
`tcharl.ceph` SHALL resolve the pinned `ceph-ansible` commit `77af0127270f5094a65f4dc2fc4ef43c4e9367ee` for Umbrella deployments and SHALL reject a preexisting Squid-only role instead of silently selecting it.

#### Scenario: Dependency resolution honors the Umbrella pin
- **WHEN** `molecule dependency` runs with a preexisting Squid-only `ceph-ansible` installation
- **THEN** the pinned Umbrella-compatible roles, modules, and collections install cleanly without modifying tracked files, and the resolved role is the pinned commit

#### Scenario: An incompatible role is rejected
- **WHEN** dependency resolution can select only the old Squid-only role
- **THEN** dependency or convergence fails explicitly before any daemon or storage task runs

### Requirement: Umbrella image selection matches the target architecture
Umbrella Molecule verification SHALL select a verified Umbrella-compatible image matching the target guest architecture: ARM/aarch64 targets use an ARM image and x86-64 targets use an x86-64 image. It SHALL NOT silently substitute another architecture or report unsupported verification as passing.

#### Scenario: ARM target uses an ARM image
- **WHEN** `converge-monorepo`, `idempotence-monorepo`, and `verify-monorepo` run on an ARM/aarch64 guest with a verified ARM-compatible Umbrella image
- **THEN** the ARM image is selected, at most 3 VMs are created, replay reports zero unexpected changes, and all cluster, S3 HTTPS, and NFSv4 verifier assertions pass

#### Scenario: x86-64 target uses an x86-64 image
- **WHEN** `converge-monorepo`, `idempotence-monorepo`, and `verify-monorepo` run on an x86-64 guest with a verified x86-64-compatible Umbrella image
- **THEN** the x86-64 image is selected and the same three-VM verification assertions pass

#### Scenario: Incompatible or unavailable image is rejected
- **WHEN** no verified image compatible with the selected guest architecture is available
- **THEN** verification fails explicitly before any Ceph daemon or storage task runs and is not marked passed
