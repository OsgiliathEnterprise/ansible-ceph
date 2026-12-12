"""Unit checks for S3 export reconciliation."""

import importlib.util
import json
from pathlib import Path

import pytest
from botocore.exceptions import ClientError


spec = importlib.util.spec_from_file_location(
    "ceph_s3_export",
    Path(__file__).resolve().parents[1] / "library" / "ceph_s3_export.py",
)
s3_export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s3_export)


def _error(code):
    return ClientError({"Error": {"Code": code}}, "S3")


class FakeS3:
    def __init__(self):
        self.exists = False
        self.objects = set()
        self.policy = None
        self.requests = []

    def head_bucket(self, **kwargs):
        if not self.exists:
            raise _error("404")

    def create_bucket(self, **kwargs):
        self.requests.append(("create", kwargs))
        self.exists = True

    def head_object(self, **kwargs):
        if kwargs["Key"] not in self.objects:
            raise _error("404")

    def put_object(self, **kwargs):
        self.requests.append(("put", kwargs))
        self.objects.add(kwargs["Key"])

    def get_bucket_policy(self, **kwargs):
        if self.policy is None:
            raise _error("NoSuchBucketPolicy")
        return {"Policy": json.dumps(self.policy)}

    def put_bucket_policy(self, **kwargs):
        self.requests.append(("policy", kwargs))
        self.policy = json.loads(kwargs["Policy"])

    def delete_bucket_policy(self, **kwargs):
        self.requests.append(("delete_policy", kwargs))
        self.policy = None


def test_create_and_reconcile_bucket_and_prefix():
    client = FakeS3()
    prefixes = [
        {"prefix": "example/", "user": "reader", "scoped_policy": True}
    ]
    assert s3_export.reconcile(client, "data", "fast", prefixes, False)
    assert client.requests[0][1]["CreateBucketConfiguration"] == {
        "LocationConstraint": "default:fast",
    }
    assert client.objects == {"example/"}
    assert len(client.policy["Statement"]) == 2
    assert not s3_export.reconcile(client, "data", "fast", prefixes, False)


def test_preserves_unmanaged_policy_and_removes_stale_grants():
    client = FakeS3()
    client.exists = True
    unmanaged = {"Sid": "OperatorPolicy", "Effect": "Deny"}
    client.policy = {
        "Version": "2012-10-17",
        "Statement": [unmanaged]
        + s3_export._grant_statements("data", "old/", "reader"),
    }
    assert s3_export.reconcile(client, "data", None, [], False)
    assert client.policy["Statement"] == [unmanaged]
    assert not s3_export.reconcile(client, "data", None, [], False)


def test_check_mode_does_not_write():
    client = FakeS3()
    prefixes = [{"prefix": "one/", "user": "reader", "scoped_policy": False}]
    assert s3_export.reconcile(client, "data", None, prefixes, True)
    assert client.requests == []


def test_does_not_treat_access_denied_as_absence():
    client = FakeS3()
    client.head_bucket = lambda **kwargs: (_ for _ in ()).throw(_error("403"))
    with pytest.raises(ClientError):
        s3_export.reconcile(client, "data", None, [], False)
    assert client.requests == []


@pytest.mark.parametrize("prefix", ["", "/", "/nested/", "data*/"])
def test_rejects_unsafe_scoped_prefix(prefix):
    client = FakeS3()
    with pytest.raises(ValueError):
        s3_export.reconcile(
            client, "data", None,
            [{"prefix": prefix, "user": "reader", "scoped_policy": True}],
            False,
        )
    assert client.requests == []
