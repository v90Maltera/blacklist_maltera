"""Allow owner-managed incident categories."""
from alembic import op
import sqlalchemy as sa

revision = "0007_category_catalog"
down_revision = "0006_account_aliases"
branch_labels = None
depends_on = None

DEFAULTS = [
    ("impersonation", "Имитация личности / проекта", "Выдача себя за другого человека или проект.", 10),
    ("payment_fraud", "Мошенничество с оплатой", "Обман при переводах и оплате.", 20),
    ("phishing", "Фишинг", "Кража аккаунтов и данных.", 30),
    ("fake_escrow", "Поддельный гарант", "Ложные гарантийные услуги.", 40),
    ("malicious_service", "Вредоносный сервис", "Вредоносные или обманные сервисы.", 50),
    ("other", "Другое", "Иные подтверждённые нарушения.", 100),
]

def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("category_definitions"):
        op.create_table(
            "category_definitions",
            sa.Column("code", sa.String(64), primary_key=True),
            sa.Column("label", sa.String(120), nullable=False),
            sa.Column("description", sa.Text(), nullable=False, server_default=""),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("requires_evidence", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="100"),
            sa.Column("created_by_telegram_id", sa.BigInteger(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        )
    columns = {c["name"]: c for c in sa.inspect(bind).get_columns("incidents")}
    if "category" in columns and getattr(columns["category"]["type"], "name", None) == "incident_category":
        op.execute("ALTER TABLE incidents ALTER COLUMN category TYPE VARCHAR(64) USING category::text")
        op.execute("DROP TYPE IF EXISTS incident_category")
    for code,label,description,sort_order in DEFAULTS:
        op.execute(sa.text("""INSERT INTO category_definitions
            (code,label,description,is_active,requires_evidence,sort_order)
            VALUES (:code,:label,:description,true,true,:sort_order)
            ON CONFLICT (code) DO NOTHING""").bindparams(code=code,label=label,description=description,sort_order=sort_order))

def downgrade():
    op.drop_table("category_definitions")
    # Keep incident.category as VARCHAR to avoid destructive conversion of custom category values.
