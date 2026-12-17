from datetime import datetime

from app.schemas.common import ORMModel


class AuditOut(ORMModel):
    id: int
    actor_id: int | None
    action: str
    entity_type: str
    entity_id: int
    details: dict
    created_at: datetime


class JobOut(ORMModel):
    id: int
    kind: str
    payload: dict
    status: str
    attempts: int
    run_after: datetime
    last_error: str | None
