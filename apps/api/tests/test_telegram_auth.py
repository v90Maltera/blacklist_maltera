import hashlib
import hmac
import json
from urllib.parse import urlencode
import pytest
from app.telegram_auth import validate_init_data

def make_init_data(token: str, user_id: int, auth_date: int) -> str:
    values = {"auth_date": str(auth_date), "query_id": "AAExample", "user": json.dumps({"id": user_id, "first_name": "Test"}, separators=(",", ":"))}
    check = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    values["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(values)

def test_valid_telegram_init_data():
    raw = make_init_data("test-token", 9876543210, 1_800_000_000)
    assert validate_init_data(raw, "test-token", max_age=300, now=1_800_000_100)["id"] == 9876543210

def test_expired_init_data_is_rejected():
    raw = make_init_data("test-token", 12345, 1_800_000_000)
    with pytest.raises(ValueError, match="expired"):
        validate_init_data(raw, "test-token", max_age=30, now=1_800_000_100)

def test_tampered_init_data_is_rejected():
    raw = make_init_data("test-token", 12345, 1_800_000_000).replace("12345", "54321")
    with pytest.raises(ValueError, match="signature"):
        validate_init_data(raw, "test-token", max_age=300, now=1_800_000_100)
