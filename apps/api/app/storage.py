"""Private local or S3-compatible object storage for incident evidence."""
import os
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

BACKEND = os.getenv("EVIDENCE_STORAGE_BACKEND", "local").lower()
LOCAL_ROOT = Path(os.getenv("EVIDENCE_STORAGE_PATH", "./private-evidence")).resolve()
BUCKET = os.getenv("S3_BUCKET", "blacklist-evidence")

def _validate_key(key: str) -> str:
    if not key or Path(key).name != key or key in {".", ".."}:
        raise ValueError("Invalid evidence storage key")
    return key

def _client():
    endpoint = os.getenv("S3_ENDPOINT_URL") or None
    access = os.getenv("S3_ACCESS_KEY_ID") or None
    secret = os.getenv("S3_SECRET_ACCESS_KEY") or None
    region = os.getenv("S3_REGION", "us-east-1")
    return boto3.client("s3", endpoint_url=endpoint, aws_access_key_id=access,
        aws_secret_access_key=secret, region_name=region)

def put_evidence(key: str, data: bytes, content_type: str) -> None:
    key = _validate_key(key)
    if BACKEND == "s3":
        _client().put_object(Bucket=BUCKET, Key=key, Body=data,
            ContentType=content_type, ServerSideEncryption="AES256")
        return
    if BACKEND != "local":
        raise RuntimeError("EVIDENCE_STORAGE_BACKEND must be local or s3")
    LOCAL_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = LOCAL_ROOT / key
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(target, flags, 0o600)
    with os.fdopen(fd, "wb") as output:
        output.write(data)

def get_evidence(key: str) -> bytes:
    key = _validate_key(key)
    if BACKEND == "s3":
        try:
            return _client().get_object(Bucket=BUCKET, Key=key)["Body"].read()
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"NoSuchKey", "404", "NotFound"}:
                raise FileNotFoundError(key) from exc
            raise
    if BACKEND != "local":
        raise RuntimeError("EVIDENCE_STORAGE_BACKEND must be local or s3")
    try:
        return (LOCAL_ROOT / key).read_bytes()
    except FileNotFoundError:
        raise

def delete_evidence(key: str) -> None:
    key = _validate_key(key)
    if BACKEND == "s3":
        _client().delete_object(Bucket=BUCKET, Key=key)
        return
    if BACKEND != "local":
        raise RuntimeError("EVIDENCE_STORAGE_BACKEND must be local or s3")
    try:
        (LOCAL_ROOT / key).unlink()
    except FileNotFoundError:
        raise
