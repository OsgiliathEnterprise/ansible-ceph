# tcharl.ceph - Agent Instructions

## Inheritance

See [`../AGENTS.md`](../AGENTS.md) for shared monorepo rules and conventions.

## Role Purpose

Prepares and deploys an IdM-governed Ceph cluster with S3 and NFS gateways via
`playbooks/deploy.yml`. The default role entry point prepares dependencies and
OSD declarations; `playbooks/deploy.yml` orchestrates the group-scoped daemon
phases in `tasks/`.

## Dependencies

- **requirements-standalone.yml** - Full dependency list including local roles (used by default).
- **requirements-monorepo.yml** - External roles only; local roles are resolved from the monorepo (`REQUIREMENTS_PATH=requirements-monorepo.yml`).

## VM Topology

Look at the content of molecule.yml, depending on your os (default is windows or portable if this is the only role, parallels macos, kvm linux).
The topology remains three VMs: `idm`, `ceph-node-1`, and `ceph-node-2`.
Umbrella Molecule preflight selects a verified image matching the guest
architecture: ARM/aarch64 guests use the verified arm64 manifest, while x86-64
guests use the verified amd64 manifest and require x86-64-v3 CPU features. Full
verification runs only on a compatible target/image combination; if no compatible
Parallels guest is available, leave verification blocked rather than substituting
another hypervisor.

## Execution

```bash
# Full cycle (pick the scenario matching the host OS: macOS=parallels, Linux=kvm, Windows/portable=default)
uv tool run --python 3.13 --with tox tox -e destroy -- --scenario-name=parallels
uv tool run --python 3.13 --with tox tox -e converge-monorepo -- --scenario-name=parallels
# Can login to machines and inspect state here
uv tool run --python 3.13 --with tox tox -e verify-monorepo -- --scenario-name=parallels
```

## Key Files

- `playbooks/deploy.yml` - Reusable full-cluster group-scoped deployment playbook
- `molecule/<scenario>/prepare.yml` - Pre-converge host preparation
- `molecule/<scenario>/converge.yml` - Main convergence playbook
- `molecule/<scenario>/tests/` - Testinfra verification tests
- `tasks/nfss.yml` - Experimental NFS gateway phase; run serially after RGW
  provisioning in the same playbook so bucket-owner credentials are available.
