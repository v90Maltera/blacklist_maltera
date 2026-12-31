"""Freshness policy for mutable Telegram usernames."""
from datetime import datetime, timedelta, timezone


USERNAME_ALIAS_MAX_AGE = timedelta(days=30)


def is_username_alias_fresh(last_seen_at: datetime | None, now: datetime | None = None) -> bool:
    """Only resolve a mutable username when the network observed it recently.

    Telegram usernames can be reassigned. This is a conservative freshness
    check, not proof of current ownership; numeric Telegram IDs remain the
    stable identity key.
    """
    if last_seen_at is None:
        return False
    current = now or datetime.now(timezone.utc)
    seen = last_seen_at
    if seen.tzinfo is None:
        seen = seen.replace(tzinfo=timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    age = current - seen
    return timedelta(0) <= age <= USERNAME_ALIAS_MAX_AGE
