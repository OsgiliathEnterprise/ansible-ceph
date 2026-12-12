# tcharl.ceph - Agent Instructions

## Inheritance

See [`../AGENTS.md`](../AGENTS.md) for shared monorepo rules and conventions.

## Role Purpose

Prepares and deploys an IdM-governed Ceph cluster with experimental S3 and
NFS gateways. The default role entry point only prepares dependencies and OSD
declarations; the group-scoped daemon phases are in `tasks/`.

## Dependencies

- **requirements-standalone.yml** - Full dependency list including local roles (used by default).
- **requirements-monorepo.yml** - External roles only; local roles are resolved from the monorepo (`REQUIREMENTS_PATH=requirements-monorepo.yml`).

## VM Topology

Look at the content of molecule.yml, depending on your os (default is windows or portable if this is the only role, parallels macos, kvm linux).

## Execution

```bash
# Full cycle (pick the scenario matching the host OS: macOS=parallels, Linux=kvm, Windows/portable=default)
uv tool run --python 3.13 --with tox tox -e destroy -- --scenario-name=parallels
uv tool run --python 3.13 --with tox tox -e converge-monorepo -- --scenario-name=parallels
# Can login to machines and inspect state here
uv tool run --python 3.13 --with tox tox -e verify-monorepo -- --scenario-name=parallels
```

## Key Files

- `molecule/<scenario>/prepare.yml` - Pre-converge host preparation
- `molecule/<scenario>/converge.yml` - Main convergence playbook
- `molecule/<scenario>/tests/` - Testinfra verification tests
- `tasks/nfss.yml` - Experimental NFS gateway phase; run serially after RGW
  provisioning in the same playbook so bucket-owner credentials are available.
