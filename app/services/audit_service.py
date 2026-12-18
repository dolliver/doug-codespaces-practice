"""Audit trail. Callers add the event in the same transaction as the change."""

from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.models import AuditEvent


def record(
    session: Session,
    current: CurrentUser,
    action: str,
    entity_type: str,
    entity_id: int,
    **details,
) -> AuditEvent:
    """Add an AuditEvent for the caller's firm and user to the session; does not commit.

    The audit trail is a compliance requirement: callers add the event in the same transaction as the change,
    so the change and its event are committed (or rolled back) together.
    """
    event = AuditEvent(
        firm_id=current.firm_id,
        actor_id=current.id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
    )
    session.add(event)
    return event
