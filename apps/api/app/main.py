"""MALTERA BLACKLIST API: incident intake, central review, observations and alerts."""
from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
import asyncio
import hashlib
import json
import logging
import os
import re
import secrets
import subprocess
import tempfile
import shutil
import uuid
from urllib.request import Request, urlopen

from fastapi import Depends, FastAPI, Header, HTTPException, Query, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_, and_, text, delete
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession

from .community_sync import normalize_admin_snapshot
from .auth import Actor, current_actor, require_network_moderator, require_network_admin, require_superadmin
from .db import SessionLocal, engine, settings
from .storage import encrypt_evidence, decrypt_evidence
from .review_policy import may_review_incident, may_review_privacy_request, may_submit_appeal, may_update_community_settings, may_access_assigned_incident, may_update_network_community_settings, redact_appeal_reason
from .scanner import MalwareDetected, ScannerUnavailable, scan_bytes
from .models import (
    Base, Community, CommunityAdmin, CommunityAccountObservation, AccountAlias, CategoryDefinition, Incident,
    IncidentCategory, IncidentStatus, EvidenceMetadata, IncidentAssignment, ReviewDecision,
    AlertDelivery, AuditEvent, RateLimitEvent, NetworkRoleAssignment, PrivacyRequest, EvidenceBlob,
)

async def retention_scheduler():
    """Run privacy retention inside the API service; no separate paid worker is required."""
    interval = max(3600, int(os.getenv("RETENTION_RUN_INTERVAL_SECONDS", "86400")))
    log.info("Privacy retention scheduler started; interval=%s seconds", interval)
    await asyncio.sleep(60)
    log.info("Running scheduled privacy retention")
    while True:
        try:
            async with SessionLocal() as session:
                result = await retention_purge(settings.bot_internal_secret, session)
            log.info("Scheduled retention completed: %s", result)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Scheduled retention failed; it will retry at the next interval")
        await asyncio.sleep(interval)


def create_and_send_encrypted_backup() -> int:
    """Create a compressed PostgreSQL dump and deliver it encrypted to superadmins."""
    if not settings.bot_token:
        raise RuntimeError("BOT_TOKEN is required for offsite backup delivery")
    recipients=sorted(settings.ids(settings.superadmin_ids))
    if not recipients:
        raise RuntimeError("SUPERADMIN_IDS is empty; no private backup destination is configured")
    if not shutil.which("pg_dump"):
        raise RuntimeError("PostgreSQL 17 client (pg_dump) is not installed")
    db_url=make_url(settings.database_url)
    if not db_url.host or not db_url.database:
        raise RuntimeError("DATABASE_URL is missing host or database")
    pg_env=os.environ.copy()
    pg_port=db_url.port or 5432
    # pg_dump needs session semantics; Supabase's 6543 transaction pooler
    # is not suitable, while the same pooler host exposes session mode on 5432.
    if db_url.host.endswith(".pooler.supabase.com") and pg_port==6543:
        pg_port=5432
    pg_env.update({
        "PGHOST":db_url.host,
        "PGPORT":str(pg_port),
        "PGUSER":db_url.username or "",
        "PGPASSWORD":db_url.password or "",
        "PGDATABASE":db_url.database,
        "PGSSLMODE":"require",
    })
    max_dump_bytes=max(1_000_000,int(os.getenv("BACKUP_MAX_DUMP_BYTES","33000000")))
    with tempfile.TemporaryDirectory(prefix="blacklist-backup-") as temp_dir:
        dump_path=os.path.join(temp_dir,"maltera-blacklist.dump")
        with open(dump_path,"wb") as output:
            result=subprocess.run(
                ["pg_dump","--format=custom","--no-owner","--no-acl","--no-password"],
                env=pg_env,stdout=output,stderr=subprocess.PIPE,timeout=300,check=False)
        if result.returncode:
            detail=result.stderr.decode("utf-8",errors="replace")[-1200:]
            raise RuntimeError("pg_dump failed: "+detail)
        dump_size=os.path.getsize(dump_path)
        if dump_size <= 0:
            raise RuntimeError("pg_dump produced an empty database archive")
        if dump_size>max_dump_bytes:
            raise RuntimeError(f"Encrypted backup skipped: database dump is {dump_size} bytes; configured limit is {max_dump_bytes}")
        # Validate the custom-format archive before encrypting or sending it.
        # A successful pg_dump exit alone is not enough to prove the file is readable.
        validation=subprocess.run(
            ["pg_restore","--list",dump_path],
            stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=60,check=False)
        if validation.returncode:
            detail=validation.stderr.decode("utf-8",errors="replace")[-1200:]
            raise RuntimeError("pg_restore rejected the generated backup: "+detail)
        with open(dump_path,"rb") as source:
            encrypted=encrypt_evidence(source.read())
    if len(encrypted)>49_000_000:
        raise RuntimeError("Encrypted backup exceeds Telegram's document size limit")
    stamp=datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    filename=f"maltera-blacklist-backup-{stamp}.dump.enc"
    boundary="----blacklist"+secrets.token_hex(18)
    caption=("MALTERA BLACKLIST — ежедневная резервная копия базы. "
        "Файл зашифрован; для восстановления требуется EVIDENCE_ENCRYPTION_KEY.")
    sent=0
    for chat_id in recipients:
        parts=[
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{chat_id}\r\n".encode(),
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"caption\"\r\n\r\n{caption}\r\n".encode(),
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"document\"; filename=\"{filename}\"\r\nContent-Type: application/octet-stream\r\n\r\n".encode(),
            encrypted,
            f"\r\n--{boundary}--\r\n".encode(),
        ]
        request=Request(
            f"https://api.telegram.org/bot{settings.bot_token}/sendDocument",
            data=b"".join(parts),
            headers={"Content-Type":f"multipart/form-data; boundary={boundary}"},
            method="POST")
        try:
            with urlopen(request,timeout=120) as response:
                result=json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            # Never let urllib include the bot-token URL in service logs.
            raise RuntimeError(f"Telegram backup delivery failed ({type(exc).__name__})") from None
        if not result.get("ok"):
            raise RuntimeError(f"Telegram rejected backup delivery to superadmin {chat_id}")
        sent+=1
    log.info("Encrypted database backup delivered to %s superadmin chat(s); bytes=%s",sent,len(encrypted))
    return len(encrypted)


async def backup_scheduler():
    """Deliver one encrypted offsite database backup per day to configured superadmins."""
    interval=max(3600,int(os.getenv("BACKUP_INTERVAL_SECONDS","86400")))
    await asyncio.sleep(300)
    while True:
        try:
            async with SessionLocal() as session:
                last=await session.scalar(select(func.max(AuditEvent.created_at)).where(
                    AuditEvent.action=="backup.completed"))
            if last and (datetime.now(timezone.utc)-last).total_seconds()<interval:
                await asyncio.sleep(min(interval,3600))
                continue
            encrypted_bytes=await asyncio.to_thread(create_and_send_encrypted_backup)
            async with SessionLocal() as session:
                await audit(session,None,"backup.completed","backup","daily",{"encrypted_bytes":encrypted_bytes})
                await session.commit()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.exception("Encrypted offsite backup failed; retrying in one hour")
            try:
                async with SessionLocal() as session:
                    await audit(session,None,"backup.failed","backup","daily",{
                        "error_type":type(exc).__name__,
                        "message":"Резервная копия не создана или не доставлена. Подробности доступны в защищённых логах службы."
                    })
                    await session.commit()
            except Exception:
                log.exception("Could not persist encrypted backup failure to audit history")
            await asyncio.sleep(3600)
            continue
        await asyncio.sleep(interval)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.app_env != "production":
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    retention_task = asyncio.create_task(retention_scheduler()) if settings.app_env == "production" else None
    backup_task = asyncio.create_task(backup_scheduler()) if settings.app_env == "production" else None
    try:
        yield
    finally:
        tasks=[task for task in (retention_task,backup_task) if task]
        for task in tasks: task.cancel()
        if tasks: await asyncio.gather(*tasks,return_exceptions=True)
        await engine.dispose()

app = FastAPI(title="MALTERA BLACKLIST API", version="0.4.0", lifespan=lifespan)
log = logging.getLogger("blacklist.privacy")
log.setLevel(logging.INFO)
allowed_origins = {origin.strip() for origin in settings.web_origin.split(",") if origin.strip()}
if settings.app_env != "production":
    allowed_origins.add("http://localhost:3000")
@app.middleware("http")
async def security_headers(request, call_next):
    preview_origins={origin.strip().rstrip("/") for origin in os.getenv("PREVIEW_READ_ONLY_ORIGINS","").split(",") if origin.strip()}
    origin=request.headers.get("origin","").rstrip("/")
    if origin in preview_origins and request.method not in {"GET","HEAD","OPTIONS"}:
        response=JSONResponse(status_code=409,content={"detail":"This preview is read-only because it uses the production database."})
    else:
        response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
    if request.url.path.startswith("/api/v1/") or request.url.path.startswith("/internal/"):
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
    return response

# CORS must wrap the preview write-guard so browsers receive the explicit 409 response.
app.add_middleware(CORSMiddleware, allow_origins=sorted(allowed_origins),
    allow_credentials=False, allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Telegram-Init-Data", "X-Internal-Secret"])

async def db_session():
    async with SessionLocal() as session:
        yield session

def check_internal(secret: str | None):
    if not settings.bot_internal_secret or not secret or not secrets.compare_digest(settings.bot_internal_secret, secret):
        raise HTTPException(401, "Invalid internal service credential")

async def enforce_rate_limit(db: AsyncSession, actor_id: int, action: str, maximum: int, window_seconds: int):
    # Serialize checks per actor/action so parallel requests cannot race past the limit.
    # PostgreSQL serializes concurrent requests; SQLite unit tests use the same
    # policy without a PostgreSQL-only advisory-lock function.
    if db.get_bind().dialect.name == "postgresql":
        await db.execute(select(func.pg_advisory_xact_lock(
            func.hashtextextended(f"{actor_id}:{action}", 0)
        )))
    cutoff=datetime.now(timezone.utc)-timedelta(seconds=window_seconds)
    used=await db.scalar(select(func.count()).select_from(RateLimitEvent).where(
        RateLimitEvent.actor_telegram_id==actor_id,RateLimitEvent.action==action,
        RateLimitEvent.created_at>=cutoff)) or 0
    if used>=maximum:
        raise HTTPException(429,"Too many requests. Please try again later.",
            headers={"Retry-After":str(window_seconds)})
    db.add(RateLimitEvent(actor_telegram_id=actor_id,action=action))

async def audit(db, actor, action, kind, object_id, details=None):
    db.add(AuditEvent(actor_telegram_id=actor, action=action, object_type=kind, object_id=str(object_id), details=details or {}))

async def delivery_event(db, incident_id, community_id, prefix):
    count = await db.scalar(select(func.count()).select_from(AlertDelivery).where(
        AlertDelivery.incident_id == incident_id, AlertDelivery.community_id == community_id,
        AlertDelivery.event_type.like(prefix + "%"))) or 0
    return prefix if count == 0 else f"{prefix}_{count + 1}"

class Submission(BaseModel):
    telegram_id: int | None = Field(default=None, gt=0)
    target_username: str | None = Field(default=None, min_length=5, max_length=32, pattern=r"^[A-Za-z][A-Za-z0-9_]{4,31}$")
    category: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]{1,63}$")
    description: str = Field(min_length=30, max_length=3000)
    acknowledgement: bool
    community_chat_id: int | None = None

class Review(BaseModel):
    decision: str = Field(pattern="^(approved|rejected|under_review)$")
    reason: str = Field(min_length=10, max_length=1500)
    public_summary: str | None = Field(default=None, min_length=20, max_length=300)

class Appeal(BaseModel):
    reason: str = Field(min_length=20, max_length=2000)

class RoleGrant(BaseModel):
    telegram_id: int = Field(gt=0)
    role: str = Field(pattern="^(network_admin|network_moderator|senior_moderator)$")

class CommunitySettings(BaseModel):
    network_enabled: bool | None = None
    alerts_enabled: bool | None = None
    observations_enabled: bool | None = None
    alert_categories: list[str] | None = Field(default=None, max_length=50)

class CommunityAdminChange(BaseModel):
    telegram_id: int = Field(gt=0, le=999999999999999)

class IncidentAssignmentCreate(BaseModel):
    telegram_id: int | None = Field(default=None, gt=0, le=999999999999999)
    reason: str | None = Field(default=None, max_length=500)

