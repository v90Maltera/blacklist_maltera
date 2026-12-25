"""Verify private S3/MinIO put, get and delete permissions."""
from uuid import uuid4

from app.storage import delete_evidence, get_evidence, put_evidence


def main() -> None:
    key = f"storage-smoke-{uuid4().hex}.bin"
    payload = b"BLACKLIST NETWORK private evidence storage smoke test"
    try:
        put_evidence(key, payload, "application/octet-stream")
        restored = get_evidence(key)
        if restored != payload:
            raise SystemExit("S3 storage roundtrip returned different bytes")
        print("Private evidence storage put/get passed")
    finally:
        try:
            delete_evidence(key)
        except FileNotFoundError:
            pass
    print("Private evidence storage delete passed")


if __name__ == "__main__":
    main()
