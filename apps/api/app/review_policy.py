"""Separation-of-duties rules for central moderation and privacy review."""


def may_review_incident(submitter_telegram_id: int, moderator_telegram_id: int) -> bool:
    return submitter_telegram_id != moderator_telegram_id


def may_review_privacy_request(requester_telegram_id: int, moderator_telegram_id: int) -> bool:
    return requester_telegram_id != moderator_telegram_id
