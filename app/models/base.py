"""Shared column mixins: timestamps and firm (tenant) ownership."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.orm import Mapped, declared_attr, mapped_column


def utcnow() -> datetime:
    """Return the current time as a timezone-aware UTC datetime.

    Used as the column default so stored timestamps are never naive.
    """
    return datetime.now(timezone.utc)


class TimestampMixin:
    """Add created_at/updated_at columns maintained by the ORM (not by DB triggers).

    Bulk UPDATE statements bypass onupdate, so updated_at only changes on ORM flushes.
    """

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class FirmScopedMixin:
    """Every tenant-owned table carries firm_id."""

    @declared_attr
    def firm_id(cls) -> Mapped[int]:
        """Declare the non-null, indexed FK to firm.id on each subclass table.

        declared_attr is needed so every table gets its own Column instead of sharing one.
        """
        return mapped_column(ForeignKey("firm.id"), index=True, nullable=False)
