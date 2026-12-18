from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_session
from app.repositories.firms import get_firm
from app.rules.deadline_rules import RULES
from app.schemas.calendar import DeadlineIn, DeadlineOut, EventIn, EventOut, EventUpdate
from app.services import calendar_service, deadline_service

router = APIRouter(tags=["calendar"])


# Creates a calendar event (e.g. a hearing) on a matter; responds 201 with the new event.
# Thin HTTP wrapper: all the work is delegated to calendar_service.create_event.
@router.post("/matters/{matter_id}/events", response_model=EventOut, status_code=201)
def create_event(matter_id: int, body: EventIn, current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    return calendar_service.create_event(session, current, matter_id, body)


# Lists the calendar events attached to one matter.
# Delegates to calendar_service.list_events, passing the current user along with the matter id.
@router.get("/matters/{matter_id}/events", response_model=list[EventOut])
def list_events(matter_id: int, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    return calendar_service.list_events(session, current, matter_id)


# Partially updates an existing event (PATCH) from an EventUpdate body.
# Delegates to calendar_service.update_event, which owns the update logic for the event.
@router.patch("/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, body: EventUpdate, current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    return calendar_service.update_event(session, current, event_id, body)


# Returns the deadlines linked to a given calendar event.
# Lets a client see what hangs off an event; the lookup itself lives in calendar_service.
@router.get("/events/{event_id}/deadlines", response_model=list[DeadlineOut])
def event_deadlines(event_id: int, current: CurrentUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    return calendar_service.event_deadlines(session, current, event_id)


# Creates a deadline on a matter from a DeadlineIn body; responds 201.
# Delegates to deadline_service.create_deadline rather than computing anything in the route.
@router.post("/matters/{matter_id}/deadlines", response_model=DeadlineOut, status_code=201)
def create_deadline(matter_id: int, body: DeadlineIn, current: CurrentUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    return deadline_service.create_deadline(session, current, matter_id, body)


# Lists all deadlines of one matter, open and done, soonest first.
# Same access rules as opening the matter; the work is done by deadline_service.list_for_matter.
@router.get("/matters/{matter_id}/deadlines", response_model=list[DeadlineOut])
def list_matter_deadlines(matter_id: int, current: CurrentUser = Depends(get_current_user),
                          session: Session = Depends(get_session)):
    return deadline_service.list_for_matter(session, current, matter_id)


# Lists deadlines coming up within the next `days` days (default 14).
# Backs a 'what is due soon' view; the query is implemented in deadline_service.upcoming.
@router.get("/deadlines/upcoming", response_model=list[DeadlineOut])
def upcoming(days: int = 14, current: CurrentUser = Depends(get_current_user),
             session: Session = Depends(get_session)):
    return deadline_service.upcoming(session, current, days)


# Marks a deadline as completed and returns the updated deadline.
# Modelled as a POST action endpoint; the state change is done by deadline_service.complete.
@router.post("/deadlines/{deadline_id}/complete", response_model=DeadlineOut)
def complete(deadline_id: int, current: CurrentUser = Depends(get_current_user),
             session: Session = Depends(get_session)):
    return deadline_service.complete(session, current, deadline_id)


# Exposes the built-in deadline rule catalogue (RULES) as plain dicts so clients can show the options.
# Reads static rule data only: it takes no session and no current user, so it requires no auth.
@router.get("/deadlines/rules")
def list_rules():
    return [
        {"code": r.code, "title": r.title, "days": r.days, "counting": r.counting, "direction": r.direction,
         "jurisdictions": list(r.jurisdictions)}
        for r in RULES.values()
    ]


# Calculator: given a service date and a number of days, returns the computed response due date.
# Falls back to the caller's firm jurisdiction when none is passed, and echoes the inputs back
# next to due_on so the caller can see which jurisdiction was applied.
@router.get("/deadlines/response")
def response_deadline(served_on: date, days: int = 10, jurisdiction: str | None = None,
                      current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    jurisdiction = jurisdiction or get_firm(session, current.firm_id).jurisdiction
    due = deadline_service.response_deadline(served_on, days, jurisdiction)
    return {"served_on": served_on, "days": days, "jurisdiction": jurisdiction, "due_on": due}
