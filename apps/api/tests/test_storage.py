from pathlib import Path

import pytest
from cryptography.fernet import Fernet, MultiFernet

from app import storage


def test_local_evidence_storage_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "BACKEND", "local")
    monkeypatch.setattr(storage, "LOCAL_ROOT", Path(tmp_path))
    storage.put_evidence("evidence-123.bin", b"%PDF-test", "application/pdf")
    assert storage.get_evidence("evidence-123.bin") == b"%PDF-test"
    storage.delete_evidence("evidence-123.bin")
    with pytest.raises(FileNotFoundError):
        storage.get_evidence("evidence-123.bin")


def test_storage_rejects_path_traversal():
    with pytest.raises(ValueError):
        storage.get_evidence("../outside.bin")

def test_evidence_is_encrypted_at_rest_when_key_is_configured(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "BACKEND", "local")
    monkeypatch.setattr(storage, "LOCAL_ROOT", Path(tmp_path))
    monkeypatch.setattr(storage, "FERNET", Fernet(Fernet.generate_key()))
    storage.put_evidence("encrypted.bin", b"private evidence payload", "application/pdf")
    stored = (Path(tmp_path) / "encrypted.bin").read_bytes()
    assert stored.startswith(storage.ENCRYPTION_MARKER)
    assert b"private evidence payload" not in stored
    assert storage.get_evidence("encrypted.bin") == b"private evidence payload"


def test_encrypted_evidence_rejects_wrong_key(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "BACKEND", "local")
    monkeypatch.setattr(storage, "LOCAL_ROOT", Path(tmp_path))
    monkeypatch.setattr(storage, "FERNET", Fernet(Fernet.generate_key()))
    storage.put_evidence("encrypted.bin", b"private evidence payload", "application/pdf")
    monkeypatch.setattr(storage, "FERNET", Fernet(Fernet.generate_key()))
    with pytest.raises(RuntimeError, match="encryption key is invalid"):
        storage.get_evidence("encrypted.bin")

def test_evidence_key_rotation_reencrypts_old_objects_and_is_idempotent(tmp_path, monkeypatch):
    old_key = Fernet.generate_key()
    new_key = Fernet.generate_key()
    monkeypatch.setattr(storage, "BACKEND", "local")
    monkeypatch.setattr(storage, "LOCAL_ROOT", Path(tmp_path))
    monkeypatch.setattr(storage, "FERNET_KEYS", [Fernet(old_key)])
    monkeypatch.setattr(storage, "FERNET", Fernet(old_key))
    storage.put_evidence("rotate.bin", b"evidence to rotate", "application/pdf")

    keys = [Fernet(new_key), Fernet(old_key)]
    monkeypatch.setattr(storage, "FERNET_KEYS", keys)
    monkeypatch.setattr(storage, "FERNET", MultiFernet(keys))
    assert storage.rotate_evidence_key("rotate.bin") is True

    monkeypatch.setattr(storage, "FERNET_KEYS", [Fernet(new_key)])
    monkeypatch.setattr(storage, "FERNET", Fernet(new_key))
    assert storage.get_evidence("rotate.bin") == b"evidence to rotate"
    assert storage.rotate_evidence_key("rotate.bin") is False


def test_key_rotation_encrypts_legacy_plaintext(tmp_path, monkeypatch):
    key = Fernet.generate_key()
    monkeypatch.setattr(storage, "BACKEND", "local")
    monkeypatch.setattr(storage, "LOCAL_ROOT", Path(tmp_path))
    monkeypatch.setattr(storage, "FERNET_KEYS", [Fernet(key)])
    monkeypatch.setattr(storage, "FERNET", Fernet(key))
    (Path(tmp_path) / "legacy.bin").write_bytes(b"legacy evidence")
    assert storage.rotate_evidence_key("legacy.bin") is True
    stored = (Path(tmp_path) / "legacy.bin").read_bytes()
    assert stored.startswith(storage.ENCRYPTION_MARKER)
    assert storage.get_evidence("legacy.bin") == b"legacy evidence"
    assert storage.rotate_evidence_key("legacy.bin") is False

class TrackedBody:
    def __init__(self, payload):
        self.payload = payload
        self.closed = False

    def read(self):
        return self.payload

    def close(self):
        self.closed = True


def test_s3_evidence_read_closes_stream(tmp_path, monkeypatch):
    body = TrackedBody(b"legacy evidence")
    class FakeS3:
        def get_object(self, **kwargs):
            return {"Body": body}

    monkeypatch.setattr(storage, "BACKEND", "s3")
    monkeypatch.setattr(storage, "_client", lambda: FakeS3())
    assert storage.get_evidence("evidence.bin") == b"legacy evidence"
    assert body.closed is True


def test_s3_key_rotation_closes_stream_and_preserves_content_type(monkeypatch):
    old_key = Fernet.generate_key()
    new_key = Fernet.generate_key()
    old_fernet = Fernet(old_key)
    stored = storage.ENCRYPTION_MARKER + old_fernet.encrypt(b"evidence")
    body = TrackedBody(stored)

    class FakeS3:
        def __init__(self):
            self.put_args = None

        def get_object(self, **kwargs):
            return {"Body": body, "ContentType": "application/pdf"}

        def put_object(self, **kwargs):
            self.put_args = kwargs

    client = FakeS3()
    monkeypatch.setattr(storage, "BACKEND", "s3")
    monkeypatch.setattr(storage, "_client", lambda: client)
    new_fernet = Fernet(new_key)
    monkeypatch.setattr(storage, "FERNET_KEYS", [new_fernet, old_fernet])
    monkeypatch.setattr(storage, "FERNET", MultiFernet([new_fernet, old_fernet]))

    assert storage.rotate_evidence_key("evidence.bin") is True
    assert body.closed is True
    assert client.put_args["ContentType"] == "application/pdf"
    assert client.put_args["Body"].startswith(storage.ENCRYPTION_MARKER)
    assert new_fernet.decrypt(client.put_args["Body"][len(storage.ENCRYPTION_MARKER):]) == b"evidence"
