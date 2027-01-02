"""Safely decrypt and validate a Telegram-delivered encrypted PostgreSQL dump."""
import argparse, os, subprocess, sys
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken

MARKER = b"BLN1"

def decrypt_backup(source: Path, destination: Path) -> Path:
    key = os.getenv("EVIDENCE_ENCRYPTION_KEY", "").strip()
    if not key:
        raise RuntimeError("Set EVIDENCE_ENCRYPTION_KEY from the offline recovery copy")
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite existing file: {destination}")
    payload = source.read_bytes()
    if not payload.startswith(MARKER):
        raise RuntimeError("Unknown backup format: encryption marker is missing")
    try:
        plaintext = Fernet(key.encode()).decrypt(payload[len(MARKER):])
    except (ValueError, InvalidToken) as exc:
        raise RuntimeError("Wrong recovery key or damaged encrypted backup") from exc
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(plaintext)
            output.flush()
            os.fsync(output.fileno())
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    try:
        check = subprocess.run(["pg_restore", "--list", str(destination)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=60, check=False)
        if check.returncode:
            detail = check.stderr.decode("utf-8", errors="replace")[-1200:]
            raise RuntimeError("Decrypted file is not a readable PostgreSQL archive: " + detail)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    return destination

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("encrypted_file", type=Path)
    parser.add_argument("output_dump", type=Path)
    args = parser.parse_args()
    try:
        path = decrypt_backup(args.encrypted_file, args.output_dump)
    except Exception as exc:
        print(f"Restore preparation failed: {exc}", file=sys.stderr)
        return 1
    print(f"Decrypted PostgreSQL archive verified: {path} (permissions 0600)")
    print("Next: restore only into an isolated, empty staging database using pg_restore.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
