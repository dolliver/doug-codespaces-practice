from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampMixin


class Firm(TimestampMixin, Base):
    __tablename__ = "firm"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    country: Mapped[str] = mapped_column(String(2), default="US")
    locale: Mapped[str] = mapped_column(String(10), default="en_US")
    jurisdiction: Mapped[str] = mapped_column(String(20), default="US-FED")
    payment_terms_days: Mapped[int] = mapped_column(default=30)
