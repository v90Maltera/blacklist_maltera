"""Separation-of-duties rules for central moderation and privacy review."""


def may_review_incident(submitter_telegram_id: int, moderator_telegram_id: int) -> bool:
    return submitter_telegram_id != moderator_telegram_id


def may_review_privacy_request(requester_telegram_id: int, moderator_telegram_id: int) -> bool:
    return requester_telegram_id != moderator_telegram_id


def may_submit_appeal(reported_telegram_id: int, actor_telegram_id: int) -> bool:
    """Only the account named in an incident may submit its appeal."""
    return reported_telegram_id == actor_telegram_id


def redact_appeal_reason(details: dict) -> dict:
    """Preserve the audit event while removing appeal text after a successful appeal."""
    redacted = dict(details or {})
    if "appeal_reason" in redacted:
        redacted["appeal_reason"] = "[REDACTED: successful appeal]"
    return redacted


def may_update_community_settings(
    actor_role: str, is_owner: bool, is_admin: bool, changed_fields: set[str]
) -> bool:
    """Keep local community administration separate from network-wide authority."""
    if not changed_fields:
        return False
    if actor_role == "super_admin":
        return True
    if "network_enabled" in changed_fields:
        return False
    if is_owner:
        return True
    if is_admin:
        return changed_fields.issubset({"alerts_enabled"})
    return False



def may_access_assigned_incident(
    actor_role: str, actor_telegram_id: int, assigned_to_telegram_id: int | None
) -> bool:
    """Limit case material to its assignee; senior network staff can oversee all cases."""
    if actor_role in {"network_admin", "senior_moderator", "super_admin"}:
        return True
    if assigned_to_telegram_id is None:
        return actor_role == "network_moderator"
    return actor_role == "network_moderator" and actor_telegram_id == assigned_to_telegram_id



def may_update_network_community_settings(
    actor_role: str, network_enabled: bool, changed_fields: set[str]
) -> bool:
    """Keep pending-community approval and network participation superadmin-only."""
    if not changed_fields:
        return False
    if actor_role == "super_admin":
        return True
    if actor_role != "network_admin" or not network_enabled:
        return False
    return "network_enabled" not in changed_fields
