# Spec Delta

## ADDED Requirements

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
