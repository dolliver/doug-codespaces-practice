"""Request/response schemas for calendar events and deadlines."""

from datetime import date

from pydantic import BaseModel

from app.schemas.common import ORMModel


class EventIn(BaseModel):
    """Request to create a calendar event; jurisdiction falls back to the firm's when omitted."""

    title: str
    kind: str = "hearing"
    starts_on: date
    jurisdiction: str | None = None
    location: str | None = None


class EventUpdate(BaseModel):
    """Partial update of an event; omitted fields are unchanged. Kind and jurisdiction cannot change."""

    title: str | None = None
    starts_on: date | None = None
    location: str | None = None


class EventOut(ORMModel):
    """Calendar event as returned by the API."""

    id: int
    matter_id: int
    title: str
    kind: str
    starts_on: date
    jurisdiction: str
    location: str | None


class DeadlineIn(BaseModel):
    """Request to compute a deadline from a court rule and trigger date.

    due_on is not accepted; it is computed from rule_code in the (optional, else firm) jurisdiction.
    """

    rule_code: str
    trigger_date: date
    title: str | None = None
    jurisdiction: str | None = None


class DeadlineOut(ORMModel):
    """Deadline as returned by the API, including the computed due date."""

    id: int
    matter_id: int
    event_id: int | None
    title: str
    rule_code: str
    jurisdiction: str
    trigger_date: date
    due_on: date
    status: str
