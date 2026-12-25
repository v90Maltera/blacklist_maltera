from io import BytesIO

import pytest
from botocore.exceptions import ClientError

from scripts import migrate_s3_objects as migration


class FakeS3:
    def __init__(self, objects=None):
        self.objects = dict(objects or {})
        self.uploaded = []

    def get_paginator(self, _):
        return self

    def paginate(self, Bucket):
        yield {"Contents": [{"Key": key} for key in self.objects]}

    def get_object(self, Bucket, Key):
        item = self.objects.get(Key)
        if item is None:
            raise ClientError(
                {"Error": {"Code": "NoSuchKey"}, "ResponseMetadata": {"HTTPStatusCode": 404}},
                "GetObject",
            )
        return {
            "Body": BytesIO(item["Body"]),
            "ContentType": item.get("ContentType"),
            "Metadata": item.get("Metadata", {}),
        }

    def put_object(self, Bucket, Key, Body, ContentType, Metadata):
        self.objects[Key] = {
            "Body": Body if isinstance(Body, bytes) else Body.read(),
            "ContentType": ContentType,
            "Metadata": Metadata,
        }
        self.uploaded.append(Key)


def setup_clients(monkeypatch, source, target):
    monkeypatch.setenv("LEGACY_S3_ENDPOINT_URL", "http://legacy-storage:9000")
    monkeypatch.setenv("LEGACY_S3_ACCESS_KEY_ID", "legacy-reader")
    monkeypatch.setenv("LEGACY_S3_SECRET_ACCESS_KEY", "legacy-secret")
    monkeypatch.setenv("LEGACY_S3_BUCKET", "legacy-evidence")
    monkeypatch.setenv("S3_ENDPOINT_URL", "http://rustfs:9000")
    monkeypatch.setenv("S3_ACCESS_KEY_ID", "rustfs-app")
    monkeypatch.setenv("S3_SECRET_ACCESS_KEY", "rustfs-secret")
    monkeypatch.setenv("S3_BUCKET", "blacklist-evidence")
    monkeypatch.setattr(
        migration.boto3,
        "client",
        lambda _service, endpoint_url, **_kwargs:
            source if endpoint_url == "http://legacy-storage:9000" else target,
    )


def test_migration_copies_and_verifies_without_deleting_source(monkeypatch):
    source = FakeS3({"evidence-a.bin": {"Body": b"legacy evidence", "ContentType": "application/pdf"}})
    target = FakeS3()
    setup_clients(monkeypatch, source, target)

    assert migration.migrate() == (1, 0)
    assert target.objects["evidence-a.bin"]["Body"] == b"legacy evidence"
    assert target.objects["evidence-a.bin"]["ContentType"] == "application/pdf"
    assert source.objects["evidence-a.bin"]["Body"] == b"legacy evidence"
    assert migration.migrate() == (0, 1)
    assert target.uploaded == ["evidence-a.bin"]


def test_migration_refuses_to_overwrite_different_destination(monkeypatch):
    source = FakeS3({"evidence-a.bin": {"Body": b"source"}})
    target = FakeS3({"evidence-a.bin": {"Body": b"different"}})
    setup_clients(monkeypatch, source, target)

    with pytest.raises(RuntimeError, match="different content"):
        migration.migrate()
