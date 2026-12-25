from sqlalchemy import BigInteger, create_engine, inspect
from app.models import Base, Community, Incident

def test_schema_creates_all_core_tables():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    names = set(inspect(engine).get_table_names())
    assert {"communities","community_admins","community_account_observations","incidents","evidence_metadata","review_decisions","alert_deliveries","audit_events","rate_limit_events"} <= names

def test_telegram_identifiers_use_64_bit_columns():
    assert isinstance(Community.__table__.c.telegram_chat_id.type, BigInteger)
    assert isinstance(Incident.__table__.c.telegram_user_id.type, BigInteger)
    assert isinstance(Incident.__table__.c.submitted_by_telegram_id.type, BigInteger)

def test_alert_delivery_has_idempotency_constraint():
    constraints = [c for c in Base.metadata.tables["alert_deliveries"].constraints if c.name == "uq_alert_idempotency"]
    assert len(constraints) == 1
