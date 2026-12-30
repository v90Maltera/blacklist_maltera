"""Delivery policy preserves corrections without sending stale incident states."""
from .models import IncidentStatus


def should_cancel_delivery(event_type: str, community, incident) -> bool:
    if community is None or incident is None:
        return True
    if event_type.startswith("approved"):
        return (
            not community.is_active
            or not community.network_enabled
            or not community.alerts_enabled
            or bool(getattr(community, "alert_categories", None)) and incident.category not in getattr(community, "alert_categories", [])
            or incident.status != IncidentStatus.approved
        )
    # Corrections must reach original recipients even after disconnect, but a
    # superseded correction must not be sent after a newer decision.
    if event_type.startswith("disputed"):
        return incident.status != IncidentStatus.disputed
    if event_type.startswith("upheld"):
        return incident.status != IncidentStatus.approved
    if event_type.startswith("revoked"):
        return incident.status != IncidentStatus.revoked
    return False
