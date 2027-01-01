"""Remote verifier for Kerberos NFSv4 round-trip I/O on CephFS and RGW."""

import json
import os
import shutil
import subprocess
import sys
import uuid

import boto3
from botocore.config import Config


def main():
    domain = sys.argv[1]
    with open(
        "/etc/ceph-s3-test-credentials.json", encoding="utf-8"
    ) as stream:
        credentials = json.load(stream)["ceph-test"]
    s3 = boto3.client(
        "s3",
        endpoint_url=f"https://ceph-node-1.{domain}:8443",
        aws_access_key_id=credentials["access_key"],
        aws_secret_access_key=credentials["secret_key"],
        verify="/etc/ipa/ca.crt",
        region_name="us-east-1",
        config=Config(
            signature_version="s3v4", s3={"addressing_style": "path"}
        ),
    )
    payload_prefix = b"ceph molecule NFS round trip" + bytes([0, 255])
    for directory, pseudo, check_s3 in (
        ("/mnt/cephfs-test", "/cephfs-test", False),
        ("/mnt/rgw-test", "/rgw-test", True),
    ):
        os.stat(directory)
        mount = subprocess.check_output(
            ["findmnt", "-n", "-o", "SOURCE,OPTIONS", "--target", directory],
            text=True,
        )
        assert f"ceph-node-1.{domain}:{pseudo}" in mount, mount
        assert "sec=krb5p" in mount, mount
        relative_root = f"nfs-test-{uuid.uuid4().hex}"
        directory_path = os.path.join(directory, relative_root)
        os.mkdir(directory_path)
        try:
            for iteration in range(3):
                assert relative_root in os.listdir(directory)
                path = os.path.join(directory_path, f"file-{iteration}")
                payload = payload_prefix + bytes([iteration])
                with open(path, "wb") as stream:
                    stream.write(payload)
                    stream.flush()
                    os.fsync(stream.fileno())
                with open(path, "rb") as stream:
                    assert stream.read() == payload
                assert os.path.basename(path) in os.listdir(directory_path)
                if check_s3:
                    key = f"{relative_root}/file-{iteration}"
                    data = s3.get_object(Bucket="ceph-test", Key=key)[
                        "Body"
                    ].read()
                    assert data == payload
        finally:
            shutil.rmtree(directory_path, ignore_errors=True)


if __name__ == "__main__":
    main()
