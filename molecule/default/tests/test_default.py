"""Shared Ceph cluster checks for this Molecule scenario."""

from pathlib import Path
import runpy


checks = runpy.run_path(
    str(Path(__file__).resolve().parents[2] / "common" / "cluster_checks.py")
)
test_cluster_health = checks["test_cluster_health"]
test_ceph_daemon_images = checks["test_ceph_daemon_images"]
test_monitor_configuration_directory = checks[
    "test_monitor_configuration_directory"
]
test_rgw_https = checks["test_rgw_https"]
test_s3_bucket_placement = checks["test_s3_bucket_placement"]
test_rgw_ldap_configuration = checks["test_rgw_ldap_configuration"]
test_s3_round_trip = checks["test_s3_round_trip"]
test_s3_ldap_authentication = checks["test_s3_ldap_authentication"]
test_nfs_gateway_identity = checks["test_nfs_gateway_identity"]
test_ganesha_version = checks["test_ganesha_version"]
test_ganesha_io_flusher_compatibility = checks[
    "test_ganesha_io_flusher_compatibility"
]
test_nfs_export_policy = checks["test_nfs_export_policy"]
test_nfs_cidr_denies_unlisted_client = checks[
    "test_nfs_cidr_denies_unlisted_client"
]
test_nfs_gateway_confined = checks["test_nfs_gateway_confined"]
test_nfs_round_trip = checks["test_nfs_round_trip"]
