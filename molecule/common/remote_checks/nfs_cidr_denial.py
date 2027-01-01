"""Remote verifier ensuring Ganesha CIDR restrictions deny unlisted clients."""

import os
import shutil
import subprocess
import sys
import tempfile
import uuid


def main():
    domain = sys.argv[1]
    gateway_address = sys.argv[2]
    realm = domain.upper()
    mountpoint = f"/mnt/cephfs-cidr-denied-{uuid.uuid4().hex}"
    cache_dir = tempfile.mkdtemp(prefix="ceph-cidr-", dir="/run")
    env = os.environ.copy()
    env["KRB5CCNAME"] = f"FILE:{cache_dir}/cache"
    mounted = False
    created_path = None
    try:
        os.mkdir(mountpoint)
        ticket = subprocess.run(
            [
                "kinit",
                "-k",
                "-t",
                "/etc/krb5.keytab",
                f"host/ceph-node-1.{domain}@{realm}",
            ],
            env=env,
            capture_output=True,
            text=True,
        )
        assert ticket.returncode == 0, ticket.stderr
        result = subprocess.run(
            [
                "mount",
                "-t",
                "nfs4",
                "-o",
                "vers=4.2,sec=krb5p",
                f"{gateway_address}:/cephfs-test",
                mountpoint,
            ],
            env=env,
            capture_output=True,
            text=True,
        )
        if result.returncode == 0:
            mounted = True
            created_path = os.path.join(
                mountpoint, f"denied-{uuid.uuid4().hex}"
            )
            try:
                os.listdir(mountpoint)
                with open(created_path, "w", encoding="utf-8") as stream:
                    stream.write("must be denied")
            except OSError:
                pass
            else:
                raise AssertionError(
                    "Unlisted client could write to the export"
                )
        else:
            error = result.stderr.lower()
            assert any(
                message in error
                for message in (
                    "permission denied",
                    "access denied",
                    "not permitted",
                    "reason given by server: no such file or directory",
                )
            ), result.stderr
    finally:
        if mounted:
            if created_path and os.path.exists(created_path):
                os.unlink(created_path)
            cleanup = subprocess.run(
                ["umount", mountpoint], capture_output=True, text=True
            )
            assert cleanup.returncode == 0, cleanup.stderr
        subprocess.run(["kdestroy"], env=env, capture_output=True)
        shutil.rmtree(cache_dir, ignore_errors=True)
        try:
            os.rmdir(mountpoint)
        except OSError:
            pass


if __name__ == "__main__":
    main()
