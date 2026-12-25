"""Index timestamp columns used by scheduled data retention."""
from alembic import op
import sqlalchemy as sa

revision = "0005_retention_indexes"
down_revision = "0004_privacy_requests"
branch_labels = None
depends_on = None

INDEXES = (
    ("community_account_observations", "ix_observation_last_seen_at", ["last_seen_at"]),
    ("rate_limit_events", "ix_rate_limit_created_at", ["created_at"]),
    ("evidence_metadata", "ix_evidence_created_at", ["created_at"]),
)


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table, name, columns in INDEXES:
        if not inspector.has_table(table):
            continue
        existing = {item["name"] for item in sa.inspect(bind).get_indexes(table)}
        if name not in existing:
            op.create_index(name, table, columns, unique=False)


def downgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    for table, name, _columns in reversed(INDEXES):
        if inspector.has_table(table):
            existing = {item["name"] for item in sa.inspect(bind).get_indexes(table)}
            if name in existing:
                op.drop_index(name, table_name=table)
