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

def test_duplicate_init_data_fields_are_rejected():
    raw = make_init_data("test-token", 12345, 1_800_000_000)
    with pytest.raises(ValueError, match="Invalid Telegram init data"):
        validate_init_data(raw + "&user=%7B%22id%22%3A999%7D", "test-token",
            max_age=300, now=1_800_000_100)


def test_oversized_init_data_is_rejected():
    with pytest.raises(ValueError, match="Invalid Telegram init data"):
        validate_init_data("x=" + "a" * 16_385, "test-token")


def test_non_positive_or_boolean_telegram_user_id_is_rejected():
    for user_id in (0, -1, True, "12345"):
        values = {"auth_date": "1800000000", "user": json.dumps({"id": user_id})}
        check = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
        secret = hmac.new(b"WebAppData", b"test-token", hashlib.sha256).digest()
        values["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
        with pytest.raises(ValueError, match="Telegram user missing"):
            validate_init_data(urlencode(values), "test-token", max_age=300, now=1_800_000_100)


def test_community_admin_membership_cannot_grant_network_staff_role():
    from app.auth import resolve_actor_role

    # Community admin IDs are intentionally not part of network-role resolution.
    assert resolve_actor_role(123, set(), set(), set(), None) == "user"


def test_network_role_resolution_preserves_privilege_precedence():
    from app.auth import resolve_actor_role

    assert resolve_actor_role(123, {123}, {123}, {123}, "network_admin") == "super_admin"
    assert resolve_actor_role(123, set(), {123}, {123}, "network_admin") == "senior_moderator"
    assert resolve_actor_role(123, set(), set(), {123}, "network_admin") == "network_moderator"
    assert resolve_actor_role(123, set(), set(), set(), "network_admin") == "network_admin"


def test_unknown_or_unsupported_assignment_falls_back_to_regular_user():
    from app.auth import resolve_actor_role

    assert resolve_actor_role(123, set(), set(), set(), "community_admin") == "user"
    assert resolve_actor_role(123, set(), set(), set(), "owner") == "user"
    assert resolve_actor_role(123, set(), set(), set(), None) == "user"
