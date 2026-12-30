"""Persist encrypted evidence payloads in the managed database."""

from alembic import op
import sqlalchemy as sa

revision = "0012_encrypted_evidence_blobs"
down_revision = "0011_incident_community_index"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "evidence_blobs",
        sa.Column("storage_key", sa.String(length=64), primary_key=True),
        sa.Column("payload", sa.LargeBinary(), nullable=False),
        sa.Column("media_type", sa.String(length=120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    )
    op.execute("ALTER TABLE public.evidence_blobs ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON TABLE public.evidence_blobs FROM anon, authenticated")


def downgrade():
    op.drop_table("evidence_blobs")
