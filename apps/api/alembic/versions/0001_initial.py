"""Initial BLACKLIST NETWORK schema (frozen before incremental migrations)."""
from alembic import op
from sqlalchemy import MetaData, Table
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
        if table.name == "communities":
            # Rebuild this one table without the column introduced by revision 0003.
            # Copying the columns preserves PK/unique/index flags without mutating
            # the application's live SQLAlchemy Table object.
            Table(
                table.name,
                legacy,
                *[column._copy() for column in table.columns if column.name != "alert_categories"],
            )
        else:
            table.to_metadata(legacy)
    return legacy


def upgrade():
    _legacy_metadata().create_all(bind=op.get_bind())


def downgrade():
    _legacy_metadata().drop_all(bind=op.get_bind())
