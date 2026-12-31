"""Validation helpers for authoritative Telegram community role snapshots."""


def normalize_admin_snapshot(members: list[dict] | None) -> tuple[int | None, set[int]]:
    if not isinstance(members, list):
        raise ValueError("members must be a list")
    owner_ids: list[int] = []
    admin_ids: set[int] = set()
    seen: set[int] = set()
    for member in members:
        if not isinstance(member, dict):
            raise ValueError("each member must be an object")
        user_id = member.get("user_id")
        is_admin = member.get("is_admin", False)
        is_owner = member.get("is_owner", False)
        if isinstance(user_id, bool) or not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("member user_id must be a positive integer")
        if user_id in seen:
            raise ValueError("duplicate member user_id in snapshot")
        if not isinstance(is_admin, bool) or not isinstance(is_owner, bool):
            raise ValueError("member role flags must be boolean")
        if is_owner and is_admin:
            raise ValueError("community owner cannot also be listed as an administrator")
        seen.add(user_id)
        if is_owner:
            owner_ids.append(user_id)
        elif is_admin:
            admin_ids.add(user_id)
    if len(owner_ids) > 1:
        raise ValueError("snapshot cannot contain more than one community owner")
    return (owner_ids[0] if owner_ids else None), admin_ids
