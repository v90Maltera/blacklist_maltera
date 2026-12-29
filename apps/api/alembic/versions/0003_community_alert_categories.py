"""Add per-community alert category preferences."""
from alembic import op
import sqlalchemy as sa

revision = "0003_community_alert_categories"
down_revision = "0002_incident_assignments"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "communities",
        sa.Column("alert_categories", sa.JSON(), server_default=sa.text("'[]'"), nullable=False),
    )


def downgrade():
    op.drop_column("communities", "alert_categories")
