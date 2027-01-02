# tcharl.ceph

Deploys a Ceph cluster exposing S3 (RGW) and NFS (Ganesha) mountpoints

## Usage

The default role entry point (`tasks/main.yml`) prepares dependencies and
validates OSD declarations without deploying core daemons;
`ceph_core_orchestration` defaults to `false`. Import `playbooks/deploy.yml`
for full cluster deployment. The playbook opts into
`ceph_core_orchestration: true` only for its linear core play
(`ceph:mons:mgrs:osds:mdss`), which dispatches bootstrap, monitors, managers,
OSDs, and metadata servers in that order with handler flushes between phases.
RGW and NFS then run in separate plays targeting `rgws` and `nfss`, each with
`serial: 1`, in that order:

```yaml
- name: Deploy Ceph cluster
  ansible.builtin.import_playbook: roles/tcharl.ceph/playbooks/deploy.yml
```

Or install from Galaxy:

```bash
ansible-galaxy role install tcharl.ceph
```

For a custom play, set `ceph_core_orchestration: true` explicitly to enable the
core dispatcher. Direct role inclusion without that opt-in remains
preparation-only. The canonical inventory group variables default to `ceph`,
`mons`, `mgrs`, `osds`, `mdss`, `rgws`, and `nfss`.

### OSD logical volumes

On hosts in the `osds` inventory group, set `manage_lvm: true` and declare
raw logical volumes in `lvm_groups`. For example:

```yaml
manage_lvm: true
lvm_groups:
  - vgname: ceph_osds
    disks: [/dev/sdb]
    create: true
    lvmetanames:
      - lvname: osd_data
        size: 8G
        create: true
        ceph_osd: true
        ceph_class: hdd
```

Only select dedicated, expendable disks. Entries marked `ceph_osd: true`
must not define a filesystem, mountpoint, mount, or thin-pool metadata.
They are translated to upstream `lvm_volumes` entries; `ceph_class` is
optional. `lvnames` entries are also accepted, and an explicitly supplied
`ceph_osd_lvm_volumes` list overrides the derived list. Classes from all OSD
hosts produce cluster-wide rules named `ceph-<class>` unless `crush_rules` is
explicitly supplied. Declare every OSD host's volume variables in inventory
or play variables so they are available when the first serial batch runs.

### Cluster defaults

The container image defaults to `quay.io/ceph/ceph:v21.2.2`. Override
`ceph_image_registry`, `ceph_image_name`, and `ceph_image_tag` together when
using another verified image; do not use `latest`. System validation in
`tasks/check_system.yml` enforces Ceph Umbrella `ceph-ansible` compatibility,
Fedora on `x86_64` or `aarch64`, and `x86-64-v3` CPU features on `x86_64`
hosts. Deployment uses
Podman and disables the dashboard. CephX keys use the `aes` format for
compatibility with the pinned `ceph-ansible` role.
`ceph_public_network` defaults to the host's default
IPv4 subnet in CIDR prefix notation; set it explicitly when Ceph uses another
network. `ceph_fsid`
optionally fixes the cluster UUID;
otherwise upstream generates it and recovers it from an existing cluster.
An override that differs from the discovered cluster UUID fails before daemon
configuration rather than silently switching cluster identities.
The RGW address defaults to the host's default IPv4 address; set
`ceph_rgw_address` for another address, or configure the upstream
`radosgw_address`, `radosgw_address_block`, or `radosgw_interface` options.

The small-cluster defaults are `osd_pool_default_size: 1`,
`osd_pool_default_min_size: 1`, and `osd_pool_default_pg_num: 8`.
`ceph_manage_firewall` defaults to `true`, opening active daemon ports via
`tcharl.ansible_routing` in each `ceph_*_firewall_zone` (default `trusted`).
`ceph_osd_memory_target` defaults to 1 GiB and `ceph_rgw_memory_limit` to
`1024m`; `ceph_osd_memory_limit` defaults to `1536m`. Supply additional or overriding Ceph configuration sections through
`ceph_extra_conf_overrides`. Two monitors require both nodes for quorum; use
at least three monitors for production.

FreeIPA integration uses `company_domain`, `idm_group`, and the operator's
`company_realm_password`. Supply the password securely rather than committing
it to inventory.

The experimental `rgws.yml` phase enrolls an `HTTP/<gateway>` principal and
an HTTPS certificate from a dedicated FreeIPA lightweight CA. It listens on
`ceph_rgw_https_port` (default `8443`); clients must trust the FreeIPA CA
bundle and use the gateway's inventory FQDN. The issuing CA name defaults to
`ceph-<company-domain-with-hyphens>` and can be changed with `ceph_idm_ca_name`.
`ceph_certificate_renewal_days` controls when the certificate is renewed
(default 30 days).

Optional LDAP-backed S3 authentication is enabled with
`ceph_rgw_ldap_enabled: true`. Supply an `ldaps://` URI in
`ceph_rgw_ldap_uri`, a search account in `ceph_rgw_ldap_bind_dn`, its
`ceph_rgw_ldap_password` via a secret store, and the users' base DN in
`ceph_rgw_ldap_search_dn`. `ceph_rgw_ldap_dn_attribute` defaults to `uid`;
`ceph_rgw_ldap_search_filter` can narrow access. The gateway must trust the
LDAP server's issuing CA. Do not reuse local RGW user IDs for LDAP users.
LDAP S3 tokens contain the user's password and must be treated as secrets.
Supply the LDAP configuration as cluster-wide inventory variables, available
to every daemon phase that renders the shared Ceph configuration, not just
the RGW play. Otherwise a later phase can remove the LDAP settings.

### Experimental S3 exports

The group-scoped `rgws.yml` phase accepts cluster-wide `ceph_s3_users` and
`ceph_exports` declarations:

