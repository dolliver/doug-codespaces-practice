"""Calendar endpoints: matter events (hearings), court deadlines and the deadline rules catalogue.

Deadlines are computed per jurisdiction by app.rules.deadline_rules; missing one is malpractice risk.
"""

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_session
from app.repositories.firms import get_firm
from app.rules.deadline_rules import RULES
from app.schemas.calendar import DeadlineIn, DeadlineOut, EventIn, EventOut, EventUpdate
from app.services import calendar_service, deadline_service

router = APIRouter(tags=["calendar"])


@router.post("/matters/{matter_id}/events", response_model=EventOut, status_code=201)
def create_event(matter_id: int, body: EventIn, current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    """POST /matters/{matter_id}/events: add a calendar event (e.g. hearing) to a matter.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    calendar_service.create_event, which may derive rule-based deadlines.
    """
    return calendar_service.create_event(session, current, matter_id, body)


@router.get("/matters/{matter_id}/events", response_model=list[EventOut])
def list_events(matter_id: int, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    """GET /matters/{matter_id}/events: list a matter's calendar events.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    calendar_service.list_events.
    """
    return calendar_service.list_events(session, current, matter_id)


@router.patch("/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, body: EventUpdate, current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    """PATCH /events/{event_id}: change an event (e.g. move a hearing date).

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    calendar_service.update_event.
    """
    return calendar_service.update_event(session, current, event_id, body)


@router.get("/events/{event_id}/deadlines", response_model=list[DeadlineOut])
def event_deadlines(event_id: int, current: CurrentUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    """GET /events/{event_id}/deadlines: deadlines that were derived from an event.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    calendar_service.event_deadlines.
    """
    return calendar_service.event_deadlines(session, current, event_id)


@router.post("/matters/{matter_id}/deadlines", response_model=DeadlineOut, status_code=201)
def create_deadline(matter_id: int, body: DeadlineIn, current: CurrentUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    """POST /matters/{matter_id}/deadlines: create a deadline on a matter, manual or from a rule.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    deadline_service.create_deadline.
    """
    return deadline_service.create_deadline(session, current, matter_id, body)


@router.get("/deadlines/upcoming", response_model=list[DeadlineOut])
def upcoming(days: int = 14, current: CurrentUser = Depends(get_current_user),
             session: Session = Depends(get_session)):
    """GET /deadlines/upcoming?days=14: open deadlines of the caller's firm due within the window.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    deadline_service.upcoming.
    """
    return deadline_service.upcoming(session, current, days)


@router.post("/deadlines/{deadline_id}/complete", response_model=DeadlineOut)
def complete(deadline_id: int, current: CurrentUser = Depends(get_current_user),
             session: Session = Depends(get_session)):
    """POST /deadlines/{deadline_id}/complete: mark a deadline as done.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    deadline_service.complete.
    """
    return deadline_service.complete(session, current, deadline_id)


@router.get("/deadlines/rules")
def list_rules():
    """GET /deadlines/rules: static catalogue of deadline rules (days, counting, direction, jurisdictions).

    No auth headers needed: reference data only, no firm data is read.
    """
    return [
        {"code": r.code, "title": r.title, "days": r.days, "counting": r.counting, "direction": r.direction,
         "jurisdictions": list(r.jurisdictions)}
        for r in RULES.values()
    ]


@router.get("/deadlines/response")
def response_deadline(served_on: date, days: int = 10, jurisdiction: str | None = None,
                      current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    """GET /deadlines/response: compute a response due date from a service date without storing anything.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Falls back to the
    firm's jurisdiction; delegates to deadline_service.response_deadline.
    """
    jurisdiction = jurisdiction or get_firm(session, current.firm_id).jurisdiction
    due = deadline_service.response_deadline(served_on, days, jurisdiction)
    return {"served_on": served_on, "days": days, "jurisdiction": jurisdiction, "due_on": due}
