from datetime import date, datetime, timedelta, timezone

from app.jobs.queue import enqueue
from app.jobs.worker import run_pending
from app.models import Job, Notification
from app.services import invoice_service
from tests.conftest import DANA_OWNER, US_FIRM, as_user
from tests.factories import make_matter, make_time

FAR_FUTURE = datetime(2100, 1, 1, tzinfo=timezone.utc)


# Helper: issues an invoice for a new matter, then moves its due date 10 days into the past.
# Reminder jobs only act on overdue invoices, so the tests need one without waiting for real time.
def _overdue_invoice(session):
    owner = as_user(session, DANA_OWNER)
    m = make_matter(session, US_FIRM, 1)
    make_time(session, m, DANA_OWNER, hours=1, rate=100)
    session.commit()
    inv = invoice_service.issue(session, owner, invoice_service.create_draft(session, owner, m.id).id)
    inv.due_on = date.today() - timedelta(days=10)
    session.commit()
    return inv


# Runs the worker and checks a reminder notification went to the client and step 1 was queued.
# Reminders escalate in steps, each run scheduling the next.
def test_reminder_creates_notification_and_next_step(session):
    inv = _overdue_invoice(session)
    stats = run_pending(session, now=FAR_FUTURE)
    assert stats["done"] >= 1
    note = session.query(Notification).one()
    assert note.recipient == "legal@acme.test"
    assert inv.number in note.subject
    steps = sorted(j.payload["step"] for j in session.query(Job).filter_by(kind="invoice_reminder"))
    assert steps == [0, 1]


# Marks the invoice paid before running the worker and expects no notification.
# Clients must not be chased for invoices they have already paid.
def test_paid_invoice_gets_no_reminder(session):
    inv = _overdue_invoice(session)
    inv.status = "paid"
    session.commit()
    run_pending(session, now=FAR_FUTURE)
    assert session.query(Notification).count() == 0


# Queues a job with no handler and runs the worker three times; expects status failed after 3 attempts.
# Bad jobs must stop retrying eventually instead of looping forever.
def test_unknown_job_kind_fails_after_max_attempts(session):
    job = enqueue(session, firm_id=US_FIRM, kind="does_not_exist", payload={})
    session.commit()
    for i in range(3):
        run_pending(session, now=FAR_FUTURE + timedelta(hours=i))
    session.refresh(job)
    assert job.status == "failed"
    assert job.attempts == 3
