import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import BigInteger, Column, DateTime, MetaData, String, Table, Uuid, create_engine, inspect


MIGRATION_PATH = Path(__file__).parents[1] / "alembic" / "versions" / "0004_privacy_requests.py"
SPEC = importlib.util.spec_from_file_location("privacy_migration", MIGRATION_PATH)
MIGRATION = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MIGRATION)


def test_privacy_request_migration_creates_table_and_is_idempotent():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            MIGRATION.upgrade()
            MIGRATION.upgrade()

        inspector = inspect(connection)
        assert inspector.has_table("privacy_requests")
        columns = {column["name"] for column in inspector.get_columns("privacy_requests")}
        assert {
            "id", "telegram_user_id", "request_type", "reason", "status",
            "reviewed_by_telegram_id", "review_note", "created_at", "reviewed_at",
        } <= columns
        indexes = {index["name"] for index in inspector.get_indexes("privacy_requests")}
        assert "ix_privacy_request_user_status" in indexes
        assert "ix_privacy_requests_telegram_user_id" in indexes
    engine.dispose()

RETENTION_MIGRATION_PATH = Path(__file__).parents[1] / "alembic" / "versions" / "0005_retention_indexes.py"
RETENTION_SPEC = importlib.util.spec_from_file_location("retention_migration", RETENTION_MIGRATION_PATH)
RETENTION_MIGRATION = importlib.util.module_from_spec(RETENTION_SPEC)
RETENTION_SPEC.loader.exec_module(RETENTION_MIGRATION)


def test_retention_index_migration_is_idempotent():
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()
    Table(
        "community_account_observations", metadata,
        Column("id", Uuid(), primary_key=True),
        Column("last_seen_at", DateTime(timezone=True), nullable=False),
    )
    Table(
        "rate_limit_events", metadata,
        Column("id", Uuid(), primary_key=True),
        Column("created_at", DateTime(timezone=True), nullable=False),
    )
    Table(
        "evidence_metadata", metadata,
        Column("id", Uuid(), primary_key=True),
        Column("created_at", DateTime(timezone=True), nullable=False),
    )
    with engine.begin() as connection:
        metadata.create_all(connection)
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            RETENTION_MIGRATION.upgrade()
            RETENTION_MIGRATION.upgrade()
        inspector = inspect(connection)
        assert "ix_observation_last_seen_at" in {
            item["name"] for item in inspector.get_indexes("community_account_observations")
        }
        assert "ix_rate_limit_created_at" in {
            item["name"] for item in inspector.get_indexes("rate_limit_events")
        }
        assert "ix_evidence_created_at" in {
            item["name"] for item in inspector.get_indexes("evidence_metadata")
        }
    engine.dispose()

CATEGORY_MIGRATION_PATH = Path(__file__).parents[1] / "alembic" / "versions" / "0007_category_catalog.py"
CATEGORY_SPEC = importlib.util.spec_from_file_location("category_migration", CATEGORY_MIGRATION_PATH)
CATEGORY_MIGRATION = importlib.util.module_from_spec(CATEGORY_SPEC)
CATEGORY_SPEC.loader.exec_module(CATEGORY_MIGRATION)


def test_category_catalog_migration_seeds_defaults_idempotently():
    engine = create_engine("sqlite:///:memory:")
    metadata = MetaData()
    Table(
        "incidents", metadata,
        Column("id", Uuid(), primary_key=True),
        Column("category", String(64), nullable=False),
    )
    with engine.begin() as connection:
        metadata.create_all(connection)
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            CATEGORY_MIGRATION.upgrade()
            CATEGORY_MIGRATION.upgrade()

        rows = connection.exec_driver_sql(
            "SELECT code, is_active, requires_evidence FROM category_definitions ORDER BY sort_order"
        ).all()
        assert [row[0] for row in rows] == [
            "impersonation", "payment_fraud", "phishing",
            "fake_escrow", "malicious_service", "other",
        ]
        assert all(row[1] and row[2] for row in rows)
    engine.dispose()
