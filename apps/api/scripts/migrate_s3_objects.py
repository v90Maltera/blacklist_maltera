"""Copy legacy MinIO/S3 evidence objects to the new RustFS/S3 bucket.

The script is non-destructive: it never deletes source objects. Existing destination
objects are verified and skipped only when their SHA-256 matches.
"""
import hashlib
import logging
import os

import boto3
from botocore.exceptions import ClientError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("blacklist-evidence-migration")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def client(prefix: str):
    endpoint = os.getenv(f"{prefix}_S3_ENDPOINT_URL") if prefix else os.getenv("S3_ENDPOINT_URL")
    access = os.getenv(f"{prefix}_S3_ACCESS_KEY_ID") if prefix else os.getenv("S3_ACCESS_KEY_ID")
    secret = os.getenv(f"{prefix}_S3_SECRET_ACCESS_KEY") if prefix else os.getenv("S3_SECRET_ACCESS_KEY")
    if not endpoint or not access or not secret:
        raise RuntimeError(f"Missing endpoint or credentials for {prefix or 'target'} storage")
    return boto3.client("s3", endpoint_url=endpoint, aws_access_key_id=access,
        aws_secret_access_key=secret, region_name=os.getenv("S3_REGION", "us-east-1"))


def migrate() -> tuple[int, int]:
    source_bucket = os.getenv("LEGACY_S3_BUCKET", "blacklist-evidence")
    target_bucket = os.getenv("S3_BUCKET", "blacklist-evidence")
    source = client("LEGACY")
    target = client("")
    paginator = source.get_paginator("list_objects_v2")
    copied = 0
    skipped = 0

    for page in paginator.paginate(Bucket=source_bucket):
        for item in page.get("Contents", []):
            key = item["Key"]
            old = source.get_object(Bucket=source_bucket, Key=key)
            payload = old["Body"].read()
            digest = sha256(payload)
            try:
                existing = target.get_object(Bucket=target_bucket, Key=key)
                existing_digest = sha256(existing["Body"].read())
                if existing_digest == digest:
                    skipped += 1
                    continue
                raise RuntimeError(f"Destination object exists with different content: {key}")
            except ClientError as exc:
                code = str(exc.response.get("Error", {}).get("Code", ""))
                if code not in {"NoSuchKey", "404", "NotFound"}:
                    raise

            target.put_object(
                Bucket=target_bucket,
                Key=key,
                Body=payload,
                ContentType=old.get("ContentType") or "application/octet-stream",
                Metadata=old.get("Metadata") or {},
            )
            verified = target.get_object(Bucket=target_bucket, Key=key)
            if sha256(verified["Body"].read()) != digest:
                raise RuntimeError(f"Destination checksum verification failed: {key}")
            copied += 1
            log.info("Migrated evidence object %s (%s bytes)", key, len(payload))

    return copied, skipped


if __name__ == "__main__":
    copied, skipped = migrate()
    print(f"Evidence migration complete: copied={copied}, already_verified={skipped}")
