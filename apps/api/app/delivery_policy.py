"""Delivery policy keeps corrections deliverable after community disconnects."""
from .models import IncidentStatus


def should_cancel_delivery(event_type: str, community, incident) -> bool:
    if community is None or incident is None:
        return True
    if event_type.startswith("approved"):
        return (
            not community.is_active
            or not community.network_enabled
            or not community.alerts_enabled
            or incident.status != IncidentStatus.approved
        )
    # Disputes, upheld decisions and revocations must reach every original
    # recipient even when the community has since disconnected or bot was removed.
    return False
