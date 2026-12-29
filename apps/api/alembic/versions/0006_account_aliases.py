"""Store observed Telegram username aliases for stable ID-based lookup."""
from alembic import op
import sqlalchemy as sa

revision = "0006_account_aliases"
down_revision = "0005_retention_indexes"
branch_labels = None
depends_on = None


def upgrade():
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
    op.create_index("ix_account_alias_username", "account_aliases", ["username"], unique=False)
    op.create_index("ix_account_alias_telegram_user_id", "account_aliases", ["telegram_user_id"], unique=False)
    op.create_index("ix_account_alias_username_seen", "account_aliases", ["username", "last_seen_at"], unique=False)
    op.add_column("incidents", sa.Column("target_username", sa.String(length=64), nullable=True))


def downgrade():
    op.drop_column("incidents", "target_username")
    op.drop_index("ix_account_alias_username_seen", table_name="account_aliases")
    op.drop_index("ix_account_alias_telegram_user_id", table_name="account_aliases")
    op.drop_index("ix_account_alias_username", table_name="account_aliases")
    op.drop_table("account_aliases")
