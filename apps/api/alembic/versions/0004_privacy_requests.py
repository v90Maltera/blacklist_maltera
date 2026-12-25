"""Create privacy request workflow table for databases upgraded from older 0001."""
from alembic import op
import sqlalchemy as sa

revision = "0004_privacy_requests"
down_revision = "0003_network_management"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("privacy_requests"):
        op.create_table(
            "privacy_requests",
            sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
            sa.Column("telegram_user_id", sa.BigInteger(), nullable=False),
            sa.Column("request_type", sa.String(length=24), nullable=False),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=24), server_default="pending", nullable=False),
            sa.Column("reviewed_by_telegram_id", sa.BigInteger(), nullable=True),
            sa.Column("review_note", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        )
    inspector = sa.inspect(bind)
    indexes = {item["name"] for item in inspector.get_indexes("privacy_requests")}
    if "ix_privacy_request_user_status" not in indexes:
        op.create_index(
            "ix_privacy_request_user_status", "privacy_requests",
            ["telegram_user_id", "status"], unique=False,
        )
    if "ix_privacy_requests_telegram_user_id" not in indexes:
        op.create_index(
            "ix_privacy_requests_telegram_user_id", "privacy_requests",
            ["telegram_user_id"], unique=False,
        )


def downgrade():
    bind = op.get_bind()
    if sa.inspect(bind).has_table("privacy_requests"):
        op.drop_table("privacy_requests")
