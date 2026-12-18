"""Audit trail. Callers add the event in the same transaction as the change."""

from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.models import AuditEvent


# Builds an AuditEvent for the acting user's firm and adds it to the session without committing.
# Left uncommitted on purpose so the audit row lands in the same transaction as the change it describes;
# any extra keyword arguments are stored verbatim as the event's details.
def record(
    session: Session,
    current: CurrentUser,
    action: str,
    entity_type: str,
    entity_id: int,
    **details,
) -> AuditEvent:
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
