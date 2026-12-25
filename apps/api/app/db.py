from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

class Settings(BaseSettings):
    app_env: str = "development"
    database_url: str = "postgresql+asyncpg://blacklist:blacklist@localhost:5432/blacklist"
    bot_token: str = ""
    web_origin: str = "http://localhost:3000"
    bot_internal_secret: str = ""
    superadmin_ids: str = ""
    network_moderator_ids: str = ""
    senior_moderator_ids: str = ""
    telegram_init_data_max_age: int = 3600
    evidence_max_bytes: int = 12_000_000
    evidence_storage_path: str = "./private-evidence"
    evidence_retention_days: int = 365
    observation_retention_days: int = 365
    rate_limit_retention_days: int = 30
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    def ids(self, value: str) -> set[int]:
        return {int(x.strip()) for x in value.split(",") if x.strip().isdigit()}

settings = Settings()
engine = create_async_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)
