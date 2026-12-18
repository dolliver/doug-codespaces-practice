"""Audit trail model."""

from sqlalchemy import JSON, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import FirmScopedMixin, TimestampMixin


class AuditEvent(FirmScopedMixin, TimestampMixin, Base):
    """One recorded action by a user on an entity (who did what to which record, when).

    Law firms need an audit trail for trust and billing changes; services write these, the API only reads them.
    actor_id is nullable for system/job actions; entity is identified loosely by (entity_type, entity_id) with no FK.
    """

    __tablename__ = "audit_event"

    id: Mapped[int] = mapped_column(primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    action: Mapped[str] = mapped_column(String(100), index=True)
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[int] = mapped_column()
    details: Mapped[dict] = mapped_column(JSON, default=dict)
