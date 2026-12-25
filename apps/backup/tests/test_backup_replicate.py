from pathlib import Path

import pytest
from botocore.exceptions import ClientError

from backup_replicate import object_key, sync_file


class FakeS3:
    def __init__(self):
        self.objects = {}
        self.uploads = []

    def head_object(self, Bucket, Key):
        item = self.objects.get((Bucket, Key))
        if item is None:
            raise ClientError(
                {"Error": {"Code": "404"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
                "HeadObject",
            )
        return {"Metadata": item["Metadata"]}

    def upload_file(self, filename, bucket, key, ExtraArgs):
        self.uploads.append((filename, bucket, key, ExtraArgs))
        self.objects[(bucket, key)] = {"Metadata": ExtraArgs["Metadata"]}


def test_object_key_rejects_unexpected_names():
    with pytest.raises(ValueError):
        object_key("../secrets.dump", "backups")
    with pytest.raises(ValueError):
        object_key("other.dump", "backups")
    with pytest.raises(ValueError):
        object_key("blacklist-valid.dump", "../escape")


def test_sync_uploads_with_server_side_encryption_and_skips_unchanged(tmp_path):
    path = Path(tmp_path) / "blacklist-20261225T000000Z.dump"
    path.write_bytes(b"postgres backup fixture")
    client = FakeS3()

    assert sync_file(client, path, "private-backups", "daily", "AES256") is True
    assert len(client.uploads) == 1
    _, bucket, key, args = client.uploads[0]
    assert bucket == "private-backups"
    assert key == "daily/blacklist-20261225T000000Z.dump"
    assert args["ServerSideEncryption"] == "AES256"
    assert sync_file(client, path, "private-backups", "daily", "AES256") is False
    assert len(client.uploads) == 1


def test_sync_reuploads_when_local_backup_changes(tmp_path):
    path = Path(tmp_path) / "blacklist-20261225T000000Z.dump"
    path.write_bytes(b"first")
    client = FakeS3()
    sync_file(client, path, "private-backups", "", "AES256")
    path.write_bytes(b"second")
    assert sync_file(client, path, "private-backups", "", "AES256") is True
    assert len(client.uploads) == 2

def test_sync_can_use_provider_managed_encryption(tmp_path):
    path = Path(tmp_path) / "blacklist-20261225T000000Z.dump"
    path.write_bytes(b"provider encrypted at rest")
    client = FakeS3()
    assert sync_file(client, path, "private-backups", "", "none") is True
    assert "ServerSideEncryption" not in client.uploads[0][3]
