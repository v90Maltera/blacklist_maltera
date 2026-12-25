import asyncio
import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.models import Base
from app.main import enforce_rate_limit

def test_sliding_window_rate_limit_blocks_excess_requests():
    async def scenario():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        Session = async_sessionmaker(engine, expire_on_commit=False)
        async with Session() as session:
            await enforce_rate_limit(session, 123456, "test_action", 2, 60)
            await session.commit()
            await enforce_rate_limit(session, 123456, "test_action", 2, 60)
            await session.commit()
            with pytest.raises(HTTPException) as exc:
                await enforce_rate_limit(session, 123456, "test_action", 2, 60)
            assert exc.value.status_code == 429
            assert exc.value.headers["Retry-After"] == "60"
        await engine.dispose()
    asyncio.run(scenario())
