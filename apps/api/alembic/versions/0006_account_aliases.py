"""Store observed Telegram username aliases for stable ID-based lookup."""
from alembic import op
import sqlalchemy as sa

revision = "0006_account_aliases"
down_revision = "0005_retention_indexes"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("account_aliases"):
        op.create_table(
            "account_aliases",
            sa.Column("id", sa.Uuid(), nullable=False),
            sa.Column("username", sa.String(length=64), nullable=False),
            sa.Column("telegram_user_id", sa.BigInteger(), nullable=False),
            sa.Column("last_seen_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("source", sa.String(length=32), nullable=False, server_default="telegram_update"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("username", "telegram_user_id", name="uq_account_alias_username_user"),
        )
    indexes = {item["name"] for item in sa.inspect(bind).get_indexes("account_aliases")}
    if "ix_account_alias_username" not in indexes:
        op.create_index("ix_account_alias_username", "account_aliases", ["username"], unique=False)
    if "ix_account_alias_telegram_user_id" not in indexes:
        op.create_index("ix_account_alias_telegram_user_id", "account_aliases", ["telegram_user_id"], unique=False)
    if "ix_account_alias_username_seen" not in indexes:
        op.create_index("ix_account_alias_username_seen", "account_aliases", ["username", "last_seen_at"], unique=False)
    columns = {column["name"] for column in sa.inspect(bind).get_columns("incidents")}
    if "target_username" not in columns:
        op.add_column("incidents", sa.Column("target_username", sa.String(length=64), nullable=True))


def downgrade():
    bind = op.get_bind()
    columns = {column["name"] for column in sa.inspect(bind).get_columns("incidents")}
    if "target_username" in columns:
        op.drop_column("incidents", "target_username")
    if sa.inspect(bind).has_table("account_aliases"):
        indexes = {item["name"] for item in sa.inspect(bind).get_indexes("account_aliases")}
        for name in ("ix_account_alias_username_seen", "ix_account_alias_telegram_user_id", "ix_account_alias_username"):
            if name in indexes:
                op.drop_index(name, table_name="account_aliases")
        op.drop_table("account_aliases")
