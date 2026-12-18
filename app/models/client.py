"""Client model."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import FirmScopedMixin, TimestampMixin


class Client(FirmScopedMixin, TimestampMixin, Base):
    """A person or company the firm represents; owns matters and trust balances.

    locale (optional) overrides the firm locale for client-facing messages.
    """

    __tablename__ = "client"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(10), default="person")  # person | company
    locale: Mapped[str | None] = mapped_column(String(10))
