import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import create_engine, inspect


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
