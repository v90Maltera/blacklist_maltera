"""Allow user-submitted incidents without a community source."""
from alembic import op
import sqlalchemy as sa

revision = "0009_optional_incident_community"
down_revision = "0008_enable_rls"
branch_labels = None
depends_on = None

def upgrade():
    op.alter_column(
        "incidents",
        "submitted_from_community_id",
        existing_type=sa.Uuid(),
        nullable=True,
    )

def downgrade():
    connection = op.get_bind()
    unassigned = connection.execute(
        sa.text("SELECT count(*) FROM incidents WHERE submitted_from_community_id IS NULL")
    ).scalar_one()
    if unassigned:
        raise RuntimeError(
            "Cannot downgrade: incidents without a community source exist; "
            "preserve these records and keep this migration applied."
        )
    op.alter_column(
        "incidents",
        "submitted_from_community_id",
        existing_type=sa.Uuid(),
        nullable=False,
    )
