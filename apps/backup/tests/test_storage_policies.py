import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
OPS = ROOT / "ops"


def test_offsite_backup_iam_template_is_prefix_scoped_and_least_privilege():
    policy = json.loads((OPS / "offsite-backup-iam-policy.example.json").read_text())
    assert policy["Version"] == "2012-10-17"
    statements = policy["Statement"]
    assert len(statements) == 1
    object_statement = statements[0]
    assert object_statement["Effect"] == "Allow"
    assert object_statement["Resource"] == (
        "arn:aws:s3:::REPLACE_WITH_PRIVATE_BUCKET/blacklist-db/*"
    )
    assert set(object_statement["Action"]) == {
        "s3:GetObject",
        "s3:PutObject",
        "s3:AbortMultipartUpload",
    }
    assert all("ListBucket" not in action for action in object_statement["Action"])


def test_offsite_backup_lifecycle_template_expires_and_cleans_multipart_uploads():
    lifecycle = json.loads((OPS / "offsite-backup-lifecycle.example.json").read_text())
    rules = lifecycle["Rules"]
    retention = next(rule for rule in rules if rule["ID"] == "ExpireCurrentBlacklistBackupsAfter90Days")
    assert retention["Status"] == "Enabled"
    assert retention["Filter"]["Prefix"] == "blacklist-db/"
    assert retention["Expiration"]["Days"] == 90
    assert retention["NoncurrentVersionExpiration"]["NoncurrentDays"] == 30
    assert retention["AbortIncompleteMultipartUpload"]["DaysAfterInitiation"] == 7
    delete_markers = next(rule for rule in rules if rule["ID"] == "RemoveExpiredDeleteMarkers")
    assert delete_markers["Expiration"]["ExpiredObjectDeleteMarker"] is True
