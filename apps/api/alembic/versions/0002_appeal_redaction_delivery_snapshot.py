"""Keep the reported account ID only until appeal corrections are delivered."""
from alembic import op
import sqlalchemy as sa

revision = "0002_appeal_redaction_delivery_snapshot"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "alert_deliveries",
        sa.Column("telegram_user_id_snapshot", sa.BigInteger(), nullable=True),
    )


def downgrade():
    op.drop_column("alert_deliveries", "telegram_user_id_snapshot")
