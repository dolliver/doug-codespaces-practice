"""Enqueue background work. Jobs are rows in the `job` table."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Job
from app.models.base import utcnow


# Adds a queued Job row for the firm to the session, runnable at run_after (defaults to now).
# It does not flush or commit, so the job is persisted atomically with the caller's own transaction.
def enqueue(session: Session, *, firm_id: int, kind: str, payload: dict, run_after: datetime | None = None) -> Job:
    job = Job(firm_id=firm_id, kind=kind, payload=payload, run_after=run_after or utcnow())
    session.add(job)
    return job
