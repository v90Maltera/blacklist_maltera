"""Initial BLACKLIST NETWORK schema (kept frozen before later migrations)."""
from alembic import op
from sqlalchemy import MetaData
from app.models import Base

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    legacy = MetaData()
    for table in Base.metadata.sorted_tables:
        if table.name == "incident_assignments":
            continue
        table.to_metadata(legacy)
    # These fields belong to later migrations; keep a fresh install identical
    # to a database that already applied revision 0001.
    communities = legacy.tables["communities"]
    if "alert_categories" in communities.c:
        communities._columns.remove(communities.c.alert_categories)
    legacy.create_all(bind=op.get_bind())


def downgrade():
    Base.metadata.drop_all(bind=op.get_bind())
