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
    event = EventRepository(session, current.firm_id).get(event_id)
    if event is None:
        raise NotFound("event not found")
    get_matter(session, current, event.matter_id)
    return event


def update_event(session: Session, current: CurrentUser, event_id: int, data) -> CalendarEvent:
    event = get_event(session, current, event_id)
    changes = data.model_dump(exclude_unset=True)
    old_starts_on = event.starts_on
    for field, value in changes.items():
        setattr(event, field, value)
    audit_service.record(session, current, "event.updated", "calendar_event", event.id, fields=sorted(changes))
    if event.starts_on is not None and event.starts_on != old_starts_on:
        # Deadlines derived from the event follow it, in the same transaction as the move.
        deadline_service.recalculate_for_event(session, current, event)
    session.commit()
    session.refresh(event)
    return event


def list_events(session: Session, current: CurrentUser, matter_id: int) -> list[CalendarEvent]:
    matter = get_matter(session, current, matter_id)
    return EventRepository(session, current.firm_id).list(matter_id=matter.id)


def event_deadlines(session: Session, current: CurrentUser, event_id: int):
    event = get_event(session, current, event_id)
    return DeadlineRepository(session, current.firm_id).for_event(event.id)
