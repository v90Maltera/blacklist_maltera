"""Merge the remaining schema branches and secure moderator assignments."""

from alembic import op

revision = "0010_merge_schema_heads"
down_revision = ("0009_optional_incident_community", "0003_community_alert_categories")
branch_labels = None
depends_on = None


def upgrade():
    # The API accesses this table through its trusted PostgreSQL connection.
    # Do not expose moderator assignments through Supabase's public Data API.
    op.execute("ALTER TABLE incident_assignments ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON TABLE incident_assignments FROM anon, authenticated, PUBLIC")


def downgrade():
    op.execute("GRANT ALL ON TABLE incident_assignments TO anon, authenticated")
    op.execute("ALTER TABLE incident_assignments DISABLE ROW LEVEL SECURITY")
