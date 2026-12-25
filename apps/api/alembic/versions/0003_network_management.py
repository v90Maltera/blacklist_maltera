"""Persistent moderator roles and community controls."""
from alembic import op
import sqlalchemy as sa

revision = "0003_network_management"
down_revision = "0002_rate_limit_events"
branch_labels = None
depends_on = None

def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {c["name"] for c in inspector.get_columns("communities")}
    for name in ("network_enabled", "alerts_enabled", "observations_enabled"):
        if name not in columns:
            op.add_column("communities", sa.Column(name, sa.Boolean(), nullable=False, server_default=sa.true()))
    if not inspector.has_table("network_role_assignments"):
        op.create_table(
            "network_role_assignments",
            sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
            sa.Column("telegram_user_id", sa.BigInteger(), nullable=False),
            sa.Column("role", sa.String(length=32), nullable=False),
            sa.Column("granted_by_telegram_id", sa.BigInteger(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.UniqueConstraint("telegram_user_id", name="uq_network_role_user"),
        )
        op.create_index("ix_network_role_assignments_telegram_user_id", "network_role_assignments", ["telegram_user_id"], unique=False)

def downgrade():
    bind = op.get_bind()
    if sa.inspect(bind).has_table("network_role_assignments"):
        op.drop_table("network_role_assignments")
    columns = {c["name"] for c in sa.inspect(bind).get_columns("communities")}
    for name in ("observations_enabled", "alerts_enabled", "network_enabled"):
        if name in columns:
            op.drop_column("communities", name)
