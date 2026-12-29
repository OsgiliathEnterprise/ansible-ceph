"""Molecule assertions for the containerized Ceph cluster."""

import json
import os

import pytest

DOMAIN = os.environ.get("MOLECULE_DOMAIN", "ceph.test")
REALM = DOMAIN.upper()


def _node_name(host):
    return host.check_output("hostname -s")


def _ceph_json(host, *command):
    with host.sudo():
        return json.loads(host.check_output(
            "podman exec ceph-mon-ceph-node-1 ceph "
            + " ".join(["%s"] * len(command))
            + " -f json",
            *command,
        ))


def test_cluster_health(host):
    if _node_name(host) != "ceph-node-1":
        pytest.skip("Cluster status is checked on the first monitor")

    status = _ceph_json(host, "status")
    assert len(status["quorum"]) == 2
    assert status["mgrmap"]["available"]
    osds = _ceph_json(host, "osd", "stat")
    assert osds["num_osds"] == 2
    assert osds["num_up_osds"] == 2
    assert osds["num_in_osds"] == 2
    filesystems = _ceph_json(host, "fs", "dump")["filesystems"]
    assert any(
        daemon["state"] == "up:active"
        for filesystem in filesystems
        for daemon in filesystem["mdsmap"]["info"].values()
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
        expected_names.update({
            f"ceph-mgr-{node}", f"ceph-mds-{node}",
            f"ceph-rgw-default-{node}-rgw0", f"ceph-nfs-{node}",
        })
    assert expected_names <= images.keys()
    assert any(name.startswith("ceph-osd-") for name in images)
    assert all(
        image == "quay.io/ceph/ceph:v19.2.0"
        for name, image in images.items() if name.startswith("ceph-")
    )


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
        bucket = json.loads(host.check_output(
            "podman exec ceph-rgw-default-ceph-node-1-rgw0 "
            "radosgw-admin bucket stats --bucket ceph-placement-test"
        ))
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

    script = """
import json
import uuid
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

with open('/etc/ceph-s3-test-credentials.json', encoding='utf-8') as stream:
    credentials = json.load(stream)


def s3(uid):
    return boto3.client(
        's3', endpoint_url='https://ceph-node-1.__DOMAIN__:8443',
        aws_access_key_id=credentials[uid]['access_key'],
        aws_secret_access_key=credentials[uid]['secret_key'],
        verify='/etc/ipa/ca.crt', region_name='us-east-1',
        config=Config(
            signature_version='s3v4', s3={'addressing_style': 'path'}
        ),
    )
client = s3('ceph-test')
reader = s3('ceph-reader')
bucket = 'ceph-test'
client.head_object(Bucket=bucket, Key='example/')
suffix = uuid.uuid4().hex
keys = ['test-' + suffix, 'example/test-' + suffix, 'scoped/test-' + suffix]
payload = b'ceph molecule S3 round trip\\x00\\xff'
try:
    for key in keys[:2]:
        client.put_object(Bucket=bucket, Key=key, Body=payload)
        data = client.get_object(Bucket=bucket, Key=key)['Body'].read()
        assert data == payload
    reader.put_object(Bucket=bucket, Key=keys[2], Body=payload)
    data = reader.get_object(Bucket=bucket, Key=keys[2])['Body'].read()
    assert data == payload
    try:
        reader.get_object(Bucket=bucket, Key=keys[0])
    except ClientError as error:
        assert error.response['ResponseMetadata']['HTTPStatusCode'] == 403
    else:
        raise AssertionError('Scoped user could read outside its prefix')
finally:
    for key in keys:
        client.delete_object(Bucket=bucket, Key=key)
""".replace("__DOMAIN__", DOMAIN)
    with host.sudo():
        host.check_output("/usr/bin/python3 -c %s", script)


def test_s3_ldap_authentication(host):
    if _node_name(host) != "ceph-node-2":
        pytest.skip("LDAP authentication is checked from the remote node")

    script = """
import base64
import json
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

with open('/etc/ceph-s3-ldap-test-credentials.json', encoding='utf-8') as f:
    credentials = json.load(f)


def s3(password):
    token = base64.b64encode(json.dumps({'RGW_TOKEN': {
        'version': 1, 'type': 'ldap',
        'id': credentials['username'], 'key': password,
    }}).encode()).decode()
    return boto3.client(
        's3', endpoint_url='https://ceph-node-1.__DOMAIN__:8443',
        aws_access_key_id=token, aws_secret_access_key='',
        verify='/etc/ipa/ca.crt', region_name='us-east-1',
        config=Config(
            signature_version='s3v4', s3={'addressing_style': 'path'}
        ),
    )
s3(credentials['password']).list_buckets()
try:
    s3('invalid-password').list_buckets()
except ClientError as error:
    assert error.response['ResponseMetadata']['HTTPStatusCode'] == 403
else:
    raise AssertionError('Invalid LDAP credentials were accepted')
""".replace("__DOMAIN__", DOMAIN)
    with host.sudo():
        host.check_output("/usr/bin/python3 -c %s", script)


def test_nfs_gateway_identity(host):
    if _node_name(host) != "ceph-node-1":
        pytest.skip("NFS gateway identity is checked on the gateway")

    with host.sudo():
        assert host.service("ceph-nfs@ceph-node-1").is_running
        keytab = host.check_output("klist -k /etc/krb5.keytab")
        idmap = host.file("/etc/ganesha/idmap.conf").content_string
    assert f"nfs/ceph-node-1.{DOMAIN}@{REALM}" in keytab
    assert f"Domain = {DOMAIN}" in idmap


def test_nfs_gateway_confined(host):
    if _node_name(host) != "ceph-node-1":
        pytest.skip("NFS gateway confinement is checked on the gateway")

    with host.sudo():
        unit = (host.file("/etc/systemd/system/ceph-nfs@.service")
                .content_string)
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


def test_nfs_round_trip(host):
    if _node_name(host) != "ceph-node-2":
        pytest.skip("NFS is checked from the remote storage node")

    script = """
import json
import os
import subprocess
import uuid

import boto3
from botocore.config import Config


with open('/etc/ceph-s3-test-credentials.json', encoding='utf-8') as stream:
    credentials = json.load(stream)['ceph-test']
s3 = boto3.client(
    's3', endpoint_url='https://ceph-node-1.__DOMAIN__:8443',
    aws_access_key_id=credentials['access_key'],
    aws_secret_access_key=credentials['secret_key'],
    verify='/etc/ipa/ca.crt', region_name='us-east-1',
    config=Config(signature_version='s3v4', s3={'addressing_style': 'path'}),
)
payload = b'ceph molecule NFS round trip\\x00\\xff'
name = 'nfs-test-' + uuid.uuid4().hex
for directory, pseudo, check_s3 in (
    ('/mnt/cephfs-test/check', '/cephfs-test', False),
    ('/mnt/rgw-test/check', '/rgw-test', True),
):
    os.stat(directory)
    mount = subprocess.check_output(
        ['findmnt', '-n', '-o', 'SOURCE,OPTIONS', '--target', directory],
        text=True,
    )
    assert 'ceph-node-1.__DOMAIN__:' + pseudo in mount, mount
    assert 'sec=krb5p' in mount, mount
    path = os.path.join(directory, name)
    try:
        with open(path, 'wb') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        with open(path, 'rb') as stream:
            assert stream.read() == payload
        if check_s3:
            data = s3.get_object(Bucket='ceph-test', Key=name)['Body'].read()
            assert data == payload
    finally:
        if os.path.exists(path):
            os.unlink(path)
""".replace("__DOMAIN__", DOMAIN)
    with host.sudo():
        host.check_output("/usr/bin/python3 -c %s", script)
