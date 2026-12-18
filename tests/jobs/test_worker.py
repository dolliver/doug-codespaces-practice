from datetime import date, datetime, timedelta, timezone

from sqlalchemy import update
from sqlalchemy.orm import sessionmaker

from app.jobs import worker
from app.jobs.queue import enqueue
from app.jobs.worker import _claim, _due_jobs, run_pending
from app.models import Job, Notification
from app.models.base import utcnow
from app.services import invoice_service
from tests.conftest import DANA_OWNER, US_FIRM, as_user
from tests.factories import make_matter, make_time

FAR_FUTURE = datetime(2100, 1, 1, tzinfo=timezone.utc)


def _overdue_invoice(session):
    owner = as_user(session, DANA_OWNER)
    m = make_matter(session, US_FIRM, 1)
    make_time(session, m, DANA_OWNER, hours=1, rate=100)
    session.commit()
    inv = invoice_service.issue(session, owner, invoice_service.create_draft(session, owner, m.id).id)
    inv.due_on = date.today() - timedelta(days=10)
    session.commit()
    return inv


def test_reminder_creates_notification_and_next_step(session):
    inv = _overdue_invoice(session)
    stats = run_pending(session, now=FAR_FUTURE)
    assert stats["done"] >= 1
    note = session.query(Notification).one()
    assert note.recipient == "legal@acme.test"
    assert inv.number in note.subject
    steps = sorted(j.payload["step"] for j in session.query(Job).filter_by(kind="invoice_reminder"))
    assert steps == [0, 1]


def test_paid_invoice_gets_no_reminder(session):
    inv = _overdue_invoice(session)
    inv.status = "paid"
    session.commit()
    run_pending(session, now=FAR_FUTURE)
    assert session.query(Notification).count() == 0


def test_unknown_job_kind_fails_after_max_attempts(session):
    job = enqueue(session, firm_id=US_FIRM, kind="does_not_exist", payload={})
    session.commit()
    for i in range(3):
        run_pending(session, now=FAR_FUTURE + timedelta(hours=i))
    session.refresh(job)
    assert job.status == "failed"
    assert job.attempts == 3


def test_two_workers_with_same_batch_send_one_reminder(session, engine, monkeypatch):
    """Issue 15: replicas that fetch the same queued job must not both run it."""
    inv = _overdue_invoice(session)
    other = sessionmaker(bind=engine, expire_on_commit=False)()
    stale_batch = _due_jobs(other, FAR_FUTURE, 10)  # worker B fetches before worker A runs
    assert len(stale_batch) == 1

    run_pending(session, now=FAR_FUTURE)  # worker A runs the job and commits
    monkeypatch.setattr(worker, "_due_jobs", lambda *_: stale_batch)
    stats_b = run_pending(other, now=FAR_FUTURE)  # worker B continues with its stale batch
    other.close()

    assert stats_b["done"] == 0
    assert session.query(Notification).filter_by(related_id=inv.id).count() == 1
    steps = sorted(j.payload["step"] for j in session.query(Job).filter_by(kind="invoice_reminder"))
    assert steps == [0, 1]


def test_retried_job_goes_back_to_queued(session):
    job = enqueue(session, firm_id=US_FIRM, kind="does_not_exist", payload={})
    session.commit()
    stats = run_pending(session, now=FAR_FUTURE)
    session.refresh(job)
    assert stats["retried"] == 1
    assert job.status == "queued"


def _claimed_ago(session, job, minutes):
    """Simulate a worker that claimed the job `minutes` ago and then stopped without finishing it."""
    assert _claim(session, job)
    session.execute(update(Job).where(Job.id == job.id).values(updated_at=utcnow() - timedelta(minutes=minutes)))
    session.commit()
    session.refresh(job)
    assert job.status == "running"


def test_stale_running_job_is_requeued_and_runs_once(session):
    """A job left in `running` by a stopped worker goes back to the queue after the timeout."""
    inv = _overdue_invoice(session)
    job = session.query(Job).filter_by(kind="invoice_reminder").one()
    _claimed_ago(session, job, minutes=16)

    stats = run_pending(session, now=FAR_FUTURE)
    session.refresh(job)
    assert stats["done"] >= 1
    assert job.status == "done"
    assert job.attempts == 2  # the interrupted run counts as an attempt
    assert session.query(Notification).filter_by(related_id=inv.id).count() == 1

    again = run_pending(session)  # real clock: the next reminder step is not due, the recovered job is finished
    assert again == {"done": 0, "failed": 0, "retried": 0}
    assert session.query(Notification).filter_by(related_id=inv.id).count() == 1


def test_fresh_running_job_is_left_alone(session):
    """A claim younger than the timeout belongs to a live worker, even if the row itself is old."""
    _overdue_invoice(session)
    job = session.query(Job).filter_by(kind="invoice_reminder").one()
    session.execute(update(Job).where(Job.id == job.id).values(updated_at=utcnow() - timedelta(days=2)))
    session.commit()
    assert _claim(session, job)  # the claim itself must restart the clock

    stats = run_pending(session, now=FAR_FUTURE)
    session.refresh(job)
    assert stats == {"done": 0, "failed": 0, "retried": 0}
    assert job.status == "running"
    assert session.query(Notification).count() == 0


def test_stale_running_job_out_of_attempts_fails_instead_of_looping(session):
    job = enqueue(session, firm_id=US_FIRM, kind="invoice_reminder", payload={"invoice_id": 0, "step": 0})
    session.commit()
    for _ in range(3):  # three workers in a row stop while holding the job
        _claimed_ago(session, job, minutes=16)
        run_pending(session, now=utcnow() - timedelta(days=1))  # only the recovery step: nothing is due yet
        session.refresh(job)
        if job.status != "queued":
            break
    assert job.status == "failed"
    assert job.attempts == 3
    assert "stopped" in job.last_error
