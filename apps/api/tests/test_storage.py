from pathlib import Path

import pytest
from cryptography.fernet import Fernet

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