class Observation(BaseModel):
    chat_id: int
    title: str = Field(max_length=255)
    username: str | None = Field(default=None, max_length=64)
    user_id: int = Field(gt=0)
    user_username: str | None = Field(default=None, max_length=32)
    source: str = Field(default="telegram_update", max_length=32)

@app.get("/")
async def root():
    return {"service":"blacklist-network-api","status":"ok","health":"/health/ready"}

@app.get("/health")
async def health():
    return {"status":"ok","service":"blacklist-network-api","time":datetime.now(timezone.utc)}

@app.get("/health/ready")
async def readiness(db: AsyncSession = Depends(db_session)):
    try:
        await db.execute(text("SELECT 1"))
        return {"status": "ready", "database": "ok", "time": datetime.now(timezone.utc)}
    except Exception:
        raise HTTPException(503, "Database is not ready")

@app.get("/internal/metrics")
async def internal_metrics(x_internal_secret: str | None = Header(default=None),
                           db: AsyncSession = Depends(db_session)):
    check_internal(x_internal_secret)
    async def count(query):
        return int(await db.scalar(query) or 0)
    return {
        "communities_active": await count(select(func.count()).select_from(Community).where(Community.is_active.is_(True))),
        "incidents_approved": await count(select(func.count()).select_from(Incident).where(Incident.status == IncidentStatus.approved)),
        "incidents_pending": await count(select(func.count()).select_from(Incident).where(Incident.status.in_([IncidentStatus.pending, IncidentStatus.under_review]))),
        "deliveries_queued": await count(select(func.count()).select_from(AlertDelivery).where(AlertDelivery.state == "queued")),
        "deliveries_failed": await count(select(func.count()).select_from(AlertDelivery).where(AlertDelivery.state == "failed")),
        "evidence_files": await count(select(func.count()).select_from(EvidenceMetadata)),
        "privacy_requests_pending": await count(select(func.count()).select_from(PrivacyRequest).where(PrivacyRequest.status == "pending")),
    }

class CategoryCreate(BaseModel):
    code: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]{1,63}$")
    label: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=1000)
    requires_evidence: bool = True
    sort_order: int = Field(default=100, ge=0, le=10000)

class CategoryUpdate(BaseModel):
    label: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    requires_evidence: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=10000)
    is_active: bool | None = None

@app.get("/api/v1/categories")
async def list_categories(actor: Actor = Depends(current_actor), db: AsyncSession = Depends(db_session)):
    rows = (await db.scalars(select(CategoryDefinition).order_by(CategoryDefinition.sort_order, CategoryDefinition.label))).all()
    return [{"code":x.code,"label":x.label,"description":x.description,"is_active":x.is_active,
        "requires_evidence":x.requires_evidence,"sort_order":x.sort_order} for x in rows if x.is_active or actor.role=="super_admin"]

@app.post("/api/v1/categories", status_code=201)
async def create_category(payload: CategoryCreate, actor: Actor = Depends(current_actor), db: AsyncSession = Depends(db_session)):
    require_network_admin(actor)
    if await db.get(CategoryDefinition, payload.code):
        raise HTTPException(409,"Category code already exists")
    row = CategoryDefinition(code=payload.code,label=payload.label.strip(),description=payload.description.strip(),
        requires_evidence=payload.requires_evidence,sort_order=payload.sort_order,created_by_telegram_id=actor.telegram_id)
    db.add(row)
    await audit(db,actor.telegram_id,"category.created","category",payload.code,{"label":payload.label})
    await db.commit()
    return {"code":row.code,"label":row.label,"is_active":row.is_active}

@app.patch("/api/v1/categories/{code}")
async def update_category(code: str, payload: CategoryUpdate, actor: Actor = Depends(current_actor), db: AsyncSession = Depends(db_session)):
    require_network_admin(actor)
    row = await db.get(CategoryDefinition,code)
    if not row: raise HTTPException(404,"Category not found")
    changes = payload.model_dump(exclude_unset=True)
    for key,value in changes.items():
        if value is not None: setattr(row,key,value.strip() if isinstance(value,str) else value)
    await audit(db,actor.telegram_id,"category.updated","category",code,changes)
    await db.commit()
    return {"code":row.code,"label":row.label,"is_active":row.is_active}

@app.get("/api/v1/me")
async def me(actor: Actor = Depends(current_actor)):
    return {"telegram_id":actor.telegram_id,"username":actor.username,"first_name":actor.first_name,"role":actor.role}

@app.get("/api/v1/overview")
async def overview(actor: Actor = Depends(current_actor), db: AsyncSession = Depends(db_session)):
    communities = await db.scalar(select(func.count()).select_from(Community).where(Community.is_active.is_(True), Community.network_enabled.is_(True))) or 0
    approved_accounts = await db.scalar(select(func.count(func.distinct(Incident.telegram_user_id))).select_from(Incident).where(Incident.status == IncidentStatus.approved, Incident.telegram_user_id > 0)) or 0
    pending = await db.scalar(select(func.count()).select_from(Incident).where(Incident.status.in_([IncidentStatus.pending,IncidentStatus.under_review]))) or 0
    queued = await db.scalar(select(func.count()).select_from(AlertDelivery).where(AlertDelivery.state == "queued")) or 0
    return {"mode":"live","connected_communities":communities,"approved_accounts":approved_accounts,"approved_incidents":approved_accounts,"pending_reviews":pending,"queued_alerts":queued}

@app.get("/api/v1/my-communities")
async def my_communities(actor: Actor = Depends(current_actor), db: AsyncSession = Depends(db_session)):
    administered = select(CommunityAdmin.community_id).where(
        CommunityAdmin.telegram_user_id==actor.telegram_id,CommunityAdmin.is_active.is_(True))
    rows=(await db.scalars(select(Community).where(Community.is_active.is_(True),
        or_(Community.owner_telegram_id==actor.telegram_id,Community.id.in_(administered))))).all()
    result=[]
    for community in rows:
        is_owner=community.owner_telegram_id==actor.telegram_id or actor.role=="super_admin"
        admin_ids=[]
        if is_owner:
            admin_ids=(await db.scalars(select(CommunityAdmin.telegram_user_id).where(
                CommunityAdmin.community_id==community.id,CommunityAdmin.is_active.is_(True)))).all()
        result.append({"id":str(community.id),"chat_id":community.telegram_chat_id,
            "title":community.title,"username":community.username,
            "network_enabled":community.network_enabled,"alerts_enabled":community.alerts_enabled,
            "observations_enabled":community.observations_enabled,"alert_categories":community.alert_categories or [],
            "is_owner":is_owner,"admin_ids":list(admin_ids)})
    return result

