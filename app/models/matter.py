"""Matter models: the legal case, its ethical-wall access list and rate overrides."""

import enum
from datetime import date

from sqlalchemy import Date, Enum, Float, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import FirmScopedMixin, TimestampMixin
from app.models.client import Client
from app.models.user import User


class MatterStatus(str, enum.Enum):
    """Lifecycle of a matter: open, pending, closed."""

    OPEN = "open"
    PENDING = "pending"
    CLOSED = "closed"


class AccessMode(str, enum.Enum):
    """Ethical-wall entry type: explicitly allow or block a user on a matter."""

    ALLOW = "allow"
    BLOCK = "block"


class Matter(FirmScopedMixin, TimestampMixin, Base):
    """A legal case/engagement for one client; the unit that time, documents and invoices hang off.

    restricted=True turns on the ethical wall, so access is governed by MatterAccess entries.
    """

    __tablename__ = "matter"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("client.id"))
    title: Mapped[str] = mapped_column(String(300))
    status: Mapped[MatterStatus] = mapped_column(Enum(MatterStatus), default=MatterStatus.OPEN)
    practice_area: Mapped[str | None] = mapped_column(String(100))
    responsible_lawyer_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    restricted: Mapped[bool] = mapped_column(default=False)
    opened_on: Mapped[date] = mapped_column(Date)
    closed_on: Mapped[date | None] = mapped_column(Date)

    client: Mapped[Client] = relationship()
    responsible_lawyer: Mapped[User | None] = relationship()


class MatterAccess(FirmScopedMixin, Base):
    """One allow/block entry for a user on a matter (ethical wall).

    The unique constraint includes mode, so the DB alone allows both allow and block for the same user;
    MatterRepository.set_access keeps it to one entry.
    """

    __tablename__ = "matter_access"
    __table_args__ = (UniqueConstraint("matter_id", "user_id", "mode"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    matter_id: Mapped[int] = mapped_column(ForeignKey("matter.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    mode: Mapped[AccessMode] = mapped_column(Enum(AccessMode))


class MatterRate(FirmScopedMixin, Base):
    """Rate override for one user on one matter."""

    __tablename__ = "matter_rate"
    __table_args__ = (UniqueConstraint("matter_id", "user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    matter_id: Mapped[int] = mapped_column(ForeignKey("matter.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    rate: Mapped[float] = mapped_column(Float)
