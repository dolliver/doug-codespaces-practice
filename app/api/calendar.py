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
    return calendar_service.create_event(session, current, matter_id, body)


@router.get("/matters/{matter_id}/events", response_model=list[EventOut])
def list_events(matter_id: int, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    return calendar_service.list_events(session, current, matter_id)


@router.patch("/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, body: EventUpdate, current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    return calendar_service.update_event(session, current, event_id, body)


@router.get("/events/{event_id}/deadlines", response_model=list[DeadlineOut])
def event_deadlines(event_id: int, current: CurrentUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    return calendar_service.event_deadlines(session, current, event_id)


@router.post("/matters/{matter_id}/deadlines", response_model=DeadlineOut, status_code=201)
def create_deadline(matter_id: int, body: DeadlineIn, current: CurrentUser = Depends(get_current_user),
                    session: Session = Depends(get_session)):
    return deadline_service.create_deadline(session, current, matter_id, body)


@router.get("/deadlines/upcoming", response_model=list[DeadlineOut])
def upcoming(days: int = 14, current: CurrentUser = Depends(get_current_user),
             session: Session = Depends(get_session)):
    return deadline_service.upcoming(session, current, days)


@router.post("/deadlines/{deadline_id}/complete", response_model=DeadlineOut)
def complete(deadline_id: int, current: CurrentUser = Depends(get_current_user),
             session: Session = Depends(get_session)):
    return deadline_service.complete(session, current, deadline_id)


@router.get("/deadlines/rules")
def list_rules():
    return [
        {"code": r.code, "title": r.title, "days": r.days, "counting": r.counting, "direction": r.direction,
         "jurisdictions": list(r.jurisdictions)}
        for r in RULES.values()
    ]


@router.get("/deadlines/response")
def response_deadline(served_on: date, days: int = 10, jurisdiction: str | None = None,
                      current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    jurisdiction = jurisdiction or get_firm(session, current.firm_id).jurisdiction
    due = deadline_service.response_deadline(served_on, days, jurisdiction)
    return {"served_on": served_on, "days": days, "jurisdiction": jurisdiction, "due_on": due}
