"""Enqueue background work. Jobs are rows in the `job` table."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Job
from app.models.base import utcnow


def enqueue(session: Session, *, firm_id: int, kind: str, payload: dict, run_after: datetime | None = None) -> Job:
    """Add a queued Job row to the session (runs now unless `run_after` is given); does not commit.

    Joining the caller's transaction means the job only exists if the business change that caused it
    commits. There is no idempotency key, so enqueuing the same work twice creates two jobs.
    """
    job = Job(firm_id=firm_id, kind=kind, payload=payload, run_after=run_after or utcnow())
    session.add(job)
    return job
