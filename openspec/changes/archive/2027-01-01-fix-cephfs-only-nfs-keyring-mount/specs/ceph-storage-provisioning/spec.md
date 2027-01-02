# Spec Delta

## ADDED Requirements

### Requirement: CephFS-only NFS gateways start without RGW keyrings
The NFS gateway SHALL start and remain running when `ceph_exports` declares only CephFS NFS exports, without requiring an RGW export or an RGW CephX keyring.

#### Scenario: CephFS-only gateway converges
- **WHEN** a containerized NFS gateway declares a CephFS export and no RGW export
- **THEN** Ganesha starts, listens on port 2049, and reconvergence preserves the export and Kerberos policy without creating an RGW CephX principal
