"""Keep the reported account ID only until appeal corrections are delivered."""
from alembic import op
import sqlalchemy as sa

revision = "0002_appeal_redaction_delivery_snapshot"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("alert_deliveries")}
    # The initial migration builds from current ORM metadata, so a fresh database
    # may already contain this column. Existing databases need it added here.
    if "telegram_user_id_snapshot" not in columns:
        op.add_column(
            "alert_deliveries",
            sa.Column("telegram_user_id_snapshot", sa.BigInteger(), nullable=True),
        )


def downgrade():
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("alert_deliveries")}
    if "telegram_user_id_snapshot" in columns:
        op.drop_column("alert_deliveries", "telegram_user_id_snapshot")
