"""Download and SHA-256 verify one off-site PostgreSQL dump."""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile

from backup_replicate import build_client, object_key


def download_backup(remote_key: str) -> Path:
    bucket = os.getenv("OFFSITE_S3_BUCKET", "").strip()
    if not bucket:
        raise RuntimeError("OFFSITE_S3_BUCKET is required")
    prefix = os.getenv("OFFSITE_S3_PREFIX", "blacklist-db")
    filename = Path(remote_key).name
    try:
        expected_key = object_key(filename, prefix)
    except ValueError as exc:
        raise ValueError("Pass a valid backup filename or its exact configured object key") from exc
    if remote_key not in {filename, expected_key}:
        raise ValueError("Pass a backup filename or its exact configured object key")

    client = build_client()
    response = client.get_object(Bucket=bucket, Key=expected_key)
    body = response["Body"]
    try:
        expected_digest = response.get("Metadata", {}).get("sha256", "").lower()
        if len(expected_digest) != 64:
            raise RuntimeError("Off-site object has no valid SHA-256 metadata")

        backup_dir = Path(os.getenv("BACKUP_DIR", "/backups"))
        backup_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        destination = backup_dir / filename
        if destination.exists():
            digest = hashlib.sha256(destination.read_bytes()).hexdigest()
            if digest == expected_digest:
                os.chmod(destination, 0o600)
                return destination
            raise RuntimeError(f"Local backup already exists with different content: {destination}")

        digest = hashlib.sha256()
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(mode="wb", dir=backup_dir, prefix=".offsite-restore-", delete=False) as output:
                temp_path = Path(output.name)
                os.chmod(temp_path, 0o600)
                for chunk in iter(lambda: body.read(1024 * 1024), b""):
                    output.write(chunk)
                    digest.update(chunk)
                output.flush()
                os.fsync(output.fileno())
            if digest.hexdigest() != expected_digest:
                raise RuntimeError("Off-site backup SHA-256 verification failed")
            os.replace(temp_path, destination)
            return destination
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()
    finally:
        body.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key", required=True, help="Backup filename or exact object key")
    args = parser.parse_args()
    path = download_backup(args.key)
    print(f"Verified off-site backup downloaded to {path}")


if __name__ == "__main__":
    main()
