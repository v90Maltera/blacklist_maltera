"""Separation-of-duties rules for central moderation and privacy review."""


def may_review_incident(submitter_telegram_id: int, moderator_telegram_id: int) -> bool:
    return submitter_telegram_id != moderator_telegram_id


def may_review_privacy_request(requester_telegram_id: int, moderator_telegram_id: int) -> bool:
    return requester_telegram_id != moderator_telegram_id


def may_submit_appeal(reported_telegram_id: int, actor_telegram_id: int) -> bool:
    """Only the account named in an incident may submit its appeal."""
    return reported_telegram_id == actor_telegram_id
