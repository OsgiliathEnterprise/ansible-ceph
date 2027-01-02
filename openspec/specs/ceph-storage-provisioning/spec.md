# Ceph Storage Provisioning Specification

## Purpose

Provisions an IdM-governed Ceph storage cluster pooling logical volumes declared via `tcharl.ansible_volumes` across hosts and exposing host-decorrelated S3 buckets/subbuckets over HTTPS and dedicated Kerberized NFSv4 exports consumable by `tcharl.nfs_client`.

## Requirements

### Requirement: Role instantiation conforms to platform conventions
The `tcharl.ceph` role SHALL follow the platform's standard VM role layout (`galaxy.yml`, `requirements-standalone.yml`, `requirements-monorepo.yml`, `requirements-collections.yml`, Molecule scenarios `default`/`kvm`/`parallels`, `AGENTS.md`, `README.md`) and wire upstream `ceph-ansible` roles and plugins without vendoring them into git.

#### Scenario: Role structure and dependencies resolve
- **WHEN** `molecule dependency` runs for `tcharl.ceph`
- **THEN** `ceph-ansible` roles, modules, and required collections install cleanly without modifying tracked files

### Requirement: Cluster provisioning reaches quorum and active OSDs
Applying `tcharl.ceph` across storage and gateway groups SHALL deploy a containerized Ceph cluster with pinned container images whose monitors achieve quorum and whose OSDs report `up` and `in`.

#### Scenario: Converged cluster reports quorum and healthy OSDs
- **WHEN** `tcharl.ceph` converges on two storage nodes in Molecule
- **THEN** `ceph -s` reports monitor quorum, an active manager, and all declared OSDs `up` and `in`

#### Scenario: Ceph container images are deterministically pinned
- **WHEN** `tcharl.ceph` converges using default version variables
- **THEN** every running Ceph daemon container uses the role's pinned image tag and none uses `latest`

### Requirement: OSDs pool raw logical volumes from `tcharl.ansible_volumes`
`tcharl.ceph` SHALL invoke `tcharl.ansible_volumes` on OSD hosts when LVM management is enabled and translate `lvm_groups` logical volumes marked `ceph_osd: true` into `ceph-osd` `lvm_volumes` entries (with optional `ceph_class` CRUSH device class), failing fast if a marked LV declares a filesystem or mountpoint.

#### Scenario: Multi-host raw LVs join the Ceph cluster as OSDs
- **WHEN** two storage hosts each declare raw `ceph_osd: true` logical volumes in `lvm_groups`
- **THEN** `tcharl.ansible_volumes` creates the VGs and raw LVs and `tcharl.ceph` provisions one Ceph OSD per declared LV into the shared cluster

#### Scenario: Filesystem on an OSD LV is rejected
- **WHEN** an LV marked `ceph_osd: true` also specifies a `filesystem` or `mntp`
- **THEN** convergence fails during assertions with an explicit error before `ceph-osd` runs

#### Scenario: Explicit `ceph_osd_lvm_volumes` overrides automatic mapping
- **WHEN** the operator defines `ceph_osd_lvm_volumes` explicitly
- **THEN** `tcharl.ceph` passes that list verbatim to `ceph-osd` instead of deriving entries from `lvm_groups`

### Requirement: IdM governs host identity, RGW HTTPS, and NFS Kerberos
`tcharl.ceph` SHALL require FreeIPA/IdM governance: enrolling hosts and DNS via `tcharl.ansible_securehost` and `tcharl.ansible_nameserver`, issuing an IdM CA TLS certificate for the RADOS Gateway HTTPS endpoint, and provisioning an IdM `nfs/<gateway>` Kerberos principal, keytab, and NFSv4 ID-mapping domain for NFS-Ganesha.

#### Scenario: RGW serves HTTPS signed by the FreeIPA CA
- **WHEN** a client connects to the gateway's S3 HTTPS endpoint trusting the FreeIPA CA bundle
- **THEN** TLS handshake succeeds with a valid certificate matching the gateway FQDN

#### Scenario: NFS-Ganesha authenticates Kerberos clients in the IdM realm
- **WHEN** `tcharl.ceph` converges on an NFS gateway host
- **THEN** `/etc/krb5.keytab` contains a valid `nfs/<gateway>` principal, `/etc/ganesha/idmap.conf` sets the FreeIPA domain, and `ceph-nfs` serves NFSv4 with Kerberos security

### Requirement: Host-decorrelated S3 buckets and subbuckets via `ceph_exports`
`tcharl.ceph` SHALL create RGW users declared in `ceph_s3_users` and provision `type: s3` entries in `ceph_exports` as either standalone S3 buckets or subbucket prefixes under a `parent_bucket`, without requiring host or LV references in `ceph_exports`.

#### Scenario: S3 bucket and subbucket object round-trip over HTTPS
- **WHEN** `ceph_exports` declares a `type: s3` bucket and a `type: s3` subbucket (`parent_bucket` + `prefix`) and a client performs SigV4 PUT and GET over HTTPS
- **THEN** both the bucket and subbucket prefix exist and PUT/GET round-trips return identical bytes

#### Scenario: S3 bucket placement and object storage classes remain distinct
- **WHEN** a bucket declares `placement_target`
- **THEN** its creation uses the corresponding RGW placement target, and S3 clients choose object storage classes separately

