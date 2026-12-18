"""Process queued jobs.

    python -m app.jobs.worker          # loop forever
    python -m app.jobs.worker --once   # one batch, then exit
"""

import argparse
import logging
import time as _time
import traceback
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import SessionLocal
from app.jobs.handlers import HANDLERS
from app.models import Job
from app.models.base import utcnow

logger = logging.getLogger("ledgerly.worker")


def _due_jobs(session: Session, now: datetime, limit: int) -> list[Job]:
    """Return up to `limit` queued jobs whose `run_after` has passed, oldest first.

    Plain SELECT with no row lock or claim step: concurrent workers can pick the same jobs (see issue 15).
    """
    stmt = (
        select(Job)
        .where(Job.status == "queued", Job.run_after <= now)
        .order_by(Job.run_after, Job.id)
        .limit(limit)
    )
    return list(session.scalars(stmt))


def run_pending(session: Session, now: datetime | None = None, limit: int | None = None) -> dict:
    """Run one batch of due jobs and return counts of done / failed / retried.

    Each job commits on its own: success marks it done; an exception rolls back the handler's writes,
    records the error and either retries with linear backoff (5 min x attempts) or fails at job_max_attempts.
    """
    now = now or utcnow()
    stats = {"done": 0, "failed": 0, "retried": 0}
    for job in _due_jobs(session, now, limit or settings.job_batch_size):
        fn = HANDLERS.get(job.kind)
        job.attempts += 1
        attempts = job.attempts
        try:
            if fn is None:
                raise RuntimeError(f"no handler for {job.kind}")
            fn(session, job)
            job.status = "done"
            job.finished_at = utcnow()
            session.commit()
            stats["done"] += 1
        except Exception as exc:  # noqa: BLE001
            session.rollback()
            job = session.get(Job, job.id)
            job.attempts = attempts  # rollback undid the increment; keep the attempt counted
            job.last_error = "".join(traceback.format_exception_only(exc)).strip()
            if job.attempts >= settings.job_max_attempts:
                job.status = "failed"
                stats["failed"] += 1
            else:
                job.run_after = now + timedelta(minutes=5 * job.attempts)
                stats["retried"] += 1
            session.commit()
            logger.warning("job %s (%s) failed: %s", job.id, job.kind, job.last_error)
    return stats


def main() -> None:
    """CLI entry point: poll for due jobs every `--interval` seconds, or one batch with `--once`."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--interval", type=float, default=5.0)
    args = parser.parse_args()
    logging.basicConfig(level=settings.log_level)
    while True:
        with SessionLocal() as session:
            stats = run_pending(session)
        if any(stats.values()):
            logger.info("batch %s", stats)
        if args.once:
            break
        _time.sleep(args.interval)


if __name__ == "__main__":
    main()
