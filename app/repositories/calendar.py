"""Repositories for court/calendar events and computed deadlines (firm-scoped)."""

from datetime import date

from app.models import CalendarEvent, Deadline
from app.repositories.base import FirmRepository


class EventRepository(FirmRepository[CalendarEvent]):
    """Firm-scoped access to calendar events (hearings, trials, meetings)."""

    model = CalendarEvent


class DeadlineRepository(FirmRepository[Deadline]):
    """Firm-scoped access to deadlines computed from jurisdiction rules."""

    model = Deadline

    def open_between(self, start: date, end: date) -> list[Deadline]:
        """Return this firm's open deadlines due in [start, end] inclusive, soonest first.

        Used for upcoming-deadline views and reminder jobs; missed deadlines are a malpractice risk.
        """
        stmt = (
            self.query()
            .where(Deadline.status == "open", Deadline.due_on >= start, Deadline.due_on <= end)
            .order_by(Deadline.due_on, Deadline.id)
        )
        return list(self.session.scalars(stmt))

    def for_event(self, event_id: int) -> list[Deadline]:
        """Return this firm's deadlines derived from the given calendar event.

        Used to recompute or clean up deadlines when the event moves.
        """
        return list(self.session.scalars(self.query().where(Deadline.event_id == event_id)))
