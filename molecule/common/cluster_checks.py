"""Molecule assertions for the containerized Ceph cluster."""

import ipaddress
import json
import os
from pathlib import Path
import re

import pytest
import yaml

COMMON_DIR = Path(__file__).resolve().parent
ROLE_ROOT = COMMON_DIR.parents[1]
DEFAULTS = yaml.safe_load((ROLE_ROOT / "defaults/main.yml").read_text())
EXPECTED_IMAGE = (
    f"{DEFAULTS['ceph_image_registry']}/"
    f"{DEFAULTS['ceph_image_name']}:"
    f"{DEFAULTS['ceph_image_tag']}"
)
DOMAIN = os.environ.get("MOLECULE_DOMAIN", "ceph.test")
REALM = DOMAIN.upper()


def _node_name(host):
    return host.backend.get_hostname().split(".", 1)[0]


def _run_remote_script(host, script_name, *args):
    script = (COMMON_DIR / "remote_checks" / script_name).read_text(
        encoding="utf-8"
    )
    placeholders = " ".join(["%s"] * len(args))
    command = "/usr/bin/python3 -c %s" + (
        f" {placeholders}" if placeholders else ""
    )
    with host.sudo():
        return host.check_output(command, script, *args)


def _ceph_json(host, *command):
    with host.sudo():
        return json.loads(
            host.check_output(
                "podman exec ceph-mon-ceph-node-1 ceph "
                + " ".join(["%s"] * len(command))
                + " -f json",
                *command,
            )
        )


def test_cluster_health(host):
    if _node_name(host) != "ceph-node-1":
        pytest.skip("Cluster status is checked on the first monitor")

    status = _ceph_json(host, "status")
    assert len(status["quorum"]) == 2
    assert status["mgrmap"]["available"]

    osdmap = status["osdmap"].get("osdmap", status["osdmap"])
    assert osdmap["num_osds"] == 2
    assert osdmap["num_up_osds"] == 2
    assert osdmap["num_in_osds"] == 2

    pgmap = status["pgmap"]
    pg_states = {
        state["state_name"]: state["count"]
        for state in pgmap.get("pgs_by_state", [])
    }
    assert pgmap["num_pgs"] > 0
    assert pgmap["num_pgs"] == pg_states.get("active+clean", 0)

    fsmap = status["fsmap"]
    assert fsmap.get("up", 0) >= 1 or any(
        daemon.get("status") == "up:active"
        for daemon in fsmap.get("by_rank", [])
    )


def test_ceph_daemon_images(host):
    node = _node_name(host)
    if node not in ("ceph-node-1", "ceph-node-2"):
        pytest.skip("Ceph daemons run on the storage nodes")
    with host.sudo():
        containers = host.check_output(
            "podman ps --format '{{.Names}} {{.Image}}'"
        ).splitlines()
    images = dict(line.split(maxsplit=1) for line in containers)
    expected_names = {f"ceph-mon-{node}"}
    if node == "ceph-node-1":
        expected_names.update(
            {
                f"ceph-mds-{node}",
                f"ceph-rgw-default-{node}-rgw0",
                f"ceph-nfs-{node}",
            }
        )
    else:
        expected_names.add(f"ceph-mgr-{node}")
    assert expected_names <= images.keys()
    assert any(name.startswith("ceph-osd-") for name in images)
    assert all(
        image == EXPECTED_IMAGE
        for name, image in images.items()
        if name.startswith("ceph-")
    )


def test_monitor_configuration_directory(host):
    node = _node_name(host)
    if node not in ("ceph-node-1", "ceph-node-2"):
        pytest.skip("Monitor files are checked on both monitors")

    with host.sudo():
        directory = host.file("/etc/ceph")
        config = host.file("/etc/ceph/ceph.conf")
        admin_keyring = host.file("/etc/ceph/ceph.client.admin.keyring")
        unit = host.file(
            "/etc/systemd/system/ceph-mon@.service"
        ).content_string
    assert directory.exists
    assert directory.is_directory
    assert directory.mode == 0o755
    assert config.is_file
    assert admin_keyring.is_file
    for mount in (
        "/etc/ceph:/etc/ceph:z",
        "/var/lib/ceph/mon:/var/lib/ceph/mon:z,rshared",
    ):
        assert mount in unit


def test_rgw_https(host):
    if _node_name(host) != "ceph-node-2":
        pytest.skip("HTTPS is checked from the remote storage node")
    response = host.check_output(
        "curl --silent --show-error --max-time 30 --cacert /etc/ipa/ca.crt "
        "--output /dev/null --write-out '%{http_code}' "
        f"https://ceph-node-1.{DOMAIN}:8443/"
    )
    assert response in ("200", "403")


def test_s3_bucket_placement(host):
    if _node_name(host) != "ceph-node-1":
        pytest.skip("Bucket placement is checked on the gateway")
    with host.sudo():
        bucket = json.loads(
            host.check_output(
                "podman exec ceph-rgw-default-ceph-node-1-rgw0 "
                "radosgw-admin bucket stats --bucket ceph-placement-test"
            )
        )
    assert bucket["placement_rule"] == "default-placement"