```yaml
ceph_s3_users:
  - uid: bucket-owner
    display_name: Bucket owner
  - uid: reports-user
    display_name: Reports user
ceph_exports:
  - type: s3
    export_name: platform-data
    s3_user: bucket-owner
    # Optional existing RGW placement target; immutable after creation.
    # placement_target: fast
  - type: s3
    export_name: reports
    parent_bucket: platform-data
    prefix: reports
    s3_user: reports-user
    scoped_bucket_policy: true
```

Keys are generated by RGW unless both `access_key` and `secret_key` are
provided for a user. Supply explicit keys securely, for example via Ansible
Vault. Generated credentials are available in the gateway's
`ceph_s3_user_credentials` host fact and must be handled as secrets. S3 calls
use HTTPS with `ceph_s3_ca_bundle` (default `/etc/ipa/ca.crt`).

A prefix is an object-key prefix, not a separate bucket. A missing parent
bucket is created using the prefix user as its owner. A scoped policy grants a
different user access only to the declared prefix; it does not restrict the
bucket owner or override other permissions. The role reserves policy statement
IDs beginning with `CephRolePrefix`, reconciles those statements, and
preserves other statements. Bucket placement uses `placement_target`; existing
buckets with a different requested target fail rather than silently retain
their immutable placement. Clients choose object storage classes separately.
This S3 phase remains experimental
until the complete Molecule lifecycle passes.

### Experimental NFS exports

The `nfss.yml` phase remains experimental. Remote Kerberos mounts and I/O
have been verified on SELinux-enforcing hosts with the confined setup
described below.
Run it on the NFS gateway group after the Ceph core and `rgws.yml` phases,
using serial batches of one. NFS and RGW gateways need the same `ceph_exports`
declarations, and the RGW phase must have populated the bucket owner's
`ceph_s3_user_credentials` host fact in the same playbook run.

```yaml
ceph_exports:
  - type: s3
    export_name: platform-data
    s3_user: bucket-owner
  - type: nfs
    export_name: shared-files
    backend: cephfs
    pseudo_path: /shared-files
    # Optional existing CephFS data pool and octal subvolume permissions.
    # storage_class: cephfs_data
    # mode: "0755"
    # Optional IPv4 client restriction (for example, the legacy /24 policy).
    # allowed_clients:
    #   - 192.168.1.0/24
  - type: nfs
    export_name: shared-objects
    backend: rgw
    s3_bucket: platform-data
    pseudo_path: /shared-objects
```

CephFS exports use subvolumes; an existing subvolume with a different
requested pool or mode fails validation. Choose permissions appropriate for
the intended users. The gateway provisions a FreeIPA `nfs/<gateway-fqdn>`
principal and stores its key in the system keytab. Exports use
`security: krb5p` by default. Set `security: krb5i` for integrity-only Kerberos,
or `security: none` for AUTH_SYS (rendered as Ganesha `sys`). The legacy
`insecure` boolean is rejected. `squash` defaults to `Root_Squash` (with
`No_Root_Squash` and `All_Squash` also accepted). When
`allowed_clients` is set, the
export denies unmatched clients (`Access_Type = None`) and grants `RW` only to
the listed IPv4 addresses or CIDRs through a Ganesha `CLIENT` block. Omit it to
retain the existing unrestricted export behavior. The gateway's Ceph admin key and
RGW bucket-owner credentials are sensitive, as are the generated Ganesha
export files.

On SELinux-enforcing hosts the gateway container runs confined in the
`container_t` domain: it never needs `--security-opt label=disable`. Because
`container_t` cannot read the host keytab or Kerberos configuration, the role
copies them into `ceph_nfs_selinux_krb5_dir` (relabelled `container_file_t`)
and mounts the copies; keytab rotations retrigger the staged copy and restart
the gateway. The `ceph_nfs_gateway` SELinux policy module (built from
`files/selinux/ceph_nfs_gateway.te` with `selinux-policy-devel`) allows the
daemon to reach the host D-Bus and rpcbind UNIX sockets.

For `tcharl.nfs_client`, use the gateway FQDN as `nfs_mountpoints[].host`
and the export's pseudo-path as `mountpoints[].remote`; choose a local
automount directory in `mountpoints[].local`. The client role defaults to
`sec=krb5p` and manages FreeIPA automount maps. Its insecure mode additionally
requires the IP-derived key settings documented by that role.

## Testing

Tests run through molecule + tox. Pick the scenario matching the host OS:

| Host OS | Scenario (`--scenario-name`) | Provider |
|---------|------------------------------|----------|
| macOS | `parallels` | parallels |
| Linux | `kvm` | libvirt |
| Windows / portable | `default` | virtualbox |

Umbrella Molecule preflight uses the verified multi-architecture
`quay.io/ceph/ceph:v21.2.2` image. ARM/aarch64 guests require its `arm64`
manifest; x86-64 guests require its `amd64` manifest and x86-64-v3 CPU
features. A missing image, an unsupported guest, or a reference/platform
mismatch fails before any Ceph daemon or storage task; there is no
cross-architecture fallback. Run the full lifecycle only on a compatible
target/image combination. The existing three-VM topology (`idm`,
`ceph-node-1`, and `ceph-node-2`) is unchanged, and these checks do not
authorize live-cluster changes.

```bash
# Full cycle (monorepo)
uv tool run --python 3.13 --with tox tox -e destroy -- --scenario-name=parallels
uv tool run --python 3.13 --with tox tox -e converge-monorepo -- --scenario-name=parallels
uv tool run --python 3.13 --with tox tox -e verify-monorepo -- --scenario-name=parallels
```

## Lint

```bash
uv tool run --python 3.13 --with tox tox -e lint
```
