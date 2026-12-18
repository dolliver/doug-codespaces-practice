"""Calendar models: court/meeting events and rule-computed deadlines."""

from datetime import date

from sqlalchemy import Date, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import FirmScopedMixin, TimestampMixin


class CalendarEvent(FirmScopedMixin, TimestampMixin, Base):
    """A dated event on a matter (hearing, trial, meeting) in a jurisdiction.

    Deadlines can be derived from it via court rules; jurisdiction selects the rule set and holiday calendar.
    """

    __tablename__ = "calendar_event"

    id: Mapped[int] = mapped_column(primary_key=True)
    matter_id: Mapped[int] = mapped_column(ForeignKey("matter.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    kind: Mapped[str] = mapped_column(String(20), default="hearing")  # hearing | trial | meeting
    starts_on: Mapped[date] = mapped_column(Date)
    jurisdiction: Mapped[str] = mapped_column(String(20))
    location: Mapped[str | None] = mapped_column(String(300))

    deadlines: Mapped[list["Deadline"]] = relationship(back_populates="event")


class Deadline(FirmScopedMixin, TimestampMixin, Base):
    """A due date computed by a court rule (rule_code) from a trigger date in a jurisdiction.

    Optionally tied to the CalendarEvent that triggered it; status is open or done.
    """

    __tablename__ = "deadline"

    id: Mapped[int] = mapped_column(primary_key=True)
    matter_id: Mapped[int] = mapped_column(ForeignKey("matter.id"), index=True)
    event_id: Mapped[int | None] = mapped_column(ForeignKey("calendar_event.id"))
    title: Mapped[str] = mapped_column(String(300))
    rule_code: Mapped[str] = mapped_column(String(50))
    jurisdiction: Mapped[str] = mapped_column(String(20))
    trigger_date: Mapped[date] = mapped_column(Date)
    due_on: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(10), default="open")  # open | done

    event: Mapped[CalendarEvent | None] = relationship(back_populates="deadlines")
