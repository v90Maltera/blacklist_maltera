from pathlib import Path

import pytest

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
