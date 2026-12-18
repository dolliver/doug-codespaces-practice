"""Response schemas for the audit trail and background jobs."""

from datetime import datetime

from app.schemas.common import ORMModel


class AuditOut(ORMModel):
    """Read-only view of an AuditEvent."""

    id: int
    actor_id: int | None
    action: str
    entity_type: str
    entity_id: int
    details: dict
    created_at: datetime


class JobOut(ORMModel):
    """Read-only view of a background Job, including its last error for debugging."""

    id: int
    kind: str
    payload: dict
    status: str
    attempts: int
    run_after: datetime
    last_error: str | None
