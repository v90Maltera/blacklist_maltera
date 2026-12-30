from types import SimpleNamespace

from app.delivery_policy import should_cancel_delivery
from app.models import IncidentStatus


def community(**overrides):
    values = {"is_active": True, "network_enabled": True, "alerts_enabled": True}
    values.update(overrides)
    return SimpleNamespace(**values)


def incident(status=IncidentStatus.approved, category="payment_fraud"):
    return SimpleNamespace(status=status, category=category)


def test_approved_alert_is_cancelled_for_disconnected_community():
    assert should_cancel_delivery("approved", community(network_enabled=False), incident())


def test_approved_alert_is_cancelled_when_incident_no_longer_approved():
    assert should_cancel_delivery("approved_join", community(), incident(IncidentStatus.disputed))


def test_revocation_is_deliverable_after_bot_is_removed():
    assert not should_cancel_delivery("revoked", community(is_active=False), incident(IncidentStatus.revoked))


def test_dispute_correction_is_deliverable_after_network_disconnect():
    assert not should_cancel_delivery("disputed", community(network_enabled=False), incident(IncidentStatus.disputed))


def test_missing_community_or_incident_is_cancelled():
    assert should_cancel_delivery("revoked", None, incident())
    assert should_cancel_delivery("approved", community(), None)


def test_approved_alert_respects_community_category_filter():
    assert should_cancel_delivery(
        "approved", community(alert_categories=["fraud"]), incident(category="payment_fraud")
    )
    assert not should_cancel_delivery(
        "approved", community(alert_categories=["fraud", "payment_fraud"]), incident(category="payment_fraud")
    )


def test_corrections_are_not_blocked_by_local_alert_preferences():
    inactive = community(is_active=False, network_enabled=False, alerts_enabled=False,
                         alert_categories=["other"])
    assert not should_cancel_delivery("disputed", inactive, incident(IncidentStatus.disputed))
    assert not should_cancel_delivery("upheld", inactive, incident(IncidentStatus.approved))
    assert not should_cancel_delivery("revoked", inactive, incident(IncidentStatus.revoked))


def test_superseded_corrections_are_cancelled():
    assert should_cancel_delivery("disputed", community(), incident(IncidentStatus.approved))
    assert should_cancel_delivery("upheld", community(), incident(IncidentStatus.revoked))
    assert should_cancel_delivery("revoked", community(), incident(IncidentStatus.approved))
