import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import main
from app.models import Base, Community, CommunityAccountObservation, RateLimitEvent, AuditEvent


def test_retention_purges_old_observations_and_rate_limit_events(monkeypatch):
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        Session = async_sessionmaker(engine, expire_on_commit=False)
        monkeypatch.setattr(main.settings, "bot_internal_secret", "retention-secret")
        monkeypatch.setattr(main.settings, "evidence_retention_days", 365)
        monkeypatch.setattr(main.settings, "observation_retention_days", 30)
        monkeypatch.setattr(main.settings, "rate_limit_retention_days", 7)
        async with Session() as db:
            community = Community(telegram_chat_id=-100123, title="Retention test")
            db.add(community)
            await db.flush()
            old = datetime.now(timezone.utc) - timedelta(days=60)
            db.add(CommunityAccountObservation(
                community_id=community.id, telegram_user_id=123456,
                first_seen_at=old, last_seen_at=old, source="test"))
            db.add(RateLimitEvent(
                actor_telegram_id=123456, action="test",
                created_at=datetime.now(timezone.utc) - timedelta(days=10)))
            await db.commit()

            result = await main.retention_purge("retention-secret", db)

            assert result["observations_removed"] == 1
            assert result["rate_limit_events_removed"] == 1
            assert await db.scalar(
                __import__("sqlalchemy").select(__import__("sqlalchemy").func.count())
                .select_from(CommunityAccountObservation)
            ) == 0
            assert await db.scalar(
                __import__("sqlalchemy").select(__import__("sqlalchemy").func.count())
                .select_from(RateLimitEvent)
            ) == 0
            assert await db.scalar(
                __import__("sqlalchemy").select(__import__("sqlalchemy").func.count())
                .select_from(AuditEvent)
            ) == 1
        await engine.dispose()
    asyncio.run(scenario())
