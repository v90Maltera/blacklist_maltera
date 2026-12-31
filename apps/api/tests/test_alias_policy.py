from datetime import datetime, timedelta, timezone

from app.alias_policy import is_username_alias_fresh


def test_recent_username_observation_is_fresh():
    now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
    assert is_username_alias_fresh(now - timedelta(days=29), now)


def test_observation_at_thirty_day_boundary_is_fresh():
    now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
    assert is_username_alias_fresh(now - timedelta(days=30), now)


def test_stale_username_observation_is_rejected():
    now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
    assert not is_username_alias_fresh(now - timedelta(days=30, seconds=1), now)


def test_future_observation_is_rejected():
    now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
    assert not is_username_alias_fresh(now + timedelta(seconds=1), now)


def test_missing_observation_is_rejected():
    assert not is_username_alias_fresh(None)


def test_naive_database_timestamp_is_treated_as_utc():
    now = datetime(2026, 12, 31, 12, tzinfo=timezone.utc)
    seen = datetime(2026, 12, 1, 12)
    assert is_username_alias_fresh(seen, now)
