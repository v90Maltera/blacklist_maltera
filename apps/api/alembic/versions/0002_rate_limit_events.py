"""Persisted abuse throttling buckets.

The initial migration builds from current ORM metadata on a fresh install.
This conditional migration also supports installations that already applied
0001 and the preceding appeal-redaction migration.
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_rate_limit_events"
down_revision = "0002_appeal_redaction_delivery_snapshot"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    if not sa.inspect(bind).has_table("rate_limit_events"):
        op.create_table(
            "rate_limit_events",
            sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
            sa.Column("actor_telegram_id", sa.BigInteger(), nullable=False),
            sa.Column("action", sa.String(length=32), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_rate_limit_actor_action_created", "rate_limit_events",
            ["actor_telegram_id", "action", "created_at"], unique=False)
        op.create_index("ix_rate_limit_events_actor_telegram_id", "rate_limit_events",
            ["actor_telegram_id"], unique=False)
        op.create_index("ix_rate_limit_events_action", "rate_limit_events", ["action"], unique=False)

def downgrade():
    bind = op.get_bind()
    if sa.inspect(bind).has_table("rate_limit_events"):
        op.drop_table("rate_limit_events")
