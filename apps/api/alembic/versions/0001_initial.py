"""Initial BLACKLIST NETWORK schema (frozen before incremental migrations)."""
from alembic import op
from sqlalchemy import MetaData
from app.models import Base

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def _legacy_metadata():
    legacy = MetaData()
    for table in Base.metadata.sorted_tables:
        if table.name == "incident_assignments":
            continue
        excluded = {"alert_categories"} if table.name == "communities" else set()
        table.to_metadata(
            legacy,
            include_columns=[column.name for column in table.columns if column.name not in excluded],
        )
    return legacy


def upgrade():
    _legacy_metadata().create_all(bind=op.get_bind())


def downgrade():
    _legacy_metadata().drop_all(bind=op.get_bind())
