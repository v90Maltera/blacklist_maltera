"""Pure Telegram Mini App initData verifier."""
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl


def validate_init_data(raw: str, bot_token: str, max_age: int = 3600, now: float | None = None) -> dict:
    if not bot_token:
        raise ValueError("Telegram bot token is not configured")
    if not isinstance(raw, str) or not raw or len(raw) > 16_384:
        raise ValueError("Invalid Telegram init data")
    try:
        fields = parse_qsl(raw, keep_blank_values=True, strict_parsing=True, max_num_fields=64)
        if len({key for key, _ in fields}) != len(fields):
            raise ValueError("Duplicate Telegram init data field")
        pairs = dict(fields)
        supplied_hash = pairs.pop("hash")
        if len(supplied_hash) != 64 or any(ch not in "0123456789abcdef" for ch in supplied_hash):
            raise ValueError("Invalid Telegram init data hash")
        auth_date = int(pairs["auth_date"])
    except (ValueError, KeyError):
        raise ValueError("Invalid Telegram init data")
    current = time.time() if now is None else now
    if current - auth_date > max_age or auth_date > current + 60:
        raise ValueError("Telegram init data expired")
    check = "\n".join(f"{key}={value}" for key, value in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, supplied_hash):
        raise ValueError("Telegram signature mismatch")
    try:
        user = json.loads(pairs["user"])
        if not isinstance(user, dict):
            raise ValueError("Telegram user missing")
        user_id = user.get("id")
        if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("Telegram user missing")
        user["id"] = user_id
    except (KeyError, TypeError, json.JSONDecodeError):
        raise ValueError("Telegram user missing")
    return user
