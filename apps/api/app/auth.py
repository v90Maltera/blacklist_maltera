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
    role = "user"
    if uid in settings.ids(settings.superadmin_ids):
        role = "super_admin"
    elif uid in settings.ids(settings.senior_moderator_ids):
        role = "senior_moderator"
    elif uid in settings.ids(settings.network_moderator_ids):
        role = "network_moderator"
    else:
        async with SessionLocal() as db:
            assignment = await db.scalar(select(NetworkRoleAssignment).where(NetworkRoleAssignment.telegram_user_id == uid))
        if assignment and assignment.role in {"network_admin", "network_moderator", "senior_moderator"}:
            role = assignment.role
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
