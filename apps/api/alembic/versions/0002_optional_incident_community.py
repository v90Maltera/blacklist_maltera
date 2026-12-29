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
    op.execute(
        "DELETE FROM incidents WHERE submitted_from_community_id IS NULL"
    )
    op.alter_column(
        "incidents",
        "submitted_from_community_id",
        existing_type=sa.Uuid(),
        nullable=False,
    )
