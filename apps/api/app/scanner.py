"""Fail-closed ClamAV scanning for uploaded evidence."""
import os
import socket
import struct


class MalwareDetected(Exception):
    """The scanner identified a malicious payload."""


class ScannerUnavailable(Exception):
    """The malware scanner could not safely inspect the payload."""


def scan_bytes(data: bytes) -> str:
    host = os.getenv("CLAMAV_HOST", "clamav")
    port = int(os.getenv("CLAMAV_PORT", "3310"))
    timeout = max(1.0, min(float(os.getenv("CLAMAV_TIMEOUT_SECONDS", "15")), 120.0))
    try:
        with socket.create_connection((host, port), timeout=timeout) as conn:
            conn.settimeout(timeout)
            conn.sendall(b"zINSTREAM\0")
            for offset in range(0, len(data), 64 * 1024):
                chunk = data[offset:offset + 64 * 1024]
                conn.sendall(struct.pack("!I", len(chunk)) + chunk)
            conn.sendall(struct.pack("!I", 0))
            response_bytes = bytearray()
            while len(response_bytes) < 4096:
                part = conn.recv(min(1024, 4096 - len(response_bytes)))
                if not part:
                    break
                response_bytes.extend(part)
                if b"\0" in part:
                    break
            response = bytes(response_bytes).split(b"\0", 1)[0].decode(
                "utf-8", errors="replace").strip()
    except (OSError, TimeoutError, ValueError) as exc:
        raise ScannerUnavailable("Malware scanner is unavailable") from exc

    if response.endswith(" OK"):
        return response
    if response.endswith(" FOUND"):
        raise MalwareDetected(response)
    raise ScannerUnavailable(response or "Malware scanner returned an empty response")
