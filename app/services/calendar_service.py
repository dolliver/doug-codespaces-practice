"""Calendar events on a matter (hearings, meetings) and the rule-based deadlines they spawn."""

from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.config import settings
from app.core.errors import NotFound, ValidationFailed
from app.models import CalendarEvent
from app.repositories.calendar import DeadlineRepository, EventRepository
from app.repositories.firms import get_firm
from app.services import audit_service, deadline_service
from app.services.matter_service import get_matter


def create_event(session: Session, current: CurrentUser, matter_id: int, data) -> CalendarEvent:
    """Create a calendar event on a visible matter and generate its rule-based deadlines; commits.

    Jurisdiction defaults to the firm's and must be supported, because deadline rules are per jurisdiction.
    Writes an `event.created` audit event. Raises NotFound (matter) or ValidationFailed (jurisdiction).
    """
    matter = get_matter(session, current, matter_id)
    jurisdiction = data.jurisdiction or get_firm(session, current.firm_id).jurisdiction
    if jurisdiction not in settings.supported_jurisdictions:
        raise ValidationFailed(f"unsupported jurisdiction: {jurisdiction}")
    event = EventRepository(session, current.firm_id).add(
        CalendarEvent(
            matter_id=matter.id,
            title=data.title,
            kind=data.kind,
            starts_on=data.starts_on,
            jurisdiction=jurisdiction,
            location=data.location,
        )
    )
    deadline_service.deadlines_for_new_event(session, event)
    audit_service.record(session, current, "event.created", "calendar_event", event.id)
    session.commit()
    session.refresh(event)
    return event


def get_event(session: Session, current: CurrentUser, event_id: int) -> CalendarEvent:
    """Load an event in the caller's firm whose matter the caller may access, or raise NotFound.

    Firm scoping comes from the repository; the get_matter call enforces restricted-matter access.
    """
    event = EventRepository(session, current.firm_id).get(event_id)
    if event is None:
        raise NotFound("event not found")
    get_matter(session, current, event.matter_id)
    return event


def update_event(session: Session, current: CurrentUser, event_id: int, data) -> CalendarEvent:
    """Apply a partial update to an event and write an `event.updated` audit event; commits.

    Does not recalculate the deadlines hanging off the event when `starts_on` changes.
    Note: see issue 10.
    """
    event = get_event(session, current, event_id)
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(event, field, value)
    audit_service.record(session, current, "event.updated", "calendar_event", event.id, fields=sorted(changes))
    session.commit()
    session.refresh(event)
    return event


def list_events(session: Session, current: CurrentUser, matter_id: int) -> list[CalendarEvent]:
    """List the events of a matter the caller may access (raises NotFound otherwise)."""
    matter = get_matter(session, current, matter_id)
    return EventRepository(session, current.firm_id).list(matter_id=matter.id)


def event_deadlines(session: Session, current: CurrentUser, event_id: int):
    """List the deadlines generated from an event, after the firm and matter-access checks in get_event."""
    event = get_event(session, current, event_id)
    return DeadlineRepository(session, current.firm_id).for_event(event.id)