@app.post("/api/v1/my-communities/{community_id}/admins", status_code=201)
async def add_community_admin(community_id:uuid.UUID,payload:CommunityAdminChange,
    actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    community=await db.scalar(select(Community).where(Community.id==community_id,Community.is_active.is_(True)).with_for_update())
    if not community: raise HTTPException(404,"Community not found")
    if community.owner_telegram_id!=actor.telegram_id and actor.role!="super_admin":
        raise HTTPException(403,"Only this community owner can manage local administrators")
    row=await db.scalar(select(CommunityAdmin).where(CommunityAdmin.community_id==community.id,
        CommunityAdmin.telegram_user_id==payload.telegram_id))
    if row and row.is_active: raise HTTPException(409,"This account is already a community administrator")
    if row: row.is_active=True
    else: db.add(CommunityAdmin(community_id=community.id,telegram_user_id=payload.telegram_id,is_active=True))
    await audit(db,actor.telegram_id,"community.admin_added","community",community.id,{"admin_telegram_id":payload.telegram_id})
    await db.commit()
    return {"added":True,"telegram_id":payload.telegram_id}

@app.delete("/api/v1/my-communities/{community_id}/admins/{telegram_id}")
async def remove_community_admin(community_id:uuid.UUID,telegram_id:int,
    actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    community=await db.scalar(select(Community).where(Community.id==community_id,Community.is_active.is_(True)).with_for_update())
    if not community: raise HTTPException(404,"Community not found")
    if community.owner_telegram_id!=actor.telegram_id and actor.role!="super_admin":
        raise HTTPException(403,"Only this community owner can manage local administrators")
    row=await db.scalar(select(CommunityAdmin).where(CommunityAdmin.community_id==community.id,
        CommunityAdmin.telegram_user_id==telegram_id,CommunityAdmin.is_active.is_(True)).with_for_update())
    if not row: raise HTTPException(404,"Active community administrator not found")
    active_count=await db.scalar(select(func.count()).select_from(CommunityAdmin).where(
        CommunityAdmin.community_id==community.id,CommunityAdmin.is_active.is_(True))) or 0
    if active_count<=1: raise HTTPException(409,"A community must retain at least one active administrator")
    row.is_active=False
    await audit(db,actor.telegram_id,"community.admin_removed","community",community.id,{"admin_telegram_id":telegram_id})
    await db.commit()
    return {"removed":True,"telegram_id":telegram_id}

@app.get("/api/v1/my-communities/deliveries")
async def my_community_deliveries(limit:int=Query(100,ge=1,le=250),
    actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    if actor.role=="super_admin":
        community_ids=(await db.scalars(select(Community.id).where(Community.is_active.is_(True)))).all()
    else:
        community_ids=(await db.scalars(select(Community.id).where(
            Community.owner_telegram_id==actor.telegram_id,Community.is_active.is_(True)))).all()
    if not community_ids:return []
    rows=(await db.execute(select(AlertDelivery,Community,Incident).join(
        Community,Community.id==AlertDelivery.community_id).join(
        Incident,Incident.id==AlertDelivery.incident_id).where(
        AlertDelivery.community_id.in_(community_ids)).order_by(
        AlertDelivery.created_at.desc()).limit(limit))).all()
    return [{"id":str(delivery.id),"community_id":str(community.id),"community_title":community.title,
        "incident_reference":incident.public_ref,"event_type":delivery.event_type,"state":delivery.state,
        "attempts":delivery.attempts,"last_error":delivery.last_error,"created_at":delivery.created_at,
        "delivered_at":delivery.delivered_at} for delivery,community,incident in rows]


@app.post("/api/v1/my-communities/{community_id}/deliveries/{delivery_id}/retry")
async def retry_community_delivery(community_id:uuid.UUID,delivery_id:uuid.UUID,
    actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    community=await db.scalar(select(Community).where(Community.id==community_id,Community.is_active.is_(True)).with_for_update())
    if not community:raise HTTPException(404,"Community not found")
    if community.owner_telegram_id!=actor.telegram_id and actor.role!="super_admin":
        raise HTTPException(403,"Only this community owner can retry deliveries")
    row=await db.scalar(select(AlertDelivery).where(AlertDelivery.id==delivery_id,
        AlertDelivery.community_id==community.id).with_for_update())
    if not row:raise HTTPException(404,"Delivery record not found")
    if row.state!="failed":raise HTTPException(409,"Only failed deliveries can be retried")
    incident=await db.scalar(select(Incident).where(Incident.id==row.incident_id).with_for_update())
    if not incident:raise HTTPException(404,"Incident not found")
    from .delivery_policy import should_cancel_delivery
    if should_cancel_delivery(row.event_type,community,incident):
        raise HTTPException(409,"Incident status or community preferences no longer allow this notification to be retried")
    await enforce_rate_limit(db,actor.telegram_id,"community_delivery_retry",10,3600)
    # A manual retry starts a fresh retry budget. Correction notices remain
    # deliverable even when local network alerts have since been disabled.
    row.state="queued";row.attempts=0;row.locked_at=None;row.last_error=None
    row.telegram_message_id=None;row.delivered_at=None
    await audit(db,actor.telegram_id,"community.delivery_retried","alert_delivery",row.id,
        {"community_id":str(community.id),"incident_reference":incident.public_ref})
    await db.commit()
    return {"queued":True,"delivery_id":str(row.id)}


@app.get("/api/v1/my-communities/overview")
async def my_communities_overview(actor: Actor = Depends(current_actor), db: AsyncSession = Depends(db_session)):
    """Return aggregate-only analytics for communities the actor administers."""
    administered=select(CommunityAdmin.community_id).where(
        CommunityAdmin.telegram_user_id==actor.telegram_id,CommunityAdmin.is_active.is_(True))
    rows=(await db.scalars(select(Community).where(Community.is_active.is_(True),
        or_(Community.owner_telegram_id==actor.telegram_id,Community.id.in_(administered))))).all()
    result=[]
    for community in rows:
        confirmed_scammer_accounts=await db.scalar(
            select(func.count(func.distinct(CommunityAccountObservation.telegram_user_id)))
            .select_from(CommunityAccountObservation)
            .join(Incident,Incident.telegram_user_id==CommunityAccountObservation.telegram_user_id)
            .where(CommunityAccountObservation.community_id==community.id,
                Incident.status==IncidentStatus.approved)
        ) or 0
        result.append({"id":str(community.id),
            "confirmed_scammer_accounts":confirmed_scammer_accounts})
    return result


@app.post("/api/v1/my-communities/{community_id}/settings")
async def update_community_settings(community_id:uuid.UUID,payload:CommunitySettings,
    actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    community=await db.scalar(select(Community).where(Community.id==community_id,Community.is_active.is_(True)))
    if not community: raise HTTPException(404,"Community not found")
    admin=await db.scalar(select(CommunityAdmin).where(CommunityAdmin.community_id==community.id,
        CommunityAdmin.telegram_user_id==actor.telegram_id,CommunityAdmin.is_active.is_(True)))
    is_owner=community.owner_telegram_id==actor.telegram_id
    changes=payload.model_dump(exclude_unset=True)
    if not may_update_community_settings(actor.role,is_owner,bool(admin),set(changes)):
        raise HTTPException(403,"Community owners manage local settings; community administrators may only enable or disable alerts")
    if "alert_categories" in changes:
        codes=changes["alert_categories"]
        if not isinstance(codes,list) or len(codes)!=len(set(codes)) or any(not isinstance(code,str) for code in codes):
            raise HTTPException(422,"Alert categories must be a unique list")
        active_codes=set((await db.scalars(select(CategoryDefinition.code).where(CategoryDefinition.is_active.is_(True)))).all())
        if not set(codes).issubset(active_codes):
            raise HTTPException(422,"One or more alert categories are unavailable")
    if "network_enabled" in changes and actor.role!="super_admin":
        raise HTTPException(403,"Only the network owner can approve community connection")
    if any(value is None for value in changes.values()):
        raise HTTPException(422,"Community settings cannot be null")
    for key,value in changes.items(): setattr(community,key,value)
    await audit(db,actor.telegram_id,"community.settings_updated","community",community.id,changes)
    await db.commit()
    return {"updated":True,"community_id":str(community.id),"settings":{
        "network_enabled":community.network_enabled,"alerts_enabled":community.alerts_enabled,
        "observations_enabled":community.observations_enabled,
        "alert_categories":community.alert_categories or []}}

@app.post("/api/v1/my-communities/{community_id}/disconnect")
async def disconnect_community(community_id:uuid.UUID,actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_superadmin(actor)
    community=await db.scalar(select(Community).where(Community.id==community_id,Community.is_active.is_(True)))
    if not community: raise HTTPException(404,"Community not found")
    community.network_enabled=False
    await audit(db,actor.telegram_id,"community.disconnected","community",community.id)
    await db.commit()
    return {"disconnected":True,"community_id":str(community.id)}


@app.get("/api/v1/network/communities")
async def network_communities(actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_network_admin(actor)
    community_query=select(Community).where(Community.is_active.is_(True))
    if actor.role!="super_admin":
        community_query=community_query.where(Community.network_enabled.is_(True))
    rows=(await db.scalars(community_query.order_by(Community.created_at.desc()).limit(250))).all()
    result=[]
    for community in rows:
        admins=(await db.scalars(select(CommunityAdmin.telegram_user_id).where(
            CommunityAdmin.community_id==community.id,CommunityAdmin.is_active.is_(True)).order_by(
            CommunityAdmin.telegram_user_id.asc()))).all()
        observed=await db.scalar(select(func.count()).select_from(CommunityAccountObservation).where(
            CommunityAccountObservation.community_id==community.id)) or 0
        result.append({"id":str(community.id),"chat_id":community.telegram_chat_id,"title":community.title,
            "username":community.username,"network_enabled":community.network_enabled,
            "alerts_enabled":community.alerts_enabled,"observations_enabled":community.observations_enabled,
            "alert_categories":community.alert_categories or [],
            "admin_ids":admins,"observed_accounts":observed,"created_at":community.created_at})
    return result


@app.post("/api/v1/network/communities/{community_id}/settings")
async def update_network_community(community_id:uuid.UUID,payload:CommunitySettings,
    actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_network_admin(actor)
    community=await db.scalar(select(Community).where(Community.id==community_id,Community.is_active.is_(True)).with_for_update())
    if not community:raise HTTPException(404,"Community not found")
    changes=payload.model_dump(exclude_unset=True)
    if not changes or any(value is None for value in changes.values()):
        raise HTTPException(422,"At least one non-null community setting is required")
    if not may_update_network_community_settings(actor.role,community.network_enabled,set(changes)):
        raise HTTPException(403,"Only a super administrator can approve or change network participation for a community")
    if "alert_categories" in changes:
        codes=changes["alert_categories"]
        if len(codes)!=len(set(codes)):
            raise HTTPException(422,"Alert categories must be unique")
        active_codes=set((await db.scalars(select(CategoryDefinition.code).where(CategoryDefinition.is_active.is_(True)))).all())
        if not set(codes).issubset(active_codes):
            raise HTTPException(422,"One or more alert categories are unavailable")
    before={key:getattr(community,key) for key in changes}
    for key,value in changes.items():setattr(community,key,value)
    await audit(db,actor.telegram_id,"network.community_settings_updated","community",community.id,
        {"before":before,"after":changes})
    await db.commit()
    return {"updated":True,"community_id":str(community.id),"settings":{
        "network_enabled":community.network_enabled,"alerts_enabled":community.alerts_enabled,
        "observations_enabled":community.observations_enabled,"alert_categories":community.alert_categories or []}}


@app.get("/api/v1/network/communities/pending")
async def pending_communities(actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_superadmin(actor)
    rows=(await db.execute(select(Community).where(Community.is_active.is_(True),Community.network_enabled.is_(False),
        select(CommunityAdmin.id).where(CommunityAdmin.community_id==Community.id,CommunityAdmin.is_active.is_(True)).exists()
    ).order_by(Community.created_at.asc()))).scalars().all()
    result=[]
    for community in rows:
        admins=(await db.scalars(select(CommunityAdmin.telegram_user_id).where(
            CommunityAdmin.community_id==community.id,CommunityAdmin.is_active.is_(True)))).all()
        result.append({"id":str(community.id),"chat_id":community.telegram_chat_id,"title":community.title,
            "username":community.username,"admin_ids":admins,"created_at":community.created_at})
    return result

@app.post("/api/v1/network/communities/{community_id}/approve")
async def approve_community(community_id:uuid.UUID,actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_superadmin(actor)
    community=await db.scalar(select(Community).where(Community.id==community_id).with_for_update())
    if not community or not community.is_active: raise HTTPException(404,"Community request not found")
    if community.network_enabled: return {"approved":True,"already_approved":True}
    community.network_enabled=True
    community.alerts_enabled=True
    community.observations_enabled=True
    await audit(db,actor.telegram_id,"community.network_approved","community",community.id,{"chat_id":community.telegram_chat_id})
    await db.commit()
    return {"approved":True,"community_id":str(community.id)}

@app.post("/api/v1/network/communities/{community_id}/reject")
async def reject_community(community_id:uuid.UUID,actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_superadmin(actor)
    community=await db.scalar(select(Community).where(Community.id==community_id).with_for_update())
    if not community or not community.is_active: raise HTTPException(404,"Community request not found")
    community.is_active=False
    community.network_enabled=False
    admins=(await db.scalars(select(CommunityAdmin).where(CommunityAdmin.community_id==community.id))).all()
    for admin in admins: admin.is_active=False
    await audit(db,actor.telegram_id,"community.network_rejected","community",community.id,{"chat_id":community.telegram_chat_id})
    await db.commit()
    return {"rejected":True,"community_id":str(community.id)}

@app.get("/api/v1/network/roles")
async def network_roles(actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_superadmin(actor)
    rows=(await db.scalars(select(NetworkRoleAssignment).order_by(NetworkRoleAssignment.created_at.desc()))).all()
    return [{"telegram_id":x.telegram_user_id,"role":x.role,"granted_by":x.granted_by_telegram_id,
        "created_at":x.created_at} for x in rows]

@app.post("/api/v1/network/roles",status_code=201)
async def grant_network_role(payload:RoleGrant,actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_superadmin(actor)
    if payload.telegram_id==actor.telegram_id: raise HTTPException(400,"You cannot change your own role")
    row=await db.scalar(select(NetworkRoleAssignment).where(NetworkRoleAssignment.telegram_user_id==payload.telegram_id))
    previous=row.role if row else None
    if row: row.role=payload.role; row.granted_by_telegram_id=actor.telegram_id
    else: db.add(NetworkRoleAssignment(telegram_user_id=payload.telegram_id,role=payload.role,
        granted_by_telegram_id=actor.telegram_id))
    await audit(db,actor.telegram_id,"network.role_granted","telegram_user",payload.telegram_id,
        {"previous_role":previous,"role":payload.role})
    await db.commit()
    return {"telegram_id":payload.telegram_id,"role":payload.role}

@app.delete("/api/v1/network/roles/{telegram_id}")
async def revoke_network_role(telegram_id:int,actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_superadmin(actor)
    row=await db.scalar(select(NetworkRoleAssignment).where(NetworkRoleAssignment.telegram_user_id==telegram_id))
    if not row: raise HTTPException(404,"Role assignment not found")
    role=row.role
    await db.delete(row)
    await audit(db,actor.telegram_id,"network.role_revoked","telegram_user",telegram_id,{"role":role})
    await db.commit()
    return {"revoked":True,"telegram_id":telegram_id}

@app.post("/api/v1/submissions",status_code=201)
async def submit(payload: Submission, actor: Actor=Depends(current_actor), db: AsyncSession=Depends(db_session)):
    if not payload.acknowledgement: raise HTTPException(400,"Accuracy and evidence acknowledgement is required")
    category_row = await db.get(CategoryDefinition, payload.category)
    if not category_row or not category_row.is_active:
        raise HTTPException(422,"Selected category is unavailable")
    if bool(payload.telegram_id) == bool(payload.target_username):
        raise HTTPException(422,"Provide exactly one of Telegram ID or username")
    target_id = payload.telegram_id
    if payload.target_username:
        alias = await db.scalar(select(AccountAlias).where(AccountAlias.username == payload.target_username.lower()).order_by(AccountAlias.last_seen_at.desc()).limit(1))
        # Telegram does not expose a public username-to-user-ID resolver for arbitrary
        # personal accounts. Accept the report immediately and keep it pending with
        # an unresolved sentinel; moderators must resolve the identity before approval.
        target_id = alias.telegram_user_id if alias else 0
    # Any authenticated user may submit an incident. Community administration
    # controls community membership and alert preferences, not report intake.
    community=None
    await enforce_rate_limit(db,actor.telegram_id,"incident_submit",3,86400)
    duplicate=await db.scalar(select(Incident).where(
        Incident.submitted_by_telegram_id==actor.telegram_id,
        Incident.telegram_user_id==target_id,
        Incident.category==payload.category,
        func.lower(func.trim(Incident.description))==payload.description.strip().lower(),
        Incident.status.in_([IncidentStatus.pending,IncidentStatus.under_review,IncidentStatus.approved]),
        Incident.created_at>=datetime.now(timezone.utc)-timedelta(days=30)
    ).order_by(Incident.created_at.desc()).limit(1))
    if duplicate:
        raise HTTPException(409,f"An identical report already exists: {duplicate.public_ref}")
    incident=Incident(public_ref="BN-"+secrets.token_hex(5).upper(),telegram_user_id=target_id,
        target_username=payload.target_username.lower() if payload.target_username else None,category=payload.category,description=payload.description,submitted_by_telegram_id=actor.telegram_id,
        submitted_from_community_id=None,status=IncidentStatus.pending)
    db.add(incident); await db.flush()
    await audit(db,actor.telegram_id,"incident.submitted","incident",incident.id,{"community_id":str(community.id) if community else None})
    await db.commit()
    return {"reference":incident.public_ref,"status":incident.status.value}

@app.get("/api/v1/my-submissions")
async def my_submissions(limit:int=Query(50,ge=1,le=100),actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    rows=(await db.scalars(select(Incident).where(Incident.submitted_by_telegram_id==actor.telegram_id)
        .order_by(Incident.created_at.desc()).limit(limit))).all()
    result=[]
    for x in rows:
        evidence_count=await db.scalar(select(func.count()).select_from(EvidenceMetadata).where(EvidenceMetadata.incident_id==x.id)) or 0
        result.append({"reference":x.public_ref,"telegram_id":x.telegram_user_id,"category":x.category,
            "status":x.status.value,"description":x.description,"evidence_count":evidence_count,"created_at":x.created_at})
    return result

@app.get("/api/v1/my-account/incidents")
async def my_account_incidents(actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    """Let an authenticated account see incident status without exposing reporter or private case data."""
    rows=(await db.scalars(select(Incident).where(Incident.telegram_user_id==actor.telegram_id)
        .order_by(Incident.created_at.desc()).limit(100))).all()
    return [{"reference":x.public_ref,"category":x.category,"status":x.status.value,
        "summary":x.public_summary if x.status==IncidentStatus.approved else None,
        "created_at":x.created_at} for x in rows]


@app.get("/api/v1/moderation/overview")
async def moderation_overview(actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_network_moderator(actor)
    pending=await db.scalar(select(func.count()).select_from(Incident).where(Incident.status==IncidentStatus.pending)) or 0
    under_review=await db.scalar(select(func.count()).select_from(Incident).where(Incident.status==IncidentStatus.under_review)) or 0
    disputed=await db.scalar(select(func.count()).select_from(Incident).where(Incident.status==IncidentStatus.disputed)) or 0
    my_decisions=await db.scalar(select(func.count()).select_from(ReviewDecision).where(
        ReviewDecision.moderator_telegram_id==actor.telegram_id)) or 0
    my_approvals=await db.scalar(select(func.count()).select_from(ReviewDecision).where(
        ReviewDecision.moderator_telegram_id==actor.telegram_id,ReviewDecision.new_status==IncidentStatus.approved)) or 0
    my_rejections=await db.scalar(select(func.count()).select_from(ReviewDecision).where(
        ReviewDecision.moderator_telegram_id==actor.telegram_id,ReviewDecision.new_status==IncidentStatus.rejected)) or 0
    privacy_pending=await db.scalar(select(func.count()).select_from(PrivacyRequest).where(
        PrivacyRequest.status=="pending")) or 0
    my_assigned=await db.scalar(select(func.count()).select_from(IncidentAssignment).where(
        IncidentAssignment.assigned_to_telegram_id==actor.telegram_id,IncidentAssignment.is_active.is_(True))) or 0
    unassigned=await db.scalar(select(func.count()).select_from(Incident).where(
        Incident.status.in_([IncidentStatus.pending,IncidentStatus.under_review,IncidentStatus.disputed]),
        ~Incident.id.in_(select(IncidentAssignment.incident_id).where(IncidentAssignment.is_active.is_(True))))) or 0
    return {"pending":pending,"under_review":under_review,"disputed":disputed,
        "my_decisions":my_decisions,"my_approvals":my_approvals,"my_rejections":my_rejections,
        "my_assigned":my_assigned,"unassigned":unassigned,"privacy_requests_pending":privacy_pending}


@app.get("/api/v1/incidents")
async def list_incidents(status: IncidentStatus|None=None,limit:int=Query(50,ge=1,le=100),
                         offset:int=Query(0,ge=0,le=100000),
                         actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_network_moderator(actor)
    q=select(Incident).order_by(Incident.created_at.desc(),Incident.id.desc())
    if actor.role=="network_moderator":
        assigned_elsewhere=select(IncidentAssignment.incident_id).where(
            IncidentAssignment.is_active.is_(True),
            IncidentAssignment.assigned_to_telegram_id!=actor.telegram_id)
        q=q.where(~Incident.id.in_(assigned_elsewhere))
    if status: q=q.where(Incident.status==status)
    q=q.limit(limit).offset(offset)
    rows=(await db.scalars(q)).all()
    assignment_map={}
    appeal_reason_map={}
    if rows:
        incident_ids=[x.id for x in rows]
        active_assignments=(await db.scalars(select(IncidentAssignment).where(
            IncidentAssignment.incident_id.in_(incident_ids),IncidentAssignment.is_active.is_(True)))).all()
        assignment_map={str(item.incident_id):item.assigned_to_telegram_id for item in active_assignments}
        appeal_events=(await db.scalars(select(AuditEvent).where(
            AuditEvent.action=="incident.appealed",
            AuditEvent.object_type=="incident",
            AuditEvent.object_id.in_([str(item) for item in incident_ids])
        ).order_by(AuditEvent.created_at.desc()))).all()
        for event in appeal_events:
            appeal_reason_map.setdefault(event.object_id,(event.details or {}).get("appeal_reason"))
    return [{"reference":x.public_ref,"telegram_id":x.telegram_user_id,"target_username":x.target_username,"category":x.category,
        "status":x.status.value,"description":x.description,"created_at":x.created_at,
        "assigned_to_telegram_id":assignment_map.get(str(x.id)),
        "appeal_reason":appeal_reason_map.get(str(x.id)) if x.status==IncidentStatus.disputed else None} for x in rows]

@app.get("/api/v1/lookup")
async def lookup_identifier(identifier: str = Query(..., min_length=4, max_length=64), actor:Actor=Depends(current_actor), db:AsyncSession=Depends(db_session)):
    value = identifier.strip().lstrip("@").lower()
    await enforce_rate_limit(db,actor.telegram_id,"account_lookup",20,60)
    if value.isdigit():
        if not 4 <= len(value) <= 15: raise HTTPException(422,"Invalid Telegram ID")
        telegram_id = int(value)
        alias_seen = None
    else:
        if not re.fullmatch(r"[a-z][a-z0-9_]{4,31}", value): raise HTTPException(422,"Invalid Telegram username")
        alias = await db.scalar(select(AccountAlias).where(AccountAlias.username==value).order_by(AccountAlias.last_seen_at.desc()).limit(1))
        if not alias:
            await audit(db,actor.telegram_id,"account.lookup_unresolved","telegram_username",value,{"reason":"not_observed"}); await db.commit()
            return {"telegram_id":None,"username":value,"matches":[],"resolved":False,"notice":"Username пока не встречался в подключённых сообществах. Для точной проверки используйте Telegram ID или дождитесь наблюдения бота."}
        telegram_id = alias.telegram_user_id
        alias_seen = alias.last_seen_at
    rows=(await db.scalars(select(Incident).where(Incident.telegram_user_id==telegram_id,
        Incident.status == IncidentStatus.approved).order_by(Incident.created_at.desc()))).all()
    await audit(db,actor.telegram_id,"account.lookup","telegram_account",telegram_id,{"matches":len(rows),"lookup_username":value if not value.isdigit() else None})
    await db.commit()
    return {"telegram_id":telegram_id,"username":None if value.isdigit() else value,"resolved":True,"alias_last_seen_at":alias_seen,"matches":[{"reference":x.public_ref,"category":x.category,"summary":x.public_summary,"status":x.status.value,"created_at":x.created_at} for x in rows],"notice":"Проверка выполнена по Telegram ID. Username — изменяемый псевдоним; связь основана на последнем наблюдении бота."}

@app.get("/api/v1/incidents/{telegram_id}")
async def lookup(telegram_id:int,actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    await enforce_rate_limit(db,actor.telegram_id,"account_lookup",20,60)
    rows=(await db.scalars(select(Incident).where(Incident.telegram_user_id==telegram_id,
        Incident.status == IncidentStatus.approved).order_by(Incident.created_at.desc()))).all()
    await audit(db,actor.telegram_id,"account.lookup","telegram_account",telegram_id,{"matches":len(rows)})
    await db.commit()
    return {"telegram_id":telegram_id,"matches":[{"reference":x.public_ref,"category":x.category,
        "summary":x.public_summary,"status":x.status.value,"created_at":x.created_at} for x in rows],
        "notice":"No match is not a safety guarantee. Telegram ID identifies an account, not a verified person."}

@app.get("/api/v1/incidents/{reference}/assignments")
async def incident_assignments(reference:str,actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_network_moderator(actor)
    incident=await db.scalar(select(Incident).where(Incident.public_ref==reference))
    if not incident:raise HTTPException(404,"Incident not found")
    active_assignee=await db.scalar(select(IncidentAssignment.assigned_to_telegram_id).where(
        IncidentAssignment.incident_id==incident.id,IncidentAssignment.is_active.is_(True)
    ).order_by(IncidentAssignment.created_at.desc()).limit(1))
    if not may_access_assigned_incident(actor.role,actor.telegram_id,active_assignee):
        raise HTTPException(403,"This incident is assigned to another moderator")
    rows=(await db.scalars(select(IncidentAssignment).where(
        IncidentAssignment.incident_id==incident.id).order_by(
        IncidentAssignment.created_at.desc()))).all()
    return [{"assigned_to_telegram_id":row.assigned_to_telegram_id,
        "assigned_by_telegram_id":row.assigned_by_telegram_id,"is_active":row.is_active,
        "reason":row.reason,"created_at":row.created_at} for row in rows]


@app.post("/api/v1/incidents/{reference}/assign")
async def assign_incident(reference:str,payload:IncidentAssignmentCreate,
    actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_network_moderator(actor)
    incident=await db.scalar(select(Incident).where(Incident.public_ref==reference).with_for_update())
    if not incident:raise HTTPException(404,"Incident not found")
    if incident.status not in {IncidentStatus.pending,IncidentStatus.under_review,IncidentStatus.disputed}:
        raise HTTPException(409,"Only open or disputed incidents can be assigned")
    target_id=payload.telegram_id or actor.telegram_id
    if target_id in {incident.submitted_by_telegram_id,incident.telegram_user_id}:
        raise HTTPException(409,"A report submitter or reported account cannot be assigned to review this incident")
    if target_id!=actor.telegram_id and actor.role not in {"network_admin","senior_moderator","super_admin"}:
        raise HTTPException(403,"Only senior moderators or network admins can assign cases to other reviewers")
    staff_ids=settings.ids(settings.superadmin_ids)|settings.ids(settings.senior_moderator_ids)|settings.ids(settings.network_moderator_ids)
    target_assignment=await db.scalar(select(NetworkRoleAssignment).where(NetworkRoleAssignment.telegram_user_id==target_id))
    if target_id not in staff_ids and (not target_assignment or target_assignment.role not in {"network_admin","network_moderator","senior_moderator"}):
        raise HTTPException(404,"The selected Telegram account is not an active network moderator")
    active=(await db.scalars(select(IncidentAssignment).where(
        IncidentAssignment.incident_id==incident.id,IncidentAssignment.is_active.is_(True)).with_for_update())).all()
    if any(row.assigned_to_telegram_id==target_id for row in active):
        return {"assigned":True,"already_assigned":True,"telegram_id":target_id}
    if active and actor.role not in {"network_admin","senior_moderator","super_admin"}:
        raise HTTPException(409,"This case is already assigned to another moderator; only a senior reviewer can reassign it")
    previous=[row.assigned_to_telegram_id for row in active]
    for row in active:row.is_active=False
    db.add(IncidentAssignment(incident_id=incident.id,assigned_to_telegram_id=target_id,
        assigned_by_telegram_id=actor.telegram_id,is_active=True,reason=payload.reason.strip() if payload.reason else None))
    await audit(db,actor.telegram_id,"incident.assigned","incident",incident.id,
        {"previous_assignees":previous,"assigned_to":target_id,"reason":payload.reason})
    await db.commit()
    return {"assigned":True,"telegram_id":target_id}


@app.post("/api/v1/incidents/{reference}/unassign")
async def unassign_incident(reference:str,actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_network_moderator(actor)
    incident=await db.scalar(select(Incident).where(Incident.public_ref==reference).with_for_update())
    if not incident:raise HTTPException(404,"Incident not found")
    row=await db.scalar(select(IncidentAssignment).where(
        IncidentAssignment.incident_id==incident.id,IncidentAssignment.is_active.is_(True)).with_for_update())
    if not row:raise HTTPException(404,"Incident has no active assignment")
    if row.assigned_to_telegram_id!=actor.telegram_id and actor.role not in {"network_admin","senior_moderator","super_admin"}:
        raise HTTPException(403,"Only the assigned moderator or a senior reviewer can unassign this case")
    row.is_active=False
    await audit(db,actor.telegram_id,"incident.unassigned","incident",incident.id,
        {"previous_assignee":row.assigned_to_telegram_id})
    await db.commit()
    return {"unassigned":True}


@app.get("/api/v1/incidents/{reference}/details")
async def details(reference:str,actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_network_moderator(actor)
    x=await db.scalar(select(Incident).where(Incident.public_ref==reference))
    if not x: raise HTTPException(404,"Incident not found")
    active_assignee=await db.scalar(select(IncidentAssignment.assigned_to_telegram_id).where(
        IncidentAssignment.incident_id==x.id,IncidentAssignment.is_active.is_(True)
    ).order_by(IncidentAssignment.created_at.desc()).limit(1))
    if not may_access_assigned_incident(actor.role,actor.telegram_id,active_assignee):
        raise HTTPException(403,"This incident is assigned to another moderator")
    ev=(await db.scalars(select(EvidenceMetadata).where(EvidenceMetadata.incident_id==x.id).order_by(EvidenceMetadata.created_at.asc()))).all()
    decisions=(await db.scalars(select(ReviewDecision).where(ReviewDecision.incident_id==x.id).order_by(ReviewDecision.created_at.asc(),ReviewDecision.id.asc()))).all()
    delivery_rows=(await db.execute(select(AlertDelivery,Community).join(Community,Community.id==AlertDelivery.community_id)
        .where(AlertDelivery.incident_id==x.id)
        .order_by(AlertDelivery.created_at.desc(),AlertDelivery.id.desc()).limit(100))).all()
    delivery_total=await db.scalar(select(func.count()).select_from(AlertDelivery).where(AlertDelivery.incident_id==x.id)) or 0
    assignments=(await db.scalars(select(IncidentAssignment).where(
        IncidentAssignment.incident_id==x.id).order_by(IncidentAssignment.created_at.desc()))).all()
    return {"reference":x.public_ref,"telegram_id":x.telegram_user_id,"target_username":x.target_username,"category":x.category,"status":x.status.value,
        "description":x.description,"public_summary":x.public_summary,
        "evidence":[{"id":str(e.id),"media_type":e.media_type,"sha256":e.sha256,"created_at":e.created_at} for e in ev],
        "review_history":[{"moderator_telegram_id":d.moderator_telegram_id,"previous_status":d.previous_status.value,
            "new_status":d.new_status.value,"reason":d.reason,"created_at":d.created_at} for d in decisions],
        "delivery_history":[{"id":str(d.id),"community_title":community.title,"community_username":community.username,
            "event_type":d.event_type,"state":d.state,"attempts":d.attempts,"last_error":d.last_error,
            "telegram_message_id":d.telegram_message_id,"created_at":d.created_at,"delivered_at":d.delivered_at}
            for d,community in delivery_rows],
        "delivery_history_total":delivery_total,
        "assignments":[{"assigned_to_telegram_id":row.assigned_to_telegram_id,
            "assigned_by_telegram_id":row.assigned_by_telegram_id,"is_active":row.is_active,
            "reason":row.reason,"created_at":row.created_at} for row in assignments]}

@app.post("/api/v1/incidents/{reference}/review")
async def review(reference:str,payload:Review,actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_network_moderator(actor)
    x=await db.scalar(select(Incident).where(Incident.public_ref==reference).with_for_update())
    if not x: raise HTTPException(404,"Incident not found")
    if x.status in {IncidentStatus.revoked,IncidentStatus.approved,IncidentStatus.disputed}: raise HTTPException(409,"Use the dispute/revocation workflow for this record")
    new=IncidentStatus(payload.decision)
    if not may_review_incident(x.submitted_by_telegram_id, actor.telegram_id) or x.telegram_user_id==actor.telegram_id:
        raise HTTPException(403,"Submitters and reported account holders cannot review their own incidents")
    active_assignment=await db.scalar(select(IncidentAssignment).where(
        IncidentAssignment.incident_id==x.id,IncidentAssignment.is_active.is_(True)))
    if active_assignment and active_assignment.assigned_to_telegram_id!=actor.telegram_id and actor.role not in {"network_admin","senior_moderator","super_admin"}:
        raise HTTPException(403,"This case is assigned to another moderator")
    if new==IncidentStatus.approved:
        if x.telegram_user_id <= 0:
            raise HTTPException(409,"Resolve the reported username to a numeric Telegram ID before approval")
        n=await db.scalar(select(func.count()).select_from(EvidenceMetadata).where(EvidenceMetadata.incident_id==x.id)) or 0
        category_config=await db.get(CategoryDefinition,x.category)
        if category_config and category_config.requires_evidence and n<1:
            raise HTTPException(409,"Evidence is required for this category before approval")
        if not payload.public_summary: raise HTTPException(422,"Neutral public summary is required")
        x.public_summary=payload.public_summary.strip()
    old=x.status; x.status=new
    db.add(ReviewDecision(incident_id=x.id,moderator_telegram_id=actor.telegram_id,previous_status=old,new_status=new,reason=payload.reason))
    await audit(db,actor.telegram_id,"incident.reviewed","incident",x.id,{"from":old.value,"to":new.value})
    active_assignments=(await db.scalars(select(IncidentAssignment).where(
        IncidentAssignment.incident_id==x.id,IncidentAssignment.is_active.is_(True)).with_for_update())).all()
    for assignment in active_assignments:assignment.is_active=False
    if new==IncidentStatus.approved:
        ids=(await db.scalars(select(CommunityAccountObservation.community_id).where(
            CommunityAccountObservation.telegram_user_id==x.telegram_user_id).distinct())).all()
        for cid in ids:
            community=await db.get(Community,cid)
            if community and community.alert_categories and x.category not in community.alert_categories:continue
            if community and community.network_enabled and community.alerts_enabled:
                db.add(AlertDelivery(incident_id=x.id,community_id=cid,event_type=await delivery_event(db,x.id,cid,"approved"),state="queued",telegram_user_id_snapshot=x.telegram_user_id))
    await db.commit()
    return {"reference":reference,"status":new.value}

@app.post("/api/v1/incidents/{reference}/appeal")
async def appeal(reference:str,payload:Appeal,actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    x=await db.scalar(select(Incident).where(Incident.public_ref==reference).with_for_update())
    if not x: raise HTTPException(404,"Incident not found")
    # An appeal is a personal remedy: only the Telegram account named in
    # the incident may challenge it. Moderators resolve appeals; they do not
    # submit them on behalf of reported users.
    if not may_submit_appeal(x.telegram_user_id, actor.telegram_id):
        raise HTTPException(403,"Only the reported account holder can appeal this record")
    if x.status != IncidentStatus.approved:
        raise HTTPException(409,"Only confirmed incidents can be appealed")
    if actor.telegram_id == x.telegram_user_id:
        proof_count = await db.scalar(select(func.count()).select_from(EvidenceMetadata).where(
            EvidenceMetadata.incident_id == x.id,
            EvidenceMetadata.uploaded_by_telegram_id == actor.telegram_id
        )) or 0
        if proof_count < 1:
            raise HTTPException(409,"Attach evidence before submitting an appeal")
    await enforce_rate_limit(db,actor.telegram_id,"incident_appeal",2,86400)
    # The appellant is not a moderator. Keep the state transition and appeal
    # text in the incident/audit trail, not in the moderator decision ledger.
    x.status=IncidentStatus.disputed
    recipients=(await db.scalars(select(AlertDelivery.community_id).where(AlertDelivery.incident_id==x.id,
        AlertDelivery.state=="delivered").distinct())).all()
    for cid in recipients: db.add(AlertDelivery(incident_id=x.id,community_id=cid,event_type=await delivery_event(db,x.id,cid,"disputed"),state="queued",telegram_user_id_snapshot=x.telegram_user_id))
    active_assignments=(await db.scalars(select(IncidentAssignment).where(
        IncidentAssignment.incident_id==x.id,IncidentAssignment.is_active.is_(True)).with_for_update())).all()
    for assignment in active_assignments:assignment.is_active=False
    await audit(db,actor.telegram_id,"incident.appealed","incident",x.id,{"appeal_reason":payload.reason.strip()})
    await db.commit()
    return {"reference":reference,"status":"disputed","corrections_queued":len(recipients)}

@app.post("/api/v1/incidents/{reference}/resolve-dispute")
async def resolve_dispute(reference:str,decision:str=Query(...,pattern="^(upheld|overturned)$"),
    reason:str=Query(...,min_length=10,max_length=1500),actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_network_moderator(actor)
    x=await db.scalar(select(Incident).where(Incident.public_ref==reference).with_for_update())
    if not x: raise HTTPException(404,"Incident not found")
    if not may_review_incident(x.submitted_by_telegram_id, actor.telegram_id) or x.telegram_user_id==actor.telegram_id:
        raise HTTPException(403,"Submitters and reported account holders cannot resolve disputes on their own incidents")
    active_assignment=await db.scalar(select(IncidentAssignment).where(
        IncidentAssignment.incident_id==x.id,IncidentAssignment.is_active.is_(True)))
    if active_assignment and active_assignment.assigned_to_telegram_id!=actor.telegram_id and actor.role not in {"network_admin","senior_moderator","super_admin"}:
        raise HTTPException(403,"This case is assigned to another moderator")
    if x.status!=IncidentStatus.disputed: raise HTTPException(409,"Incident is not disputed")
    old=x.status
    original_telegram_id=x.telegram_user_id
    new=IncidentStatus.approved if decision=="upheld" else IncidentStatus.revoked
    recipients=(await db.scalars(select(AlertDelivery.community_id).where(
        AlertDelivery.incident_id==x.id,AlertDelivery.state=="delivered",
        AlertDelivery.event_type.like("approved%")).distinct())).all()
    pending_disputes=(await db.scalars(select(AlertDelivery).where(
        AlertDelivery.incident_id==x.id,AlertDelivery.event_type.like("disputed%"),
        AlertDelivery.state.in_(["queued","processing"])))).all()
    for pending in pending_disputes: pending.state="cancelled"
    if decision=="upheld":
        if not x.public_summary: raise HTTPException(409,"The incident has no approved public summary")
        for cid in recipients:
            db.add(AlertDelivery(incident_id=x.id,community_id=cid,
                event_type=await delivery_event(db,x.id,cid,"upheld"),state="queued",
                telegram_user_id_snapshot=original_telegram_id))
    else:
        # Remove only this successfully appealed incident's evidence. If storage is
        # temporarily unavailable, leave the incident disputed and retryable.
        evidence_rows=(await db.scalars(select(EvidenceMetadata).where(
            EvidenceMetadata.incident_id==x.id))).all()
        for evidence in evidence_rows:
            blob=await db.get(EvidenceBlob,evidence.storage_key)
            if blob:
                await db.delete(blob)
            await db.delete(evidence)
        # Corrections need the original account ID until each receiving chat has
        # acknowledged the revocation. The delivery worker clears this snapshot
        # immediately after a successful send.
        for cid in recipients:
            db.add(AlertDelivery(incident_id=x.id,community_id=cid,
                event_type=await delivery_event(db,x.id,cid,"revoked"),state="queued",
                telegram_user_id_snapshot=original_telegram_id))
        x.telegram_user_id=0
        x.category=IncidentCategory.other
        x.description="[REDACTED: successful appeal]"
        x.public_summary=None
        appeal_rows=(await db.scalars(select(ReviewDecision).where(
            ReviewDecision.incident_id==x.id,ReviewDecision.reason.like("Appeal:%")))).all()
        for appeal_row in appeal_rows:
            appeal_row.reason="Appeal accepted; original appeal text redacted."
        appeal_audit_rows=(await db.scalars(select(AuditEvent).where(
            AuditEvent.action=="incident.appealed",AuditEvent.object_type=="incident",
            AuditEvent.object_id==str(x.id)))).all()
        for appeal_event in appeal_audit_rows:
            appeal_event.details=redact_appeal_reason(appeal_event.details or {})
    x.status=new
    db.add(ReviewDecision(incident_id=x.id,moderator_telegram_id=actor.telegram_id,
        previous_status=old,new_status=new,reason="Dispute resolution: "+reason))
    active_assignments=(await db.scalars(select(IncidentAssignment).where(
        IncidentAssignment.incident_id==x.id,IncidentAssignment.is_active.is_(True)).with_for_update())).all()
    for assignment in active_assignments:assignment.is_active=False
    await audit(db,actor.telegram_id,"incident.dispute_resolved","incident",x.id,
        {"decision":decision,"status":new.value,"evidence_metadata_removed":len(evidence_rows) if decision=="overturned" else 0})
    await db.commit()
    return {"reference":reference,"status":new.value,"corrections_queued":len(recipients) if decision=="overturned" else 0}

@app.post("/api/v1/incidents/{reference}/revoke")
async def revoke(reference:str,reason:str=Query(...,min_length=10),actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_superadmin(actor)
    x=await db.scalar(select(Incident).where(Incident.public_ref==reference).with_for_update())
    if not x: raise HTTPException(404,"Incident not found")
    if not may_review_incident(x.submitted_by_telegram_id, actor.telegram_id):
        raise HTTPException(403,"Submitters cannot revoke their own incidents")
    if x.status==IncidentStatus.revoked: return {"status":"revoked"}
    old=x.status; x.status=IncidentStatus.revoked
    db.add(ReviewDecision(incident_id=x.id,moderator_telegram_id=actor.telegram_id,previous_status=old,new_status=x.status,reason=reason))
    recipients=(await db.scalars(select(AlertDelivery.community_id).where(AlertDelivery.incident_id==x.id,AlertDelivery.state=="delivered").distinct())).all()
    for cid in recipients: db.add(AlertDelivery(incident_id=x.id,community_id=cid,event_type=await delivery_event(db,x.id,cid,"revoked"),state="queued",telegram_user_id_snapshot=x.telegram_user_id))
    await audit(db,actor.telegram_id,"incident.revoked","incident",x.id)
    await db.commit()
    return {"status":"revoked","corrections_queued":len(recipients)}

@app.post("/api/v1/evidence/{reference}",status_code=201)
async def evidence_upload(reference:str,file:UploadFile=File(...),actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    x=await db.scalar(select(Incident).where(Incident.public_ref==reference).with_for_update())
    if not x: raise HTTPException(404,"Incident not found")
    is_network_moderator = actor.role in {"network_admin","network_moderator","senior_moderator","super_admin"}
    if is_network_moderator:
        active_assignee=await db.scalar(select(IncidentAssignment.assigned_to_telegram_id).where(
            IncidentAssignment.incident_id==x.id,IncidentAssignment.is_active.is_(True)
        ).order_by(IncidentAssignment.created_at.desc()).limit(1))
        if not may_access_assigned_incident(actor.role,actor.telegram_id,active_assignee):
            raise HTTPException(403,"This incident is assigned to another moderator")
    is_submitter = x.submitted_by_telegram_id == actor.telegram_id
    is_reported_user = x.telegram_user_id == actor.telegram_id
    if not is_submitter and not is_reported_user and not is_network_moderator:
        raise HTTPException(403,"Not allowed to attach evidence")
    allowed_statuses = {IncidentStatus.pending, IncidentStatus.under_review}
    if is_reported_user:
        allowed_statuses.add(IncidentStatus.approved)
    if is_network_moderator:
        allowed_statuses.add(IncidentStatus.disputed)
    if x.status not in allowed_statuses:
        raise HTTPException(409,"Evidence can be attached to pending or under-review incidents, disputed incidents by moderators, or approved incidents by the reported account")
    existing_types=(await db.scalars(select(EvidenceMetadata.media_type).where(EvidenceMetadata.incident_id==x.id))).all()
    current_files=len(existing_types)
    if current_files>=6: raise HTTPException(409,"This incident already has the maximum of six evidence files")
    await enforce_rate_limit(db,actor.telegram_id,"evidence_upload",6,86400)
    allowed={"image/jpeg":b"\xff\xd8\xff","image/png":b"\x89PNG\r\n\x1a\n","application/pdf":b"%PDF-"}
    video_types={"video/mp4","video/webm"}
    if file.content_type not in allowed and file.content_type not in video_types:
        raise HTTPException(415,"Unsupported evidence type. Use JPEG, PNG, PDF, MP4 or WebM")
    # Evidence policy: up to six images/PDFs OR exactly one video, never a mixture.
    existing_has_video=any(media_type in video_types for media_type in existing_types)
    incoming_is_video=file.content_type in video_types
    if incoming_is_video and current_files:
        raise HTTPException(409,"A video must be the only evidence file. Remove existing evidence before uploading it.")
    if existing_has_video and not incoming_is_video:
        raise HTTPException(409,"This incident already has a video. Additional images or documents are not allowed.")
    data=await file.read(settings.evidence_max_bytes+1)
    valid_video = (
        file.content_type=="video/mp4" and len(data)>=12 and data[4:8]==b"ftyp"
    ) or (
        file.content_type=="video/webm" and data.startswith(b"\x1a\x45\xdf\xa3")
    )
    valid_file = file.content_type in allowed and data.startswith(allowed[file.content_type])
    if not data or len(data)>settings.evidence_max_bytes or not (valid_file or valid_video):
        raise HTTPException(415,"Evidence is invalid or exceeds the 12 MB size limit")
    try:
        await asyncio.to_thread(scan_bytes, data)
    except MalwareDetected:
        await audit(db, actor.telegram_id, "evidence.malware_rejected", "incident", x.id,
            {"media_type": file.content_type, "size_bytes": len(data)})
        await db.commit()
        raise HTTPException(422, "The uploaded file was flagged by malware scanning and was rejected")
    except ScannerUnavailable:
        log.exception("Malware scanner unavailable; evidence upload blocked")
        raise HTTPException(503, "Evidence cannot be accepted because malware scanning is unavailable")
    key=uuid.uuid4().hex
    try:
        encrypted_payload=await asyncio.to_thread(encrypt_evidence,data)
        total_bytes=await db.scalar(select(func.coalesce(func.sum(EvidenceBlob.size_bytes),0))) or 0
        storage_limit=max(1_000_000,int(os.getenv("EVIDENCE_DATABASE_MAX_BYTES","150000000")))
        if total_bytes+len(data)>storage_limit:
            raise HTTPException(507,"Evidence storage quota is full; contact the network owner")
    except HTTPException:
        raise
    except Exception:
        log.exception("Evidence encryption is unavailable")
        raise HTTPException(503,"Evidence storage encryption is not configured")
    digest=hashlib.sha256(data).hexdigest()
    db.add(EvidenceBlob(storage_key=key,payload=encrypted_payload,media_type=file.content_type,size_bytes=len(data)))
    db.add(EvidenceMetadata(incident_id=x.id,storage_key=key,media_type=file.content_type,sha256=digest,uploaded_by_telegram_id=actor.telegram_id))
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        log.exception("Could not commit encrypted evidence to database")
        raise HTTPException(503,"Evidence could not be saved; upload was rolled back")
    return {"uploaded":True,"sha256":digest}

@app.get("/api/v1/evidence/{evidence_id}")
async def evidence_get(evidence_id:uuid.UUID,actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_network_moderator(actor)
    x=await db.get(EvidenceMetadata,evidence_id)
    if not x: raise HTTPException(404,"Evidence not found")
    incident=await db.get(Incident,x.incident_id)
    if not incident: raise HTTPException(404,"Incident not found")
    active_assignee=await db.scalar(select(IncidentAssignment.assigned_to_telegram_id).where(
        IncidentAssignment.incident_id==incident.id,IncidentAssignment.is_active.is_(True)
    ).order_by(IncidentAssignment.created_at.desc()).limit(1))
    if not may_access_assigned_incident(actor.role,actor.telegram_id,active_assignee):
        raise HTTPException(403,"This incident is assigned to another moderator")
    blob=await db.get(EvidenceBlob,x.storage_key)
    if not blob:
        raise HTTPException(410,"Evidence unavailable")
    try:
        payload=await asyncio.to_thread(decrypt_evidence,blob.payload)
    except Exception:
        log.exception("Evidence decryption failed")
        raise HTTPException(503,"Evidence cannot be decrypted; verify the evidence encryption key")
    return Response(content=payload,media_type="application/octet-stream",
        headers={"Content-Disposition":f'attachment; filename="evidence-{evidence_id}.bin"',
            "Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})

@app.get("/internal/bot-identity")
async def internal_bot_identity(x_internal_secret:str|None=Header(default=None)):
    """Return the Telegram bot ID configured on the API, never its token."""
    check_internal(x_internal_secret)
    if not settings.bot_token:
        raise HTTPException(503, "API Telegram bot credential is not configured")

    def fetch_bot_id():
        request = Request(
            f"https://api.telegram.org/bot{settings.bot_token}/getMe",
            headers={"Accept": "application/json"},
        )
        try:
            with urlopen(request, timeout=8) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            raise HTTPException(503, "API Telegram bot credential could not be verified") from None
        if not payload.get("ok") or not isinstance(payload.get("result"), dict):
            raise HTTPException(503, "API Telegram bot credential could not be verified")
        return payload["result"].get("id")

    bot_id = await asyncio.to_thread(fetch_bot_id)
    if not isinstance(bot_id, int):
        raise HTTPException(503, "Telegram did not return a valid bot identity")
    return {"telegram_bot_id": bot_id}


@app.post("/internal/communities",status_code=202)
async def register_community(chat_id:int,title:str,username:str|None=None,x_internal_secret:str|None=Header(default=None),db:AsyncSession=Depends(db_session)):
    check_internal(x_internal_secret)
    x=await db.scalar(select(Community).where(Community.telegram_chat_id==chat_id))
    if x:
        x.title=title[:255]; x.username=username; x.is_active=True
    else:
        # A newly discovered group stays outside the network until the owner approves it.
        db.add(Community(telegram_chat_id=chat_id,title=title[:255],username=username,network_enabled=False))
    await db.commit(); return {"registered":True}

@app.post("/internal/communities/deactivate")
async def deactivate_community(chat_id:int,x_internal_secret:str|None=Header(default=None),db:AsyncSession=Depends(db_session)):
    check_internal(x_internal_secret)
    x=await db.scalar(select(Community).where(Community.telegram_chat_id==chat_id))
    if x: x.is_active=False; await db.commit()
    return {"deactivated":bool(x)}

@app.post("/internal/communities/reconnected")
async def community_reconnected(chat_id:int,x_internal_secret:str|None=Header(default=None),db:AsyncSession=Depends(db_session)):
    check_internal(x_internal_secret)
    community=await db.scalar(select(Community).where(Community.telegram_chat_id==chat_id))
    if not community:
        raise HTTPException(404,"Community not registered")
    community.is_active=True
    # Retry corrections that could not be delivered while the bot was absent.
    rows=(await db.scalars(select(AlertDelivery).where(
        AlertDelivery.community_id==community.id,
        AlertDelivery.event_type.not_like("approved%"),
        AlertDelivery.state.in_(["failed","cancelled"])
    ))).all()
    from .delivery_policy import should_cancel_delivery
    requeued=0
    for row in rows:
        incident=await db.get(Incident,row.incident_id)
        if should_cancel_delivery(row.event_type,community,incident):
            row.telegram_user_id_snapshot=None
            continue
        row.state="queued"
        row.attempts=0
        row.locked_at=None
        row.last_error=None
        requeued+=1
    await audit(db,None,"community.reconnected","community",community.id,
        {"correction_deliveries_requeued":requeued})
    await db.commit()
    return {"reconnected":True,"correction_deliveries_requeued":requeued}

@app.get("/internal/communities/registered")
async def registered_communities(x_internal_secret:str|None=Header(default=None),db:AsyncSession=Depends(db_session)):
    check_internal(x_internal_secret)
    rows=(await db.scalars(select(Community).where(Community.is_active.is_(True)))).all()
    return [{"chat_id":row.telegram_chat_id} for row in rows]


@app.post("/internal/community-admins/sync")
async def sync_community_admin_snapshot(payload:dict,
    x_internal_secret:str|None=Header(default=None),db:AsyncSession=Depends(db_session)):
    """Replace local owner/admin access from an authoritative Telegram snapshot."""
    check_internal(x_internal_secret)
    chat_id=payload.get("chat_id")
    if isinstance(chat_id,bool) or not isinstance(chat_id,int):
        raise HTTPException(422,"chat_id must be an integer")
    try:
        owner_id,admin_ids=normalize_admin_snapshot(payload.get("members"))
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from None
    community=await db.scalar(select(Community).where(
        Community.telegram_chat_id==chat_id).with_for_update())
    if not community:
        raise HTTPException(404,"Community not registered")
    community.owner_telegram_id=owner_id
    existing=(await db.scalars(select(CommunityAdmin).where(
        CommunityAdmin.community_id==community.id).with_for_update())).all()
    by_user={row.telegram_user_id:row for row in existing}
    for row in existing:
        row.is_active=row.telegram_user_id in admin_ids
    for user_id in admin_ids:
        if user_id not in by_user:
            db.add(CommunityAdmin(community_id=community.id,
                telegram_user_id=user_id,is_active=True))
    await audit(db,None,"community.admin_snapshot_synced","community",community.id,
        {"active_admin_count":len(admin_ids),"owner_present":owner_id is not None})
    await db.commit()
    return {"synced":True,"active_admin_count":len(admin_ids),"owner_present":owner_id is not None}


@app.post("/internal/community-admins")
async def sync_admin(chat_id:int,user_id:int,is_admin:bool=True,is_owner:bool=False,
    x_internal_secret:str|None=Header(default=None),db:AsyncSession=Depends(db_session)):
    check_internal(x_internal_secret)
    community=await db.scalar(select(Community).where(Community.telegram_chat_id==chat_id))
    if not community: raise HTTPException(404,"Community not registered")
    if is_owner:
        community.owner_telegram_id=user_id
        is_admin=False
    elif community.owner_telegram_id==user_id and not is_admin:
        community.owner_telegram_id=None
    row=await db.scalar(select(CommunityAdmin).where(CommunityAdmin.community_id==community.id,CommunityAdmin.telegram_user_id==user_id))
    if row: row.is_active=is_admin
    elif is_admin: db.add(CommunityAdmin(community_id=community.id,telegram_user_id=user_id,is_active=True))
    await db.commit(); return {"updated":True,"is_owner":is_owner,"is_admin":is_admin}

@app.post("/internal/observations",status_code=202)
async def observe(payload:Observation,x_internal_secret:str|None=Header(default=None),db:AsyncSession=Depends(db_session)):
    check_internal(x_internal_secret)
    community=await db.scalar(select(Community).where(Community.telegram_chat_id==payload.chat_id))
    if not community:
        community=Community(telegram_chat_id=payload.chat_id,title=payload.title,username=payload.username,network_enabled=False); db.add(community); await db.flush()
    else:
        community.title=payload.title; community.username=payload.username; community.is_active=True
    if not community.network_enabled or not community.observations_enabled:
        await db.commit()
        return {"recorded":False,"reason":"community_observation_disabled"}
    row=await db.scalar(select(CommunityAccountObservation).where(CommunityAccountObservation.community_id==community.id,
        CommunityAccountObservation.telegram_user_id==payload.user_id))
    if payload.user_username:
        normalized = payload.user_username.strip().lstrip("@").lower()
        if re.fullmatch(r"[a-z][a-z0-9_]{4,31}", normalized):
            alias = await db.scalar(select(AccountAlias).where(AccountAlias.username==normalized, AccountAlias.telegram_user_id==payload.user_id))
            if alias:
                alias.last_seen_at=datetime.now(timezone.utc); alias.source=payload.source
            else:
                db.add(AccountAlias(username=normalized,telegram_user_id=payload.user_id,source=payload.source))
    if row: row.last_seen_at=datetime.now(timezone.utc)
    else: db.add(CommunityAccountObservation(community_id=community.id,telegram_user_id=payload.user_id,source=payload.source))
    await db.commit(); return {"recorded":True}

@app.get("/internal/account/{telegram_id}")
async def internal_lookup(telegram_id:int,chat_id:int,x_internal_secret:str|None=Header(default=None),db:AsyncSession=Depends(db_session)):
    check_internal(x_internal_secret)
    community=await db.scalar(select(Community).where(Community.telegram_chat_id==chat_id,
        Community.is_active.is_(True),Community.network_enabled.is_(True),Community.alerts_enabled.is_(True)))
    if not community:
        return {"matches":[],"queued":0}
    rows=(await db.scalars(select(Incident).where(Incident.telegram_user_id==telegram_id,
        Incident.status==IncidentStatus.approved))).all()
    queued=0
    for incident in rows:
        existing=await db.scalar(select(AlertDelivery.id).where(AlertDelivery.incident_id==incident.id,
            AlertDelivery.community_id==community.id,AlertDelivery.event_type.like("approved_join%")))
        if existing: continue
        db.add(AlertDelivery(incident_id=incident.id,community_id=community.id,
            event_type=await delivery_event(db,incident.id,community.id,"approved_join"),state="queued",
            telegram_user_id_snapshot=telegram_id))
        queued+=1
    await audit(db,None,"account.join_lookup","community",community.id,{"matches":len(rows),"telegram_id":telegram_id})
    await db.commit()
    return {"matches":[{"reference":x.public_ref,"category":x.category,"summary":x.public_summary} for x in rows],
        "queued":queued}

@app.get("/internal/alerts/next")
async def next_alert(x_internal_secret:str|None=Header(default=None),db:AsyncSession=Depends(db_session)):
    check_internal(x_internal_secret)
    stale=datetime.now(timezone.utc)-timedelta(minutes=5)
    item=await db.scalar(select(AlertDelivery).where(or_(AlertDelivery.state=="queued",
        and_(AlertDelivery.state=="processing",AlertDelivery.locked_at<stale))).order_by(AlertDelivery.created_at).with_for_update(skip_locked=True))
    if not item: return {"item":None}
    item.state="processing"; item.locked_at=datetime.now(timezone.utc); await db.commit()
    incident=await db.get(Incident,item.incident_id); community=await db.get(Community,item.community_id)
    from .delivery_policy import should_cancel_delivery
    if should_cancel_delivery(item.event_type, community, incident):
        item.state="cancelled"
        item.telegram_user_id_snapshot=None
        await db.commit(); return {"item":None}
    return {"item":{"id":str(item.id),"chat_id":community.telegram_chat_id,"event_type":item.event_type,
        "reference":incident.public_ref,"telegram_id":item.telegram_user_id_snapshot if item.telegram_user_id_snapshot is not None else incident.telegram_user_id,"category":incident.category,
        "summary":incident.public_summary or "Центрально подтверждённый инцидент. Уточняйте контекст у модераторов сети."}}

@app.post("/internal/alerts/{delivery_id}/result")
async def alert_result(delivery_id:uuid.UUID,success:bool,message_id:int|None=None,error:str|None=None,
    x_internal_secret:str|None=Header(default=None),db:AsyncSession=Depends(db_session)):
    check_internal(x_internal_secret)
    x=await db.scalar(select(AlertDelivery).where(AlertDelivery.id==delivery_id).with_for_update())
    if not x: raise HTTPException(404,"Delivery not found")
    # Accept one acknowledgement for an active lease. A correction may cancel
    # a delivery while Telegram is already sending it; keep accepting a
    # successful acknowledgement in that state so the follow-up correction
    # can be queued below. Ignore late duplicate acknowledgements otherwise.
    if x.state not in {"processing","cancelled"} or (x.state=="cancelled" and not success):
        return {"state":x.state,"attempts":x.attempts,"ignored":True}
    x.attempts+=1; x.locked_at=None
    x.state="delivered" if success else ("failed" if x.attempts>=5 else "queued")
    if success:
        incident=await db.get(Incident,x.incident_id)
        if incident:
            event_matches=(
                (x.event_type.startswith("approved") and incident.status==IncidentStatus.approved)
                or (x.event_type.startswith("disputed") and incident.status==IncidentStatus.disputed)
                or (x.event_type.startswith("upheld") and incident.status==IncidentStatus.approved)
                or (x.event_type.startswith("revoked") and incident.status==IncidentStatus.revoked)
            )
            if not event_matches:
                correction=("upheld" if incident.status==IncidentStatus.approved else
                    "disputed" if incident.status==IncidentStatus.disputed else
                    "revoked" if incident.status==IncidentStatus.revoked else None)
                target_id=x.telegram_user_id_snapshot
                if target_id is None and incident.telegram_user_id>0:
                    target_id=incident.telegram_user_id
                if correction and target_id is not None:
                    db.add(AlertDelivery(incident_id=x.incident_id,community_id=x.community_id,
                        event_type=await delivery_event(db,x.incident_id,x.community_id,correction),
                        state="queued",telegram_user_id_snapshot=target_id))
        # The ID is needed only until this particular Telegram delivery is acknowledged.
        x.telegram_user_id_snapshot=None
    x.telegram_message_id=message_id if success else None
    x.last_error=None if success else (error or "Telegram delivery failed")[:1000]
    if success: x.delivered_at=datetime.now(timezone.utc)
    await db.commit(); return {"state":x.state,"attempts":x.attempts}


class PrivacyRequestCreate(BaseModel):
    request_type: str = Field(pattern="^(deletion)$")
    reason: str | None = Field(default=None, max_length=1500)

class PrivacyReview(BaseModel):
    decision: str = Field(pattern="^(approve|reject)$")
    note: str = Field(min_length=10, max_length=1500)

@app.get("/api/v1/privacy/export")
async def privacy_export(actor: Actor = Depends(current_actor), db: AsyncSession = Depends(db_session)):
    """Export account-linked records while excluding other users' private data."""
    incidents = (await db.scalars(select(Incident).where(
        or_(Incident.submitted_by_telegram_id == actor.telegram_id,
            Incident.telegram_user_id == actor.telegram_id)
    ).order_by(Incident.created_at.desc()))).all()
    observations = (await db.scalars(select(CommunityAccountObservation).where(
        CommunityAccountObservation.telegram_user_id == actor.telegram_id
    ).order_by(CommunityAccountObservation.first_seen_at.desc()))).all()
    requests = (await db.scalars(select(PrivacyRequest).where(
        PrivacyRequest.telegram_user_id == actor.telegram_id
    ).order_by(PrivacyRequest.created_at.desc()))).all()
    aliases = (await db.scalars(select(AccountAlias).where(
        AccountAlias.telegram_user_id == actor.telegram_id
    ).order_by(AccountAlias.last_seen_at.desc()))).all()
    uploaded_evidence = (await db.execute(select(EvidenceMetadata, Incident).join(
        Incident, Incident.id == EvidenceMetadata.incident_id
    ).where(EvidenceMetadata.uploaded_by_telegram_id == actor.telegram_id
    ).order_by(EvidenceMetadata.created_at.desc()).limit(501))).all()
    owned_communities = (await db.scalars(select(Community).where(
        Community.owner_telegram_id == actor.telegram_id
    ).order_by(Community.created_at.desc()))).all()
    admin_rows = (await db.execute(select(CommunityAdmin, Community).join(
        Community, Community.id == CommunityAdmin.community_id
    ).where(CommunityAdmin.telegram_user_id == actor.telegram_id
    ).order_by(Community.title.asc()))).all()
    assignments = (await db.execute(select(IncidentAssignment, Incident).join(
        Incident, Incident.id == IncidentAssignment.incident_id
    ).where(or_(
        IncidentAssignment.assigned_to_telegram_id == actor.telegram_id,
        IncidentAssignment.assigned_by_telegram_id == actor.telegram_id
    )).order_by(IncidentAssignment.created_at.desc()).limit(501))).all()
    role_assignment = await db.scalar(select(NetworkRoleAssignment).where(
        NetworkRoleAssignment.telegram_user_id == actor.telegram_id
    ))
    audit_rows = (await db.scalars(select(AuditEvent).where(
        AuditEvent.actor_telegram_id == actor.telegram_id
    ).order_by(AuditEvent.created_at.desc()).limit(501))).all()
    export_truncated = {
        "uploaded_evidence_metadata": len(uploaded_evidence) > 500,
        "incident_assignments": len(assignments) > 500,
        "audit_actions": len(audit_rows) > 500,
    }
    uploaded_evidence = uploaded_evidence[:500]
    assignments = assignments[:500]
    audit_rows = audit_rows[:500]
    review_rows = (await db.execute(select(ReviewDecision, Incident).join(
        Incident, Incident.id == ReviewDecision.incident_id
    ).where(ReviewDecision.moderator_telegram_id == actor.telegram_id
    ).order_by(ReviewDecision.created_at.desc()).limit(501))).all()
    export_truncated["review_history"] = len(review_rows) > 500
    review_rows = review_rows[:500]
    decisions = [{"incident_reference": incident.public_ref,
        "previous_status": decision.previous_status.value, "new_status": decision.new_status.value,
        "reason": decision.reason, "created_at": decision.created_at}
        for decision, incident in review_rows]
    await audit(db, actor.telegram_id, "privacy.data_exported", "telegram_user", actor.telegram_id)
    await db.commit()
    return {
        "exported_at": datetime.now(timezone.utc),
        "account": {"telegram_id": actor.telegram_id, "username": actor.username, "first_name": actor.first_name, "effective_role": actor.role},
        "account_aliases": [{"username": x.username, "last_seen_at": x.last_seen_at, "source": x.source} for x in aliases],
        "uploaded_evidence_metadata": [{"incident_reference": incident.public_ref,
            "media_type": evidence.media_type, "sha256": evidence.sha256, "created_at": evidence.created_at}
            for evidence, incident in uploaded_evidence],
        "incidents": [{"reference": x.public_ref, "telegram_id": x.telegram_user_id,
            "category": x.category,
            "description": x.description if x.submitted_by_telegram_id == actor.telegram_id else None,
            "description_withheld": x.submitted_by_telegram_id != actor.telegram_id,
            "public_summary": x.public_summary, "status": x.status.value,
            "submitted_by_me": x.submitted_by_telegram_id == actor.telegram_id,
            "created_at": x.created_at, "updated_at": x.updated_at} for x in incidents],
        "observations": [{"community_id": str(x.community_id), "first_seen_at": x.first_seen_at,
            "last_seen_at": x.last_seen_at, "source": x.source} for x in observations],
        "community_ownership": [{"community_id": str(x.id), "title": x.title, "username": x.username,
            "is_active": x.is_active, "network_enabled": x.network_enabled,
            "alerts_enabled": x.alerts_enabled, "observations_enabled": x.observations_enabled,
            "alert_categories": x.alert_categories or []} for x in owned_communities],
        "community_admin_memberships": [{"community_id": str(c.id), "title": c.title,
            "is_active": row.is_active, "updated_at": row.updated_at} for row, c in admin_rows],
        "network_role": ({"role": role_assignment.role, "granted_at": role_assignment.created_at}
            if role_assignment else None),
        "incident_assignments": [{"incident_reference": incident.public_ref,
            "assigned_to_me": row.assigned_to_telegram_id == actor.telegram_id,
            "assigned_by_me": row.assigned_by_telegram_id == actor.telegram_id,
            "is_active": row.is_active, "reason": row.reason, "created_at": row.created_at}
            for row, incident in assignments],
        "review_history": decisions,
        "audit_actions": [{"action": x.action, "object_type": x.object_type,
            "created_at": x.created_at} for x in audit_rows],
        "truncated": export_truncated,
        "privacy_requests": [{"id": str(x.id), "type": x.request_type, "status": x.status,
            "reason": x.reason, "created_at": x.created_at, "review_note": x.review_note,
            "reviewed_by_telegram_id": x.reviewed_by_telegram_id, "reviewed_at": x.reviewed_at}
            for x in requests],
        "limitations": ["Evidence file contents and other users' private data are excluded; metadata for files uploaded by this account is included. Descriptions submitted by other accounts are withheld to reduce disclosure of their private information.",
            "Review history includes decisions initiated by this account; other reviewers' private notes are excluded.",
            "Audit export includes action names and timestamps, not internal details that may reference other accounts.",
            "Large evidence, assignment, review and audit histories are capped at the latest 500 entries per category; see the truncated flags.",
            "Telegram ID identifies an account, not a verified real-world identity."]
    }

@app.post("/api/v1/privacy/requests", status_code=201)
async def create_privacy_request(payload: PrivacyRequestCreate, actor: Actor = Depends(current_actor),
                                db: AsyncSession = Depends(db_session)):
    pending = await db.scalar(select(PrivacyRequest.id).where(
        PrivacyRequest.telegram_user_id == actor.telegram_id,
        PrivacyRequest.request_type == payload.request_type, PrivacyRequest.status == "pending"))
    if pending:
        raise HTTPException(409, "A deletion request is already pending")
    await enforce_rate_limit(db, actor.telegram_id, "privacy_deletion_request", 2, 86400)
    row = PrivacyRequest(telegram_user_id=actor.telegram_id, request_type=payload.request_type,
        reason=payload.reason.strip() if payload.reason else None)
    db.add(row)
    await db.flush()
    await audit(db, actor.telegram_id, "privacy.deletion_requested", "privacy_request", row.id)
    await db.commit()
    return {"request_id": str(row.id), "status": row.status,
        "message": "Request received. A privacy moderator must review it; no records have been deleted."}

@app.get("/api/v1/privacy/requests")
async def my_privacy_requests(actor: Actor = Depends(current_actor), db: AsyncSession = Depends(db_session)):
    rows = (await db.scalars(select(PrivacyRequest).where(
        PrivacyRequest.telegram_user_id == actor.telegram_id
    ).order_by(PrivacyRequest.created_at.desc()).limit(50))).all()
    return [{"id": str(x.id), "type": x.request_type, "status": x.status, "reason": x.reason,
        "review_note": x.review_note, "reviewed_by_telegram_id": x.reviewed_by_telegram_id,
        "created_at": x.created_at, "reviewed_at": x.reviewed_at} for x in rows]

@app.delete("/api/v1/privacy/requests/{request_id}")
async def withdraw_privacy_request(request_id: uuid.UUID, actor: Actor = Depends(current_actor),
                                   db: AsyncSession = Depends(db_session)):
    row = await db.scalar(select(PrivacyRequest).where(
        PrivacyRequest.id == request_id,
        PrivacyRequest.telegram_user_id == actor.telegram_id
    ).with_for_update())
    if not row:
        raise HTTPException(404, "Privacy request not found")
    if row.status != "pending":
        raise HTTPException(409, "Only pending privacy requests can be withdrawn")
    row.status = "withdrawn"
    await audit(db, actor.telegram_id, "privacy.request_withdrawn", "privacy_request", row.id)
    await db.commit()
    return {"id": str(row.id), "status": row.status, "message": "The pending request was withdrawn; no account data was deleted."}


@app.get("/api/v1/privacy/requests/pending")
async def pending_privacy_requests(actor: Actor = Depends(current_actor), db: AsyncSession = Depends(db_session)):
    require_network_moderator(actor)
    rows = (await db.scalars(select(PrivacyRequest).where(PrivacyRequest.status == "pending")
        .order_by(PrivacyRequest.created_at.asc()).limit(100))).all()
    return [{"id": str(x.id), "telegram_id": x.telegram_user_id, "type": x.request_type,
        "reason": x.reason, "created_at": x.created_at} for x in rows]

@app.post("/api/v1/privacy/requests/{request_id}/review")
async def review_privacy_request(request_id: uuid.UUID, payload: PrivacyReview,
    actor: Actor = Depends(current_actor), db: AsyncSession = Depends(db_session)):
    require_network_moderator(actor)
    row = await db.scalar(select(PrivacyRequest).where(PrivacyRequest.id == request_id).with_for_update())
    if not row:
        raise HTTPException(404, "Privacy request not found")
    if not may_review_privacy_request(row.telegram_user_id, actor.telegram_id):
        raise HTTPException(403, "You cannot review your own privacy request")
    if row.status != "pending":
        raise HTTPException(409, "Privacy request has already been reviewed")
    row.status = "approved" if payload.decision == "approve" else "rejected"
    row.reviewed_by_telegram_id = actor.telegram_id
    row.review_note = payload.note.strip()
    row.reviewed_at = datetime.now(timezone.utc)
    await audit(db, actor.telegram_id, "privacy.request_reviewed", "privacy_request", row.id,
        {"decision": payload.decision, "requester": row.telegram_user_id})
    await db.commit()
    return {"id": str(row.id), "status": row.status,
        "message": "Approval records the decision only. Data removal requires a separate verified execution step."}

@app.post("/internal/retention/purge")
async def retention_purge(x_internal_secret: str | None = Header(default=None),
                          db: AsyncSession = Depends(db_session)):
    """Cron-only cleanup of old evidence attached to rejected/revoked incidents."""
    check_internal(x_internal_secret)
    now = datetime.now(timezone.utc)
    days = max(30, min(int(settings.evidence_retention_days), 3650))
    cutoff = now - timedelta(days=days)
    observation_days = max(30, min(int(settings.observation_retention_days), 3650))
    observation_cutoff = now - timedelta(days=observation_days)
    rate_limit_days = max(7, min(int(settings.rate_limit_retention_days), 365))
    rate_limit_cutoff = now - timedelta(days=rate_limit_days)
    observation_result = await db.execute(delete(CommunityAccountObservation).where(
        CommunityAccountObservation.last_seen_at < observation_cutoff))
    rate_limit_result = await db.execute(delete(RateLimitEvent).where(
        RateLimitEvent.created_at < rate_limit_cutoff))
    observations_removed = int(observation_result.rowcount or 0)
    rate_limit_events_removed = int(rate_limit_result.rowcount or 0)
    candidates = (await db.execute(select(EvidenceMetadata, Incident).join(
        Incident, EvidenceMetadata.incident_id == Incident.id
    ).where(Incident.status.in_([IncidentStatus.rejected, IncidentStatus.revoked]),
        EvidenceMetadata.created_at < cutoff).order_by(EvidenceMetadata.created_at.asc()).limit(100))).all()
    removed = []
    deleted_files = 0
    missing_files = 0
    failed_files = 0
    for evidence, incident in candidates:
        active_delivery = await db.scalar(select(AlertDelivery.id).where(
            AlertDelivery.incident_id == incident.id,
            AlertDelivery.state.in_(["queued", "processing"])))
        if active_delivery:
            continue
        # Delete the object first. Keep its metadata if storage is unavailable so
        # the next retention run can retry instead of orphaning an untracked file.
        blob=await db.get(EvidenceBlob,evidence.storage_key)
        if blob:
            await db.delete(blob)
            deleted_files += 1
        else:
            missing_files += 1
        removed.append(evidence.id)
        await db.delete(evidence)
    await db.commit()
    # Record every completed run, including no-op runs, so the operations
    # dashboard can distinguish a healthy empty run from a scheduler that never ran.
    await audit(db, None, "privacy.retention_purge", "retention_batch", "retention",
        {"evidence_metadata_removed": len(removed), "files_deleted": deleted_files,
         "files_missing": missing_files, "files_failed": failed_files,
         "observations_removed": observations_removed,
         "rate_limit_events_removed": rate_limit_events_removed})
    await db.commit()
    return {"evidence_retention_days": days, "evidence_metadata_removed": len(removed),
        "files_deleted": deleted_files, "files_missing": missing_files,
        "files_failed": failed_files, "observation_retention_days": observation_days,
        "observations_removed": observations_removed, "rate_limit_retention_days": rate_limit_days,
        "rate_limit_events_removed": rate_limit_events_removed,
        "note": "Incident decisions, delivery history and audit records are retained."}

@app.get("/api/v1/network/operations")
async def network_operations(actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_superadmin(actor)
    async def count(query):
        return int(await db.scalar(query) or 0)
    backup_rows=(await db.scalars(select(AuditEvent).where(
        AuditEvent.action.in_(["backup.completed","backup.failed"])
    ).order_by(AuditEvent.created_at.desc()).limit(10))).all()
    last_backup=next((row for row in backup_rows if row.action=="backup.completed"),None)
    last_backup_attempt=backup_rows[0] if backup_rows else None
    last_retention=await db.scalar(select(AuditEvent).where(
        AuditEvent.action.in_(["privacy.retention_purge","retention.completed","retention.failed"])
    ).order_by(AuditEvent.created_at.desc()).limit(1))
    backup_configured=bool(settings.bot_token and settings.ids(settings.superadmin_ids)
        and os.getenv("EVIDENCE_ENCRYPTION_KEY") and shutil.which("pg_dump") and shutil.which("pg_restore"))
    backup_history=[{
        "status":"completed" if row.action=="backup.completed" else "failed",
        "created_at":row.created_at,
        "encrypted_bytes":(row.details or {}).get("encrypted_bytes"),
        "detail":(row.details or {}).get("message") or (row.details or {}).get("reason") or None
    } for row in backup_rows]
    return {
        "active_communities":await count(select(func.count()).select_from(Community).where(Community.is_active.is_(True),Community.network_enabled.is_(True))),
        "approved_accounts":await count(select(func.count(func.distinct(Incident.telegram_user_id))).select_from(Incident).where(Incident.status==IncidentStatus.approved,Incident.telegram_user_id>0)),
        "pending_incidents":await count(select(func.count()).select_from(Incident).where(Incident.status.in_([IncidentStatus.pending,IncidentStatus.under_review]))),
        "pending_appeals":await count(select(func.count()).select_from(Incident).where(Incident.status==IncidentStatus.disputed)),
        "queued_deliveries":await count(select(func.count()).select_from(AlertDelivery).where(AlertDelivery.state=="queued")),
        "failed_deliveries":await count(select(func.count()).select_from(AlertDelivery).where(AlertDelivery.state=="failed")),
        "evidence_files":await count(select(func.count()).select_from(EvidenceMetadata)),
        "audit_events_24h":await count(select(func.count()).select_from(AuditEvent).where(AuditEvent.created_at>=datetime.now(timezone.utc)-timedelta(hours=24))),
        "backup_configured":backup_configured,
        "last_backup_at":last_backup.created_at if last_backup else None,
        "last_backup_bytes":(last_backup.details or {}).get("encrypted_bytes") if last_backup else None,
        "last_backup_attempt_at":last_backup_attempt.created_at if last_backup_attempt else None,
        "last_backup_attempt_status":("completed" if last_backup_attempt.action=="backup.completed" else "failed") if last_backup_attempt else None,
        "backup_history":backup_history,
        "last_retention_at":last_retention.created_at if last_retention else None
    }


@app.get("/api/v1/audit")
async def audit_log(limit:int=Query(100,ge=1,le=250),actor:Actor=Depends(current_actor),db:AsyncSession=Depends(db_session)):
    require_network_admin(actor)
    rows=(await db.scalars(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit))).all()
    return [{"actor":x.actor_telegram_id,"action":x.action,"object_type":x.object_type,"object_id":x.object_id,
        "details":x.details,"created_at":x.created_at} for x in rows]
