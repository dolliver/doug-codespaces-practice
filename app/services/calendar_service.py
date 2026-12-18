from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.config import settings
from app.core.errors import NotFound, ValidationFailed
from app.models import CalendarEvent
from app.repositories.calendar import DeadlineRepository, EventRepository
from app.repositories.firms import get_firm
from app.services import audit_service, deadline_service
from app.services.matter_service import get_matter


# Creates a calendar event on a matter the user can access, defaulting the jurisdiction to the firm's
# and rejecting unsupported ones. Rule-driven deadlines are generated and audited in the same commit
# so an event never exists without its standard deadlines.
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


# Loads one firm-scoped event or raises NotFound. The extra get_matter call is only there for its
# access check, so events on matters the user cannot see look like they do not exist.
def get_event(session: Session, current: CurrentUser, event_id: int) -> CalendarEvent:
    event = EventRepository(session, current.firm_id).get(event_id)
    if event is None:
        raise NotFound("event not found")
    get_matter(session, current, event.matter_id)
    return event


# Applies only the fields the client actually sent (exclude_unset) to an accessible event and audits
# the changed field names. Note it does not recompute the deadlines hanging off the event.
def update_event(session: Session, current: CurrentUser, event_id: int, data) -> CalendarEvent:
    event = get_event(session, current, event_id)
    changes = data.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(event, field, value)
    audit_service.record(session, current, "event.updated", "calendar_event", event.id, fields=sorted(changes))
    session.commit()
    session.refresh(event)
    return event


# Lists the events of one matter. Goes through get_matter first so the matter access check runs
# before any event is returned.
def list_events(session: Session, current: CurrentUser, matter_id: int) -> list[CalendarEvent]:
    matter = get_matter(session, current, matter_id)
    return EventRepository(session, current.firm_id).list(matter_id=matter.id)


# Returns the deadlines linked to an event. Reuses get_event so the event's existence and the
# matter access check are enforced before deadlines are exposed.
def event_deadlines(session: Session, current: CurrentUser, event_id: int):
    event = get_event(session, current, event_id)
    return DeadlineRepository(session, current.firm_id).for_event(event.id)
