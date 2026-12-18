from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey
from sqlalchemy.orm import Mapped, declared_attr, mapped_column


# Returns the current time as a timezone-aware UTC datetime.
# Used as the column default/onupdate callable in TimestampMixin so timestamps are evaluated per row.
def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class FirmScopedMixin:
    """Every tenant-owned table carries firm_id."""

    # Declares the firm_id foreign key column on every model that inherits this mixin.
    # It is a declared_attr because each table needs its own Column object; indexed and non-nullable
    # since tenant-owned rows are always filtered by firm.
    @declared_attr
    def firm_id(cls) -> Mapped[int]:
        return mapped_column(ForeignKey("firm.id"), index=True, nullable=False)
