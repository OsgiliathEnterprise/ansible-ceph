"""Remote verifier for RGW LDAP token authentication."""

import base64
import json
import sys

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError


def main():
    domain = sys.argv[1]
    with open(
        "/etc/ceph-s3-ldap-test-credentials.json", encoding="utf-8"
    ) as stream:
        credentials = json.load(stream)

    def s3(password):
        token = base64.b64encode(
            json.dumps(
                {
                    "RGW_TOKEN": {
                        "version": 1,
                        "type": "ldap",
                        "id": credentials["username"],
                        "key": password,
                    }
                }
            ).encode("utf-8")
        ).decode("utf-8")
        return boto3.client(
            "s3",
            endpoint_url=f"https://ceph-node-1.{domain}:8443",
            aws_access_key_id=token,
            aws_secret_access_key="",
            verify="/etc/ipa/ca.crt",
            region_name="us-east-1",
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
            ),
        )

    s3(credentials["password"]).list_buckets()
    try:
        s3("invalid-password").list_buckets()
    except ClientError as error:
        assert error.response["ResponseMetadata"]["HTTPStatusCode"] == 403
    else:
        raise AssertionError("Invalid LDAP credentials were accepted")


if __name__ == "__main__":
    main()