### Requirement: Dedicated NFSv4 exports via `ceph_exports` consumable by `tcharl.nfs_client`
`tcharl.ceph` SHALL render a dedicated NFS-Ganesha dynamic export block for each `type: nfs` entry in `ceph_exports` (supporting `backend: cephfs` and `backend: rgw`, custom `pseudo_path`, and `security: krb5p` by default with `krb5i` or `none` overrides; `none` renders Ganesha `sys`) that `tcharl.nfs_client` can mount unmodified.

#### Scenario: Remote host mounts Ceph NFS export via `tcharl.nfs_client`
- **WHEN** `ceph_exports` declares `type: nfs` exports on the gateway and a second host applies `tcharl.nfs_client` targeting those `pseudo_path`s
- **THEN** FreeIPA automount maps mount the exports over NFSv4 and files written on the client persist in Ceph

### Requirement: 3-VM Molecule scenarios verify convergence and idempotence
`tcharl.ceph` SHALL provide Molecule scenarios (`parallels`, `kvm`, `default`) capped at 3 VMs (`idm`, `ceph-node-1`, `ceph-node-2`) whose convergence, idempotence, and Testinfra verification prove cluster health, IdM-trusted S3 HTTPS bucket/subbucket I/O, and remote Kerberized NFSv4 (`sec=krb5p`) mounts without depending on consumer roles such as `tcharl.nfs_client`.

#### Scenario: Molecule converge, idempotence, and verify pass within 3 VMs
- **WHEN** `converge-monorepo`, `idempotence-monorepo`, and `verify-monorepo` run on the host OS scenario
- **THEN** at most 3 VMs are created, replay reports zero unexpected changes, and all cluster, S3 HTTPS, and NFSv4 verifier assertions pass

### Requirement: Ganesha EPERM compatibility is explicitly configurable
The NFS gateway SHALL expose `ceph_nfs_allow_set_io_flusher_fail` as a boolean compatibility setting, defaulting to `false`. When enabled for a containerized deployment, it SHALL render `Allow_Set_Io_Flusher_Fail = true;` in `NFS_Core_Param`; otherwise it SHALL NOT render that option.

#### Scenario: Compatibility setting is enabled
- **WHEN** a containerized NFS gateway enables `ceph_nfs_allow_set_io_flusher_fail`
- **THEN** the rendered core configuration contains `Allow_Set_Io_Flusher_Fail = true;` and the declared export and Kerberos settings remain unchanged

#### Scenario: Compatibility setting remains disabled by default
- **WHEN** a containerized NFS gateway does not set `ceph_nfs_allow_set_io_flusher_fail`
- **THEN** the rendered core configuration does not contain `Allow_Set_Io_Flusher_Fail`

### Requirement: Enabled Ganesha gateway starts and remains idempotent
When the compatibility setting is enabled, the NFS gateway SHALL start Ganesha, listen on port 2049, and preserve the declared Kerberos and export policy across reconvergence.

#### Scenario: Molecule gateway starts with EPERM tolerance
- **WHEN** the containerized Molecule NFS gateway enables the compatibility setting
- **THEN** Ganesha remains running and listens on port 2049 without changing the pinned image or daemon mount arguments

#### Scenario: Reconvergence preserves gateway policy
- **WHEN** the Molecule NFS gateway is reconverged with unchanged inputs
- **THEN** the Ganesha configuration remains stable and the Kerberos, export, client-restriction, and pool policies remain intact

### Requirement: CephFS-only NFS gateways start without RGW keyrings
The NFS gateway SHALL start and remain running when `ceph_exports` declares only CephFS NFS exports, without requiring an RGW export or an RGW CephX keyring.

#### Scenario: CephFS-only gateway converges
- **WHEN** a containerized NFS gateway declares a CephFS export and no RGW export
- **THEN** Ganesha starts, listens on port 2049, and reconvergence preserves the export and Kerberos policy without creating an RGW CephX principal

### Requirement: Molecule NFS round-trip verification checks actual export contents
The Molecule NFS round-trip check SHALL verify that the parent export contains each newly created directory and that each created file is listed in its parent directory. It SHALL NOT require a newly created directory to contain an entry named after itself.

#### Scenario: Round-trip directory and file assertions
- **WHEN** the Molecule NFS client creates a unique directory and files through the declared exports
- **THEN** the parent listing contains the new directory and the directory listing contains each created filename

### Requirement: Molecule CIDR verification recognizes Ganesha denial responses
The Molecule CIDR check SHALL use the gateway's non-loopback IPv4 address and accept Ganesha's server-reported `No such file or directory` mount response as an expected denial for an unlisted client, while retaining explicit permission-denial handling and rejecting any successful unauthorized write. It SHALL NOT treat client option-parsing failures as proof of denial.

#### Scenario: Ganesha hides an inaccessible export
- **WHEN** an unlisted client cannot mount because Ganesha returns `No such file or directory`
- **THEN** the check recognizes the denial without changing the export ACL or Kerberos security settings

### Requirement: Kerberos GSS service is available after keytab enrollment
Normal NFS gateway provisioning SHALL start `rpc-gssd.service` after `/etc/krb5.keytab` enrollment or validation so a keytab created after boot does not leave Kerberos NFS mounts without the GSS service.

#### Scenario: Keytab is enrolled after boot
- **WHEN** the gateway keytab is enrolled after `nfs-client.target` has started
- **THEN** `rpc-gssd.service` is running and remains stable across reconvergence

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