def test_rgw_ldap_configuration(host):
    if _node_name(host) != "ceph-node-1":
        pytest.skip("LDAP configuration is checked on the gateway")
    with host.sudo():
        config = host.file("/etc/ceph/ceph.conf").content_string
    assert "rgw_s3_auth_use_ldap = True" in config
    assert f"rgw_ldap_uri = ldaps://idm.{DOMAIN}" in config
    assert "rgw_ldap_secret = /etc/ceph/rgw-ldap-secret" in config


def test_s3_round_trip(host):
    if _node_name(host) != "ceph-node-2":
        pytest.skip("S3 is checked from the remote storage node")
    _run_remote_script(host, "s3_round_trip.py", DOMAIN)


def test_s3_ldap_authentication(host):
    if _node_name(host) != "ceph-node-2":
        pytest.skip("LDAP authentication is checked from the remote node")
    _run_remote_script(host, "s3_ldap_auth.py", DOMAIN)


def test_nfs_gateway_identity(host):
    if _node_name(host) != "ceph-node-1":
        pytest.skip("NFS gateway identity is checked on the gateway")

    with host.sudo():
        assert host.service("ceph-nfs@ceph-node-1").is_running
        keytab = host.check_output("klist -k /etc/krb5.keytab")
        idmap = host.file("/etc/ganesha/idmap.conf").content_string
    assert f"nfs/ceph-node-1.{DOMAIN}@{REALM}" in keytab
    assert f"Domain = {DOMAIN}" in idmap


def test_ganesha_io_flusher_compatibility(host):
    if _node_name(host) != "ceph-node-1":
        pytest.skip("Ganesha compatibility is checked on the gateway")

    with host.sudo():
        config = host.file("/etc/ganesha/ganesha.conf").content_string
        service = host.service("ceph-nfs@ceph-node-1")
        listeners = host.check_output("ss -ltn")
    assert "Protocols = 4;" in config
    assert "Allow_Set_Io_Flusher_Fail = true;" in config
    assert service.is_running
    assert re.search(r":2049\s", listeners), listeners


def test_ganesha_version(host):
    if _node_name(host) != "ceph-node-1":
        pytest.skip("Ganesha version is checked on the gateway")

    with host.sudo():
        result = host.run(
            "podman exec ceph-nfs-ceph-node-1 /usr/bin/ganesha.nfsd -v"
        )
    assert result.exit_status == 0, result.stderr
    match = re.search(
        r"NFS-Ganesha Release\s*=\s*V([0-9]+(?:\.[0-9]+){1,2})",
        result.stdout + result.stderr,
    )
    assert match, result.stdout + result.stderr
    version = tuple(int(part) for part in match.group(1).split("."))
    assert version >= (9, 16), version


def test_nfs_export_policy(host):
    if _node_name(host) != "ceph-node-1":
        pytest.skip("NFS export policy is checked on the gateway")

    with host.sudo():
        export = host.file(
            "/etc/ganesha/export.d/cephfs-test.conf"
        ).content_string
        gateway_addresses = host.check_output("hostname -I").split()
        client_output = host.check_output(
            f"getent ahostsv4 ceph-node-2.{DOMAIN}"
        )
    client_addresses = {
        line.split()[0] for line in client_output.splitlines() if line.strip()
    }
    assert client_addresses
    assert "SecType = krb5p;" in export
    assert "Squash = Root_Squash;" in export
    assert "Access_Type = None;" in export
    clients = re.search(r"(?m)^\s*Clients = ([^;]+);", export)
    assert clients, export
    networks = [
        ipaddress.ip_network(value.strip(), strict=False)
        for value in clients.group(1).split(",")
    ]

    def in_allowed_network(address):
        try:
            parsed = ipaddress.ip_address(address)
        except ValueError:
            return False
        return parsed.version == 4 and any(
            parsed in network for network in networks
        )

    assert any(in_allowed_network(address) for address in client_addresses)
    assert gateway_addresses
    assert not any(
        in_allowed_network(address) for address in gateway_addresses
    )


def test_nfs_gateway_confined(host):
    if _node_name(host) != "ceph-node-1":
        pytest.skip("NFS gateway confinement is checked on the gateway")

    with host.sudo():
        unit = host.file(
            "/etc/systemd/system/ceph-nfs@.service"
        ).content_string
        modules = host.check_output("semodule -l")
        staged_keytab = host.file("/var/lib/ceph/nfs-container/krb5.keytab")
        staged_exists = staged_keytab.exists
        staged_mode = staged_keytab.mode
        staged_label = host.check_output(
            "ls -Zd /var/lib/ceph/nfs-container/krb5.keytab"
        )
    assert "label=disable" not in unit
    assert "ceph_nfs_gateway" in modules
    assert staged_exists
    assert staged_mode == 0o600
    assert "container_file_t" in staged_label


def test_nfs_cidr_denies_unlisted_client(host):
    if _node_name(host) != "ceph-node-1":
        pytest.skip("CIDR denial is checked from the gateway")

    gateway_addresses = [
        address
        for address in host.check_output("hostname -I").split()
        if ipaddress.ip_address(address).version == 4
        and not ipaddress.ip_address(address).is_loopback
    ]
    assert gateway_addresses
    _run_remote_script(
        host, "nfs_cidr_denial.py", DOMAIN, gateway_addresses[0]
    )


def test_nfs_round_trip(host):
    if _node_name(host) != "ceph-node-2":
        pytest.skip("NFS is checked from the remote storage node")
    _run_remote_script(host, "nfs_round_trip.py", DOMAIN)
