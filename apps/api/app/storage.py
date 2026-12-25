"""Private local or S3-compatible evidence storage with optional envelope encryption."""
import os
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from cryptography.fernet import Fernet, InvalidToken

BACKEND = os.getenv("EVIDENCE_STORAGE_BACKEND", "local").lower()
LOCAL_ROOT = Path(os.getenv("EVIDENCE_STORAGE_PATH", "./private-evidence")).resolve()
BUCKET = os.getenv("S3_BUCKET", "blacklist-evidence")
S3_SERVER_SIDE_ENCRYPTION = os.getenv("S3_SERVER_SIDE_ENCRYPTION", "").strip()
ENCRYPTION_KEY = os.getenv("EVIDENCE_ENCRYPTION_KEY", "").strip()
FERNET = Fernet(ENCRYPTION_KEY.encode()) if ENCRYPTION_KEY else None
ENCRYPTION_MARKER = b"BLN1"


def _validate_key(key: str) -> str:
    if not key or Path(key).name != key or key in {".", ".."}:
        raise ValueError("Invalid evidence storage key")
    return key


def _encode(data: bytes) -> bytes:
    if FERNET is None:
        return data
    return ENCRYPTION_MARKER + FERNET.encrypt(data)


def _decode(data: bytes) -> bytes:
    if not data.startswith(ENCRYPTION_MARKER):
        # Backward compatibility for objects written before application encryption.
        return data
    if FERNET is None:
        raise RuntimeError("EVIDENCE_ENCRYPTION_KEY is required to read encrypted evidence")
    try:
        return FERNET.decrypt(data[len(ENCRYPTION_MARKER):])
    except InvalidToken as exc:
        raise RuntimeError("Evidence encryption key is invalid or the object is corrupted") from exc


def _client():
    endpoint = os.getenv("S3_ENDPOINT_URL") or None
    access = os.getenv("S3_ACCESS_KEY_ID") or None
    secret = os.getenv("S3_SECRET_ACCESS_KEY") or None
    region = os.getenv("S3_REGION", "us-east-1")
    return boto3.client("s3", endpoint_url=endpoint, aws_access_key_id=access,
        aws_secret_access_key=secret, region_name=region)


def put_evidence(key: str, data: bytes, content_type: str) -> None:
    key = _validate_key(key)
    stored = _encode(data)
    if BACKEND == "s3":
        args = {"Bucket": BUCKET, "Key": key, "Body": stored, "ContentType": content_type}
        if S3_SERVER_SIDE_ENCRYPTION and S3_SERVER_SIDE_ENCRYPTION.lower() not in {"none", "off", "disabled"}:
            args["ServerSideEncryption"] = S3_SERVER_SIDE_ENCRYPTION
        _client().put_object(**args)
        return
    if BACKEND != "local":
        raise RuntimeError("EVIDENCE_STORAGE_BACKEND must be local or s3")
    LOCAL_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = LOCAL_ROOT / key
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(target, flags, 0o600)
    with os.fdopen(fd, "wb") as output:
        output.write(stored)


def get_evidence(key: str) -> bytes:
    key = _validate_key(key)
    if BACKEND == "s3":
        try:
            payload = _client().get_object(Bucket=BUCKET, Key=key)["Body"].read()
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"NoSuchKey", "404", "NotFound"}:
                raise FileNotFoundError(key) from exc
            raise
        return _decode(payload)
    if BACKEND != "local":
        raise RuntimeError("EVIDENCE_STORAGE_BACKEND must be local or s3")
    try:
        return _decode((LOCAL_ROOT / key).read_bytes())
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
