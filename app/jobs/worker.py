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


# Fetches up to `limit` queued jobs whose run_after has passed, oldest run_after first (id breaks ties).
# The deterministic ordering makes each batch process work in the order it became due.
def _due_jobs(session: Session, now: datetime, limit: int) -> list[Job]:
    stmt = (
        select(Job)
        .where(Job.status == "queued", Job.run_after <= now)
        .order_by(Job.run_after, Job.id)
        .limit(limit)
    )
    return list(session.scalars(stmt))


# Runs one batch of due jobs, committing after each job so one failure does not undo the others.
# On error it rolls back, reloads the job, restores the attempt count and records the error; the job is then
# marked failed at job_max_attempts or rescheduled 5 minutes * attempts later. Returns done/failed/retried.
def run_pending(session: Session, now: datetime | None = None, limit: int | None = None) -> dict:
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
            job.attempts = attempts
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


# CLI entry point: processes batches in a loop, sleeping --interval seconds between them.
# --once runs a single batch and exits; each batch gets its own short-lived session.
def main() -> None:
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
