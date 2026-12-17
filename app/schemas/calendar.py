from datetime import date

from pydantic import BaseModel

from app.schemas.common import ORMModel


class EventIn(BaseModel):
    title: str
    kind: str = "hearing"
    starts_on: date
    jurisdiction: str | None = None
    location: str | None = None


class EventUpdate(BaseModel):
    title: str | None = None
    starts_on: date | None = None
    location: str | None = None


class EventOut(ORMModel):
    id: int
    matter_id: int
    title: str
    kind: str
    starts_on: date
    jurisdiction: str
    location: str | None


class DeadlineIn(BaseModel):
    rule_code: str
    trigger_date: date
    title: str | None = None
    jurisdiction: str | None = None


class DeadlineOut(ORMModel):
    id: int
    matter_id: int
    event_id: int | None
    title: str
    rule_code: str
    jurisdiction: str
    trigger_date: date
    due_on: date
    status: str
