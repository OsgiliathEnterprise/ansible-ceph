# ceph-role-orchestration Specification

## Purpose

Defines how the Ceph role dispatches core deployment phases across inventory groups through an explicit orchestration mode while preserving preparation-only default inclusion and playbook-level gateway ordering.

## Requirements

### Requirement: Opt-in group-scoped core dispatch
When core orchestration is explicitly enabled, the role SHALL schedule bootstrap and core daemon phases according to each host's inventory group membership. Hosts outside a daemon's group SHALL skip that daemon phase.

#### Scenario: Mixed-group core play
- **WHEN** core orchestration is enabled on a play containing monitor, manager, OSD, metadata-server, and non-daemon Ceph hosts
- **THEN** each host executes only the core phases applicable to its inventory groups and skips phases for groups it does not belong to

### Requirement: Preparation-only default inclusion
Direct inclusion of the role without explicit core orchestration SHALL retain the existing preparation and validation behavior and SHALL NOT deploy core Ceph daemons.

#### Scenario: Default role inclusion remains preparation-only
- **WHEN** a consumer includes `tcharl.ceph` without enabling core orchestration
- **THEN** common preparation and validation run without bootstrap, monitor, manager, OSD, or metadata-server deployment

### Requirement: Core phase ordering and handler boundaries
The role SHALL preserve the dependency order bootstrap, monitors, managers, OSDs, then metadata servers. Handler changes SHALL be flushed at the corresponding phase boundaries before dependent phases begin.

#### Scenario: Core dependencies remain ordered
- **WHEN** a fresh cluster converges with core orchestration enabled
- **THEN** bootstrap completes before monitor deployment, monitor deployment completes before manager deployment, manager deployment completes before OSD deployment, and OSD deployment completes before metadata-server deployment
- **THEN** pending handler changes are flushed at each phase boundary so dependent phases observe the required service state

### Requirement: Playbook-level gateway serialization and handoff
The full-cluster deployment SHALL run RGW and NFS in separate plays with `serial: 1`, with RGW before NFS. NFS RGW-backed exports SHALL use credentials produced by the completed RGW phase.

#### Scenario: Multiple gateways remain serialized
- **WHEN** the full-cluster deployment contains multiple RGW or NFS hosts
- **THEN** each gateway phase executes in serial batches of one and the NFS play starts only after the RGW play completes

#### Scenario: NFS consumes completed RGW credentials
- **WHEN** an NFS export uses an RGW-backed bucket
- **THEN** the export provisioning observes the bucket specifications and owner credentials produced by the preceding RGW phase

### Requirement: Group-scoped actions on mixed-host plays
When core orchestration runs on a play containing hosts outside a daemon group, cluster-wide checks and `run_once` actions SHALL be evaluated against the relevant daemon group rather than the union play's host list.

#### Scenario: Non-OSD host does not alter OSD finalization
- **WHEN** a core play includes both OSD and non-OSD Ceph hosts
- **THEN** OSD finalization and health checks are selected from the OSD group and are not dependent on the last host in the union play

#### Scenario: Group-scoped once actions use the intended host
- **WHEN** a core phase contains a `run_once` action belonging to one daemon group
- **THEN** the action executes on an appropriate host from that group rather than on an unrelated host from the union play
