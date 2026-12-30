"""Private local or S3-compatible evidence storage with optional envelope encryption."""
import os
from pathlib import Path

import boto3
from botocore.exceptions import ClientError
from cryptography.fernet import Fernet, InvalidToken, MultiFernet
import tempfile

BACKEND = os.getenv("EVIDENCE_STORAGE_BACKEND", "local").lower()
LOCAL_ROOT = Path(os.getenv("EVIDENCE_STORAGE_PATH", "./private-evidence")).resolve()
BUCKET = os.getenv("S3_BUCKET", "blacklist-evidence")
S3_SERVER_SIDE_ENCRYPTION = os.getenv("S3_SERVER_SIDE_ENCRYPTION", "").strip()
ENCRYPTION_KEY = os.getenv("EVIDENCE_ENCRYPTION_KEY", "").strip()
FALLBACK_KEYS = [key.strip() for key in os.getenv("EVIDENCE_ENCRYPTION_KEYS", "").split(",") if key.strip()]
FERNET_KEYS = [Fernet(key.encode()) for key in ([ENCRYPTION_KEY] if ENCRYPTION_KEY else []) + FALLBACK_KEYS]
FERNET = MultiFernet(FERNET_KEYS) if len(FERNET_KEYS) > 1 else (FERNET_KEYS[0] if FERNET_KEYS else None)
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



def _read_stored(key: str) -> tuple[bytes, str | None]:
    key = _validate_key(key)
    if BACKEND == "s3":
        try:
            response = _client().get_object(Bucket=BUCKET, Key=key)
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"NoSuchKey", "404", "NotFound"}:
                raise FileNotFoundError(key) from exc
            raise
        body = response["Body"]
        try:
            return body.read(), response.get("ContentType")
        finally:
            body.close()
    if BACKEND != "local":
        raise RuntimeError("EVIDENCE_STORAGE_BACKEND must be local or s3")
    return (LOCAL_ROOT / key).read_bytes(), None


def _write_stored(key: str, payload: bytes, content_type: str | None = None) -> None:
    key = _validate_key(key)
    if BACKEND == "s3":
        args = {"Bucket": BUCKET, "Key": key, "Body": payload}
        if content_type:
            args["ContentType"] = content_type
        if S3_SERVER_SIDE_ENCRYPTION and S3_SERVER_SIDE_ENCRYPTION.lower() not in {"none", "off", "disabled"}:
            args["ServerSideEncryption"] = S3_SERVER_SIDE_ENCRYPTION
        _client().put_object(**args)
        return
    if BACKEND != "local":
        raise RuntimeError("EVIDENCE_STORAGE_BACKEND must be local or s3")
    LOCAL_ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = LOCAL_ROOT / key
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=LOCAL_ROOT, prefix=".rotate-", delete=False) as output:
            temp_path = Path(output.name)
            os.chmod(temp_path, 0o600)
            output.write(payload)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temp_path, target)
    finally:
        if temp_path is not None and temp_path.exists():
            temp_path.unlink()


def rotate_evidence_key(key: str) -> bool:
    """Encrypt legacy plaintext or re-encrypt an older token with the primary key."""
    if not FERNET_KEYS:
        raise RuntimeError("EVIDENCE_ENCRYPTION_KEY is required for evidence key rotation")
    stored, content_type = _read_stored(key)
    if not stored.startswith(ENCRYPTION_MARKER):
        _write_stored(key, ENCRYPTION_MARKER + FERNET_KEYS[0].encrypt(stored), content_type)
        return True
    token = stored[len(ENCRYPTION_MARKER):]
    try:
        FERNET_KEYS[0].decrypt(token)
        return False
    except InvalidToken:
        pass
    try:
        plaintext = FERNET.decrypt(token)
    except InvalidToken as exc:
        raise RuntimeError("None of the configured evidence keys can decrypt this object") from exc
    rotated = ENCRYPTION_MARKER + FERNET_KEYS[0].encrypt(plaintext)
    _write_stored(key, rotated, content_type)
    return True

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
            body = _client().get_object(Bucket=BUCKET, Key=key)["Body"]
            try:
                payload = body.read()
            finally:
                body.close()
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


def encrypt_evidence(data: bytes) -> bytes:
    """Encrypt evidence before storing it in the managed database."""
    if FERNET is None:
        raise RuntimeError("EVIDENCE_ENCRYPTION_KEY is required for database evidence storage")
    return ENCRYPTION_MARKER + FERNET.encrypt(data)


def decrypt_evidence(data: bytes) -> bytes:
    """Decrypt evidence read from the managed database."""
    return _decode(data)
