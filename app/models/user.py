"""User model and firm roles."""

import enum

from sqlalchemy import Enum, Float, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import FirmScopedMixin, TimestampMixin


class Role(str, enum.Enum):
    """Firm role used for permission checks: owner > lawyer > staff."""

    OWNER = "owner"
    LAWYER = "lawyer"
    STAFF = "staff"


class User(FirmScopedMixin, TimestampMixin, Base):
    """A person who works at the firm (lawyer or staff) and can log time.

    default_rate is the hourly rate when no MatterRate override exists; email has no unique constraint.
    """

    __tablename__ = "user"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(200))
    role: Mapped[Role] = mapped_column(Enum(Role), default=Role.LAWYER)
    default_rate: Mapped[float] = mapped_column(Float, default=0.0)
    active: Mapped[bool] = mapped_column(default=True)
