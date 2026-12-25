"""Privacy requests and evidence retention support."""
from alembic import op
import sqlalchemy as sa

revision = "0004_privacy_controls"
down_revision = "0003_network_management"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("privacy_requests"):
        op.create_table(
            "privacy_requests",
            sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
            sa.Column("telegram_user_id", sa.BigInteger(), nullable=False),
            sa.Column("request_type", sa.String(length=24), nullable=False),
            sa.Column("reason", sa.Text(), nullable=True),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
            sa.Column("reviewed_by_telegram_id", sa.BigInteger(), nullable=True),
            sa.Column("review_note", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_privacy_request_user_status", "privacy_requests",
            ["telegram_user_id", "status"], unique=False)
        op.create_index("ix_privacy_requests_telegram_user_id", "privacy_requests",
            ["telegram_user_id"], unique=False)

def downgrade():
    bind = op.get_bind()
    if sa.inspect(bind).has_table("privacy_requests"):
        op.drop_table("privacy_requests")
