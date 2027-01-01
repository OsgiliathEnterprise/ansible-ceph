"""Synthetic checks for Ganesha core-parameter rendering."""

from pathlib import Path

import pytest
import yaml
from jinja2 import Environment


ROLE_ROOT = Path(__file__).resolve().parents[1]
CORE_OPTION = "Allow_Set_Io_Flusher_Fail = true;"
TASKS = yaml.safe_load((ROLE_ROOT / "tasks/nfss.yml").read_text())
CORE_TASK_NAME = "NFS gateways | prepare upstream Ganesha configuration"
CORE_TASK = next(
    task for task in TASKS if task.get("name") == CORE_TASK_NAME
)
CORE_EXPRESSION = CORE_TASK["vars"]["ganesha_core_param_overrides"]
GANESHA_TEMPLATE = (
    ROLE_ROOT.parent
    / "community"
    / "ceph-ansible"
    / "ceph-ansible"
    / "roles"
    / "ceph-nfs"
    / "templates"
    / "ganesha.conf.j2"
).read_text()


def _render_core(allow, containerized):
    environment = Environment()
    environment.filters["bool"] = lambda value: bool(value)
    context = {
        "containerized_deployment": containerized,
        "false": False,
        "true": True,
        "None": None,
    }
    if allow is not None:
        context["ceph_nfs_allow_set_io_flusher_fail"] = allow
    overrides = (
        environment.from_string(CORE_EXPRESSION).render(**context).strip()
    )
    rendered = environment.from_string(GANESHA_TEMPLATE).render(
        ganesha_core_param_overrides=overrides,
        ceph_nfs_dynamic_exports=False,
        ceph_nfs_rados_backend=False,
        ceph_nfs_disable_caching=False,
        nfs_file_gw=False,
        nfs_obj_gw=False,
        ganesha_conf_overrides="",
        ganesha_log_overrides="",
        ceph_nfs_log_file="/var/log/ganesha/ganesha.log",
    )
    return overrides, rendered


@pytest.mark.parametrize(
    ("allow", "containerized", "expected"),
    [
        (True, True, True),
        (None, True, False),
        (True, False, False),
    ],
)
def test_core_option_rendering(allow, containerized, expected):
    overrides, rendered = _render_core(allow, containerized)

    assert "Protocols = 4;" in overrides
    assert (CORE_OPTION in rendered) is expected
    assert "NFS_Core_Param" in rendered


def test_molecule_opt_in_preserves_role_default():
    molecule = yaml.safe_load(
        (ROLE_ROOT / "molecule/common/group_vars/all.yml").read_text()
    )
    defaults = yaml.safe_load((ROLE_ROOT / "defaults/main.yml").read_text())

    assert molecule["ceph_nfs_allow_set_io_flusher_fail"] is True
    assert defaults["ceph_nfs_allow_set_io_flusher_fail"] is False
