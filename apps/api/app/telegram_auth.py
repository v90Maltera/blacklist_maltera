"""Pure Telegram Mini App initData verifier."""
import hashlib, hmac, json, time
from urllib.parse import parse_qsl

def validate_init_data(raw: str, bot_token: str, max_age: int = 3600, now: float | None = None) -> dict:
    if not bot_token:
        raise ValueError("Telegram bot token is not configured")
    try:
        pairs = dict(parse_qsl(raw, keep_blank_values=True, strict_parsing=True))
        supplied_hash = pairs.pop("hash")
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
        user["id"] = int(user["id"])
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise ValueError("Telegram user missing")
    return user
