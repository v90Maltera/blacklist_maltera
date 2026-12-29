"""Enable RLS on all application tables; access is through the trusted API only."""
from alembic import op

revision = "0008_enable_rls"
down_revision = "0007_category_catalog"
branch_labels = None
depends_on = None

TABLES = (
    "communities",
    "community_account_observations",
    "account_aliases",
    "incidents",
    "evidence_metadata",
    "review_decisions",
    "alert_deliveries",
    "audit_events",
    "community_admins",
    "rate_limit_events",
    "network_role_assignments",
    "privacy_requests",
    "category_definitions",
    "alembic_version",
)

def upgrade():
    for table in TABLES:
        op.execute(f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY')
    op.execute("UPDATE public.alembic_version SET version_num = '0008_enable_rls'")

def downgrade():
    # Keep tables private on downgrade; never re-expose user and evidence data.
    op.execute("UPDATE public.alembic_version SET version_num = '0007_category_catalog'")
