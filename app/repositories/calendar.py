from collections.abc import Iterable
from datetime import date

from sqlalchemy import Select

from app.models import CalendarEvent, Deadline
from app.repositories.base import FirmRepository


class EventRepository(FirmRepository[CalendarEvent]):
    model = CalendarEvent


class DeadlineRepository(FirmRepository[Deadline]):
    model = Deadline

    # Open deadlines of this firm due within [start, end] inclusive, soonest first.
    # Supports agenda-style views of upcoming deadlines over a date window. When matter_ids is given
    # (a list or a SELECT of matter ids), only deadlines of those matters are returned.
    def open_between(self, start: date, end: date, matter_ids: Iterable[int] | Select | None = None) -> list[Deadline]:
        stmt = self.query().where(Deadline.status == "open", Deadline.due_on >= start, Deadline.due_on <= end)
        if matter_ids is not None:
            stmt = stmt.where(Deadline.matter_id.in_(matter_ids))
        return list(self.session.scalars(stmt.order_by(Deadline.due_on, Deadline.id)))

    # All of this firm's deadlines linked to one calendar event, regardless of status.
    # Lets callers find the deadlines derived from an event, e.g. when the event changes.
    def for_event(self, event_id: int) -> list[Deadline]:
        return list(self.session.scalars(self.query().where(Deadline.event_id == event_id)))
