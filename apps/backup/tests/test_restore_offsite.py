from hashlib import sha256
from io import BytesIO

import pytest

from restore_offsite import download_backup


class FakeS3:
    def __init__(self, payload):
        self.payload = payload

    def get_object(self, Bucket, Key):
        return {
            "Body": BytesIO(self.payload),
            "Metadata": {"sha256": sha256(self.payload).hexdigest()},
        }


def test_offsite_restore_download_verifies_and_writes_file(tmp_path, monkeypatch):
    payload = b"verified PostgreSQL dump"
    monkeypatch.setenv("OFFSITE_S3_BUCKET", "private-backups")
    monkeypatch.setenv("OFFSITE_S3_PREFIX", "daily")
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path))
    monkeypatch.setattr("restore_offsite.build_client", lambda: FakeS3(payload))

    path = download_backup("blacklist-20261225T000000Z.dump")
    assert path.read_bytes() == payload
    assert path.stat().st_mode & 0o777 == 0o600


def test_offsite_restore_rejects_checksum_mismatch(tmp_path, monkeypatch):
    class CorruptS3(FakeS3):
        def get_object(self, Bucket, Key):
            result = super().get_object(Bucket, Key)
            result["Metadata"]["sha256"] = "0" * 64
            return result

    monkeypatch.setenv("OFFSITE_S3_BUCKET", "private-backups")
    monkeypatch.setenv("OFFSITE_S3_PREFIX", "daily")
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path))
    monkeypatch.setattr("restore_offsite.build_client", lambda: CorruptS3(b"corrupt"))
    with pytest.raises(RuntimeError, match="SHA-256 verification failed"):
        download_backup("blacklist-20261225T000000Z.dump")
    assert not list(tmp_path.glob("blacklist-*.dump"))


def test_offsite_restore_rejects_unexpected_object_key(tmp_path, monkeypatch):
    monkeypatch.setenv("OFFSITE_S3_BUCKET", "private-backups")
    monkeypatch.setenv("OFFSITE_S3_PREFIX", "daily")
    monkeypatch.setenv("BACKUP_DIR", str(tmp_path))
    with pytest.raises(ValueError, match="exact configured object key"):
        download_backup("../secrets.dump")
