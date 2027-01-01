"""Remote verifier for S3 round-trip and prefix-scoped policy checks."""

import json
import sys
import uuid

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError


def main():
    domain = sys.argv[1]
    with open(
        "/etc/ceph-s3-test-credentials.json", encoding="utf-8"
    ) as stream:
        credentials = json.load(stream)

    def s3(uid):
        return boto3.client(
            "s3",
            endpoint_url=f"https://ceph-node-1.{domain}:8443",
            aws_access_key_id=credentials[uid]["access_key"],
            aws_secret_access_key=credentials[uid]["secret_key"],
            verify="/etc/ipa/ca.crt",
            region_name="us-east-1",
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
            ),
        )

    client = s3("ceph-test")
    reader = s3("ceph-reader")
    bucket = "ceph-test"
    client.head_object(Bucket=bucket, Key="example/")
    suffix = uuid.uuid4().hex
    keys = [
        f"test-{suffix}",
        f"example/test-{suffix}",
        f"scoped/test-{suffix}",
    ]
    payload = b"ceph molecule S3 round trip\x00\xff"
    try:
        for key in keys[:2]:
            client.put_object(Bucket=bucket, Key=key, Body=payload)
            data = client.get_object(Bucket=bucket, Key=key)["Body"].read()
            assert data == payload
        reader.put_object(Bucket=bucket, Key=keys[2], Body=payload)
        data = reader.get_object(Bucket=bucket, Key=keys[2])["Body"].read()
        assert data == payload
        try:
            reader.get_object(Bucket=bucket, Key=keys[0])
        except ClientError as error:
            assert error.response["ResponseMetadata"]["HTTPStatusCode"] == 403
        else:
            raise AssertionError("Scoped user could read outside its prefix")
    finally:
        for key in keys:
            client.delete_object(Bucket=bucket, Key=key)


if __name__ == "__main__":
    main()
