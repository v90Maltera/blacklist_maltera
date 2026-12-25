"""Verify private S3/MinIO put, get and delete permissions."""
from uuid import uuid4

from app import storage
from app.storage import delete_evidence, get_evidence, put_evidence


def main() -> None:
    if storage.FERNET is None:
        raise SystemExit("EVIDENCE_ENCRYPTION_KEY is not configured")
    key = f"storage-smoke-{uuid4().hex}.bin"
    payload = b"BLACKLIST NETWORK private evidence storage smoke test"
    created = False
    try:
        put_evidence(key, payload, "application/octet-stream")
        created = True
        restored = get_evidence(key)
        if restored != payload:
            raise SystemExit("S3 storage roundtrip returned different bytes")
        print("Encrypted private evidence storage put/get passed")
    finally:
        if created:
            delete_evidence(key)
    print("Private evidence storage delete passed")


if __name__ == "__main__":
    main()
