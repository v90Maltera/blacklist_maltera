"""Index the optional community foreign key used by moderation filters."""

from alembic import op

revision = "0011_incident_community_index"
down_revision = "0010_merge_schema_heads"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "ix_incidents_submitted_from_community_id",
        "incidents",
        ["submitted_from_community_id"],
    )


def downgrade():
    op.drop_index("ix_incidents_submitted_from_community_id", table_name="incidents")
