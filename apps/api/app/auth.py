"""Telegram WebApp authentication and role checks."""
from dataclasses import dataclass
from fastapi import Header, HTTPException
from .db import settings, SessionLocal
from .models import NetworkRoleAssignment
from sqlalchemy import select
from .telegram_auth import validate_init_data

@dataclass(frozen=True)
class Actor:
    telegram_id: int
    username: str | None
    first_name: str | None
    role: str

def resolve_actor_role(
    telegram_id: int,
    superadmin_ids: set[int],
    senior_moderator_ids: set[int],
    network_moderator_ids: set[int],
    assigned_role: str | None,
) -> str:
    """Resolve only network-level roles; community membership never grants staff access."""
    if telegram_id in superadmin_ids:
        return "super_admin"
    if telegram_id in senior_moderator_ids:
        return "senior_moderator"
    if telegram_id in network_moderator_ids:
        return "network_moderator"
    if assigned_role in {"network_admin", "network_moderator", "senior_moderator"}:
        return assigned_role
    return "user"


def verify_init_data(raw: str) -> dict:
    try:
        return validate_init_data(raw, settings.bot_token, settings.telegram_init_data_max_age)
    except ValueError as exc:
        status = 503 if "not configured" in str(exc) else 401
        raise HTTPException(status, str(exc))

async def current_actor(x_telegram_init_data: str | None = Header(default=None)) -> Actor:
    if not x_telegram_init_data:
        raise HTTPException(401, "Open this app from Telegram to authenticate")
    user = verify_init_data(x_telegram_init_data)
    uid = user["id"]
    async with SessionLocal() as db:
        assignment = await db.scalar(select(NetworkRoleAssignment).where(NetworkRoleAssignment.telegram_user_id == uid))
    role = resolve_actor_role(
        uid,
        settings.ids(settings.superadmin_ids),
        settings.ids(settings.senior_moderator_ids),
        settings.ids(settings.network_moderator_ids),
        assignment.role if assignment else None,
    )
    return Actor(uid, user.get("username"), user.get("first_name"), role)

def require_network_moderator(actor: Actor) -> None:
    if actor.role not in {"network_admin", "network_moderator", "senior_moderator", "super_admin"}:
        raise HTTPException(403, "Network moderator role required")

def require_network_admin(actor: Actor) -> None:
    if actor.role not in {"network_admin", "super_admin"}:
        raise HTTPException(403, "Network administrator role required")

def require_superadmin(actor: Actor) -> None:
    if actor.role != "super_admin":
        raise HTTPException(403, "Super admin role required")
