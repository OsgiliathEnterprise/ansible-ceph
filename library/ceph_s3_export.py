#!/usr/bin/python
"""Reconcile a Ceph RGW bucket and prefix markers."""

import hashlib
import json
import re

from ansible.module_utils.basic import AnsibleModule

try:
    import boto3
    from botocore.config import Config
    from botocore.exceptions import BotoCoreError, ClientError
    HAS_BOTO3 = True
except ImportError:
    HAS_BOTO3 = False


DOCUMENTATION = r"""
module: ceph_s3_export
short_description: Reconcile an RGW bucket and prefix markers
description:
  - Uses a CA-verified SigV4 connection to create buckets and prefix markers.
  - Preserves unmanaged bucket policy statements when managing prefix grants.
options:
  endpoint: {type: str, required: true}
  ca_bundle: {type: path, required: true}
  access_key: {type: str, required: true}
  secret_key: {type: str, required: true}
  bucket: {type: str, required: true}
  placement_target: {type: str}
  prefixes:
    type: list
    elements: dict
    default: []
    suboptions:
      prefix: {type: str, required: true}
      user: {type: str, required: true}
      scoped_policy: {type: bool, default: false}
author:
  - Ceph role contributors
"""

MANAGED_SID_PREFIX = "CephRolePrefix"


def _missing(error, codes):
    return error.response.get("Error", {}).get("Code") in codes


def _grant_statements(bucket, prefix, user):
    token = hashlib.sha256(
        (bucket + "\0" + prefix + "\0" + user).encode("utf-8")
    ).hexdigest()[:24]
    principal = {"AWS": ["arn:aws:iam:::user/" + user]}
    return [
        {
            "Sid": MANAGED_SID_PREFIX + token + "Objects",
            "Effect": "Allow",
            "Principal": principal,
            "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
            "Resource": ["arn:aws:s3:::" + bucket + "/" + prefix + "*"],
        },
        {
            "Sid": MANAGED_SID_PREFIX + token + "List",
            "Effect": "Allow",
            "Principal": principal,
            "Action": ["s3:ListBucket"],
            "Resource": ["arn:aws:s3:::" + bucket],
            "Condition": {"StringLike": {"s3:prefix": [prefix, prefix + "*"]}},
        },
    ]


def reconcile(client, bucket, placement_target, prefixes, check_mode):
    """Return whether the requested state needs or received changes."""
    for item in prefixes:
        prefix = item["prefix"]
        if (
            not prefix or prefix == "/" or not prefix.endswith("/")
            or prefix.startswith("/")
        ):
            raise ValueError(
                "S3 prefixes must be nonempty relative paths ending in /"
            )
        if item["scoped_policy"] and (
            "*" in prefix or "?" in prefix
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", item["user"])
        ):
            raise ValueError(
                "Scoped grants require a literal prefix and simple user ID"
            )
    changed = False
    try:
        client.head_bucket(Bucket=bucket)
        exists = True
    except ClientError as error:
        if not _missing(error, {"404", "NoSuchBucket", "NotFound"}):
            raise
        exists = False
        changed = True
        if not check_mode:
            request = {"Bucket": bucket}
            if placement_target:
                request["CreateBucketConfiguration"] = {
                    "LocationConstraint": "default:" + placement_target,
                }
            client.create_bucket(**request)
            exists = True

    for item in prefixes:
        if exists:
            try:
                client.head_object(Bucket=bucket, Key=item["prefix"])
                continue
            except ClientError as error:
                if not _missing(error, {"404", "NoSuchKey", "NotFound"}):
                    raise
        changed = True
        if not check_mode:
            client.put_object(Bucket=bucket, Key=item["prefix"], Body=b"")

    if not exists:
        return changed

    try:
        policy = json.loads(client.get_bucket_policy(Bucket=bucket)["Policy"])
        policy_exists = True
    except ClientError as error:
        if not _missing(error, {"NoSuchBucketPolicy", "404", "NotFound"}):
            raise
        policy = {"Version": "2012-10-17", "Statement": []}
        policy_exists = False

    statements = policy.get("Statement", [])
    if not isinstance(statements, list) or not all(
        isinstance(statement, dict)
        and isinstance(statement.get("Sid", ""), str)
        for statement in statements
    ):
        raise ValueError("Bucket policy Statement must be a list of objects")
    desired = [
        statement for statement in statements
        if not statement.get("Sid", "").startswith(MANAGED_SID_PREFIX)
    ]
    for item in prefixes:
        if item["scoped_policy"]:
            desired.extend(
                _grant_statements(bucket, item["prefix"], item["user"])
            )
    if desired != statements:
        changed = True
        if not check_mode:
            if desired:
                policy["Statement"] = desired
                client.put_bucket_policy(
                    Bucket=bucket, Policy=json.dumps(policy)
                )
            elif policy_exists:
                client.delete_bucket_policy(Bucket=bucket)
    return changed


def main():
    module = AnsibleModule(
        argument_spec={
            "endpoint": {"type": "str", "required": True},
            "ca_bundle": {"type": "path", "required": True},
            "access_key": {"type": "str", "required": True, "no_log": True},
            "secret_key": {"type": "str", "required": True, "no_log": True},
            "bucket": {"type": "str", "required": True},
            "placement_target": {"type": "str"},
            "prefixes": {
                "type": "list",
                "elements": "dict",
                "default": [],
                "options": {
                    "prefix": {"type": "str", "required": True},
                    "user": {"type": "str", "required": True},
                    "scoped_policy": {"type": "bool", "default": False},
                },
            },
        },
        supports_check_mode=True,
    )
    if not HAS_BOTO3:
        module.fail_json(msg="boto3 and botocore are required on the gateway")
    params = module.params
    if not params["endpoint"].startswith("https://"):
        module.fail_json(msg="The RGW endpoint must use HTTPS")
    try:
        client = boto3.client(
            "s3",
            endpoint_url=params["endpoint"],
            aws_access_key_id=params["access_key"],
            aws_secret_access_key=params["secret_key"],
            region_name="us-east-1",
            verify=params["ca_bundle"],
            config=Config(
                signature_version="s3v4", s3={"addressing_style": "path"}
            ),
        )
        changed = reconcile(
            client, params["bucket"], params["placement_target"],
            params["prefixes"], module.check_mode,
        )
    except (BotoCoreError, ClientError, ValueError) as error:
        module.fail_json(msg="RGW S3 reconciliation failed: " + str(error))
    module.exit_json(changed=changed)


if __name__ == "__main__":
    main()
