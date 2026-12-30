"""Track the verified Telegram creator as the owner of each community."""

from alembic import op
import sqlalchemy as sa

revision = "0013_community_ownership"
down_revision = "0012_encrypted_evidence_blobs"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("communities", sa.Column("owner_telegram_id", sa.BigInteger(), nullable=True))
    op.create_index("ix_communities_owner_telegram_id", "communities", ["owner_telegram_id"])


def downgrade():
    op.drop_index("ix_communities_owner_telegram_id", table_name="communities")
    op.drop_column("communities", "owner_telegram_id")
