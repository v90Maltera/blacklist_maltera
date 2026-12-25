"""Replicate PostgreSQL dumps to a private external S3-compatible bucket."""
import hashlib
import logging
import os
from pathlib import Path
import time

import boto3
from botocore.exceptions import ClientError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("blacklist-offsite-backup")


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def object_key(filename: str, prefix: str) -> str:
    if Path(filename).name != filename or not filename.startswith("blacklist-") or not filename.endswith(".dump"):
        raise ValueError("Unexpected backup filename")
    clean_prefix = prefix.strip("/")
    if any(part in {".", ".."} for part in clean_prefix.split("/")) or "\\" in clean_prefix:
        raise ValueError("Invalid off-site backup prefix")
    return f"{clean_prefix}/{filename}" if clean_prefix else filename


def sync_file(client, path: Path, bucket: str, prefix: str, sse: str = "AES256") -> bool:
    key = object_key(path.name, prefix)
    digest = file_sha256(path)
    try:
        remote = client.head_object(Bucket=bucket, Key=key)
        if remote.get("Metadata", {}).get("sha256") == digest:
            log.info("Off-site backup is current: s3://%s/%s", bucket, key)
            return False
    except ClientError as exc:
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        if status != 404:
            raise

    extra_args = {"Metadata": {"sha256": digest}}
    if sse and sse.lower() not in {"none", "off", "disabled"}:
        extra_args["ServerSideEncryption"] = sse
    client.upload_file(str(path), bucket, key, ExtraArgs=extra_args)
    verified = client.head_object(Bucket=bucket, Key=key)
    if verified.get("Metadata", {}).get("sha256") != digest:
        raise RuntimeError(f"Off-site backup checksum metadata verification failed for {key}")
    log.info("Replicated backup: s3://%s/%s", bucket, key)
    return True


def build_client():
    endpoint = os.getenv("OFFSITE_S3_ENDPOINT_URL", "").strip()
    access_key = os.getenv("OFFSITE_S3_ACCESS_KEY_ID", "").strip()
    secret_key = os.getenv("OFFSITE_S3_SECRET_ACCESS_KEY", "").strip()
    if not endpoint.startswith("https://"):
        raise RuntimeError("OFFSITE_S3_ENDPOINT_URL must use HTTPS")
    if not access_key or not secret_key:
        raise RuntimeError("Off-site S3 credentials are required")
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=access_key,
        aws_secret_access_key=secret_key,
        region_name=os.getenv("OFFSITE_S3_REGION", "us-east-1"),
    )


def sync_once() -> int:
    bucket = os.getenv("OFFSITE_S3_BUCKET", "").strip()
    if not bucket:
        raise RuntimeError("OFFSITE_S3_BUCKET is required")
    backup_dir = Path(os.getenv("BACKUP_DIR", "/backups"))
    prefix = os.getenv("OFFSITE_S3_PREFIX", "blacklist-db")
    sse = os.getenv("OFFSITE_S3_SSE", "AES256")
    client = build_client()
    synced = 0
    for path in sorted(backup_dir.glob("blacklist-*.dump")):
        if path.is_file() and sync_file(client, path, bucket, prefix, sse):
            synced += 1
    return synced


def main() -> None:
    interval = max(300, int(os.getenv("OFFSITE_BACKUP_INTERVAL_SECONDS", "3600")))
    log.info("Off-site backup replication started; interval=%s seconds", interval)
    while True:
        try:
            log.info("Off-site backup pass complete; uploaded=%s", sync_once())
        except Exception:
            log.exception("Off-site backup replication failed; local backups are retained")
        time.sleep(interval)


if __name__ == "__main__":
    main()
