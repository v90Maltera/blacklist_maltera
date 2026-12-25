"""Run a live ClamAV integration smoke test from the API container."""
from app.scanner import MalwareDetected, scan_bytes


EICAR = (
    b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$"
    b"EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
)


def main() -> None:
    clean_response = scan_bytes(b"BLACKLIST NETWORK ClamAV clean-file smoke test")
    print(f"Clean payload accepted: {clean_response}")
    try:
        scan_bytes(EICAR)
    except MalwareDetected as exc:
        print(f"EICAR test payload correctly rejected: {exc}")
        return
    raise SystemExit("ClamAV did not detect the EICAR test payload")


if __name__ == "__main__":
    main()
