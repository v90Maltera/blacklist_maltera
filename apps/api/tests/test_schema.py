from sqlalchemy import BigInteger, create_engine, inspect
from app.models import Base, Community, Incident

def test_schema_creates_all_core_tables():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    names = set(inspect(engine).get_table_names())
    assert {"communities","community_admins","community_account_observations","incidents","evidence_metadata","review_decisions","alert_deliveries","audit_events","rate_limit_events","network_role_assignments","privacy_requests"} <= names

def test_telegram_identifiers_use_64_bit_columns():
    assert isinstance(Community.__table__.c.telegram_chat_id.type, BigInteger)
    assert isinstance(Incident.__table__.c.telegram_user_id.type, BigInteger)
    assert isinstance(Incident.__table__.c.submitted_by_telegram_id.type, BigInteger)

def test_alert_delivery_has_idempotency_constraint():
    constraints = [c for c in Base.metadata.tables["alert_deliveries"].constraints if c.name == "uq_alert_idempotency"]
    assert len(constraints) == 1

def test_community_network_controls_default_to_enabled():
    columns = Community.__table__.c
    assert columns.network_enabled.default.arg is True
    assert columns.alerts_enabled.default.arg is True
    assert columns.observations_enabled.default.arg is True

def test_network_role_assignment_is_unique_per_telegram_user():
    constraints = [c for c in Base.metadata.tables["network_role_assignments"].constraints
        if c.name == "uq_network_role_user"]
    assert len(constraints) == 1

def test_privacy_request_schema_tracks_review_state():
    from app.models import PrivacyRequest
    columns = PrivacyRequest.__table__.c
    assert isinstance(columns.telegram_user_id.type, BigInteger)
    assert columns.status.default.arg == "pending"
    assert "reviewed_by_telegram_id" in columns
    assert "reviewed_at" in columns
