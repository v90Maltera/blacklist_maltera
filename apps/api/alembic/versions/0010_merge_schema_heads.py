"""Merge the remaining schema branches and lock down direct Data API access."""

from alembic import op

revision = "0010_merge_schema_heads"
down_revision = ("0009_optional_incident_community", "0003_community_alert_categories")
branch_labels = None
depends_on = None


def upgrade():
    # The API accesses these tables through its trusted PostgreSQL connection.
    # The browser must use the API, not Supabase's direct Data API.
    op.execute("ALTER TABLE incident_assignments ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated")
    op.execute("REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated")


def downgrade():
    # Do not restore broad Data API privileges as part of a schema rollback.
    op.execute("ALTER TABLE incident_assignments DISABLE ROW LEVEL SECURITY")
