"""Process queued jobs.

    python -m app.jobs.worker          # loop forever
    python -m app.jobs.worker --once   # one batch, then exit
"""

import argparse
import logging
import time as _time
import traceback
from datetime import datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import SessionLocal
from app.jobs.handlers import HANDLERS
from app.models import Job
from app.models.base import utcnow

logger = logging.getLogger("ledgerly.worker")


def _due_jobs(session: Session, now: datetime, limit: int) -> list[Job]:
    stmt = (
        select(Job)
        .where(Job.status == "queued", Job.run_after <= now)
        .order_by(Job.run_after, Job.id)
        .limit(limit)
    )
    return list(session.scalars(stmt))


def _claim(session: Session, job: Job) -> bool:
    """Atomically move a job from queued to running; False if another worker got it first.

    The attempt is counted here, in the same statement, so a run that never finishes still counts.
    """
    result = session.execute(
        update(Job).where(Job.id == job.id, Job.status == "queued").values(status="running", attempts=Job.attempts + 1)
    )
    session.commit()
    if result.rowcount == 0:
        return False
    session.refresh(job)
    return True


def _recover_stale(session: Session) -> int:
    """Release jobs left in `running` by a worker that stopped before finishing them.

    A claim sets `updated_at`, so a job still `running` after the timeout has no live worker.
    Its handler's writes were never committed, so running it again repeats nothing. Uses the
    real clock (not the caller's `now`) because `updated_at` is written with the real clock.
    Each UPDATE is conditional on the row still being stale, so concurrent workers are safe.
    """
    cutoff = utcnow() - timedelta(minutes=settings.job_running_timeout_minutes)
    stale = update(Job).where(Job.status == "running", Job.updated_at < cutoff)
    error = f"worker stopped mid-job; no result after {settings.job_running_timeout_minutes} minutes"
    in_sql = {"synchronize_session": False}  # the WHERE is decided by the database, never from loaded objects
    failed = session.execute(
        stale.where(Job.attempts >= settings.job_max_attempts).values(status="failed", last_error=error),
        execution_options=in_sql,
    )
    requeued = session.execute(stale.values(status="queued", last_error=error), execution_options=in_sql)
    session.commit()
    session.expire_all()
    if failed.rowcount or requeued.rowcount:
        logger.warning(
            "stale running jobs: %s re-queued, %s failed (out of attempts)", requeued.rowcount, failed.rowcount
        )
    return requeued.rowcount


def run_pending(session: Session, now: datetime | None = None, limit: int | None = None) -> dict:
    now = now or utcnow()
    stats = {"done": 0, "failed": 0, "retried": 0}
    _recover_stale(session)
    for job in _due_jobs(session, now, limit or settings.job_batch_size):
        if not _claim(session, job):
            continue
        fn = HANDLERS.get(job.kind)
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
            job.last_error = "".join(traceback.format_exception_only(exc)).strip()
            if job.attempts >= settings.job_max_attempts:
                job.status = "failed"
                stats["failed"] += 1
            else:
                job.status = "queued"
                job.run_after = now + timedelta(minutes=5 * job.attempts)
                stats["retried"] += 1
            session.commit()
            logger.warning("job %s (%s) failed: %s", job.id, job.kind, job.last_error)
    return stats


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
