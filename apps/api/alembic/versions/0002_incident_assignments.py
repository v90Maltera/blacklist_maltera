"""Add incident assignment history."""
from alembic import op
import sqlalchemy as sa

revision = "0002_incident_assignments"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "incident_assignments",
        sa.Column("id", sa.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("incident_id", sa.UUID(as_uuid=True),
                  sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("assigned_to_telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("assigned_by_telegram_id", sa.BigInteger(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_incident_assignments_incident_id", "incident_assignments", ["incident_id"])
    op.create_index("ix_incident_assignments_assigned_to_telegram_id", "incident_assignments", ["assigned_to_telegram_id"])
    op.create_index("ix_incident_assignment_active", "incident_assignments", ["incident_id", "is_active"])


def downgrade():
    op.drop_index("ix_incident_assignment_active", table_name="incident_assignments")
    op.drop_index("ix_incident_assignments_assigned_to_telegram_id", table_name="incident_assignments")
    op.drop_index("ix_incident_assignments_incident_id", table_name="incident_assignments")
    op.drop_table("incident_assignments")
