"""Synthetic checks for CephFS-only NFS mount sources."""

import ast
from pathlib import Path

import yaml
from jinja2 import Environment


ROLE_ROOT = Path(__file__).resolve().parents[1]
TASKS = yaml.safe_load(
    (ROLE_ROOT / "tasks/nfs-container-prerequisites.yml").read_text()
)
FACTS = yaml.safe_load((ROLE_ROOT / "tasks/facts.yml").read_text())
DIRECTORY_TASK = (
    "NFS prerequisites | create RGW keyring mount directory "
    "for CephFS-only gateways"
)
COPY_TASK = (
    "NFS prerequisites | create empty RGW keyring mount source "
    "for CephFS-only gateways"
)
CONDITION = "not (ceph_nfs_has_rgw_exports | default(false) | bool)"
RGW_PATH = "/var/lib/ceph/radosgw/ceph-rgw.datastore/keyring"


def _task(name, tasks=TASKS):
    return next(task for task in tasks if task.get("name") == name)


def _render(expression, **context):
    environment = Environment()
    environment.filters["bool"] = lambda value: bool(value)
    return environment.from_string(expression).render(**context).strip()


def _keyrings(has_rgw_exports):
    task = _task("NFS prerequisites | define gateway keyrings")
    expression = task["ansible.builtin.set_fact"]["ceph_nfs_keyrings"]
    rendered = _render(
        expression,
        ansible_facts={"hostname": "datastore"},
        cluster="ceph",
        ceph_nfs_rgw_keyring_path=RGW_PATH,
        ceph_nfs_has_rgw_exports=has_rgw_exports,
        false=False,
        true=True,
    )
    return ast.literal_eval(rendered)


def _placeholder_enabled(has_rgw_exports):
    condition = _task(COPY_TASK)["when"]
    rendered = _render(
        "{{ " + condition + " }}",
        ceph_nfs_has_rgw_exports=has_rgw_exports,
        false=False,
        true=True,
    )
    return rendered == "True"


def test_rgw_keyring_path_fact_matches_the_upstream_mount():
    task = _task(
        "Facts | derive canonical host FQDN and gateway service principals",
        FACTS,
    )
    expression = task["ansible.builtin.set_fact"][
        "ceph_nfs_rgw_keyring_path"
    ]

    assert _render(
        expression,
        cluster="ceph",
        ansible_facts={"hostname": "datastore"},
    ) == RGW_PATH


def test_rgw_keyring_principal_is_only_declared_for_rgw_exports():
    cephfs_only = _keyrings(False)
    with_rgw = _keyrings(True)

    assert [item["name"] for item in cephfs_only] == [
        "client.nfs.datastore"
    ]
    assert [item["name"] for item in with_rgw] == [
        "client.rgw.datastore",
        "client.nfs.datastore",
    ]
    assert cephfs_only[0]["path"].endswith("-nfs.datastore/keyring")
    assert with_rgw[0]["path"] == RGW_PATH


def test_placeholder_is_conditional_and_does_not_overwrite_existing_files():
    directory = _task(DIRECTORY_TASK)
    copy = _task(COPY_TASK)

    for task in (directory, copy):
        assert task["when"] == CONDITION
        assert _placeholder_enabled(False)
        assert not _placeholder_enabled(True)

    assert directory["ansible.builtin.file"] == {
        "path": "{{ ceph_nfs_rgw_keyring_path | dirname }}",
        "state": "directory",
        "owner": "{{ ceph_uid }}",
        "group": "{{ ceph_uid }}",
        "mode": "0755",
    }
    assert copy["ansible.builtin.copy"] == {
        "content": "",
        "dest": "{{ ceph_nfs_rgw_keyring_path }}",
        "owner": "{{ ceph_uid }}",
        "group": "{{ ceph_uid }}",
        "mode": "0600",
        "force": False,
    }
