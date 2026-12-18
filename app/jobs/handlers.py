"""Job handlers. Register with @handler("kind")."""

import logging
from collections.abc import Callable
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.i18n import t
from app.i18n.formatting import format_date, format_money
from app.jobs.queue import enqueue
from app.models import Client, Deadline, Firm, Invoice, Job, Matter, Notification
from app.models.billing import InvoiceStatus
from app.services import deadline_service

logger = logging.getLogger("ledgerly.jobs")
HANDLERS: dict[str, Callable[[Session, Job], None]] = {}


def handler(kind: str):
    """Decorator registering `fn` as the handler for jobs of `kind` in HANDLERS.

    The worker dispatches on `Job.kind`; registration happens at import, so this module must be imported.
    """

    def register(fn):
        """Store `fn` under `kind` (last registration wins) and return it unchanged."""
        HANDLERS[kind] = fn
        return fn

    return register


@handler("invoice_reminder")
def send_invoice_reminder(session: Session, job: Job) -> None:
    """Queue a localized overdue-reminder Notification for an unpaid invoice, then schedule the next step.

    Skips invoices that are paid/void or clients without email. Steps follow settings.reminder_days_after_due
    (days after due, sent at 09:00 UTC). Writes a Notification and may enqueue a Job; the worker commits.
    Note: see issue 15: nothing de-duplicates per invoice/step, so a job run twice sends twice.
    """
    invoice = session.get(Invoice, job.payload["invoice_id"])
    if invoice is None or invoice.status not in (InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID):
        return
    matter = session.get(Matter, invoice.matter_id)
    client = session.get(Client, matter.client_id)
    firm = session.get(Firm, invoice.firm_id)
    if not client.email:
        logger.warning("client %s has no email; skipping reminder", client.id)
        return

    loc = firm.locale
    session.add(
        Notification(
            firm_id=invoice.firm_id,
            recipient=client.email,
            subject=t("reminder.subject", loc, number=invoice.number),
            body=t(
                "reminder.body",
                loc,
                client=client.name,
                number=invoice.number,
                amount=format_money(invoice.balance_due, invoice.currency, loc),
                due=format_date(invoice.due_on, loc),
                firm=firm.name,
            ),
            related_type="invoice",
            related_id=invoice.id,
        )
    )
    session.flush()

    step = job.payload.get("step", 0) + 1
    if step < len(settings.reminder_days_after_due):
        when = invoice.due_on + timedelta(days=settings.reminder_days_after_due[step])
        enqueue(
            session,
            firm_id=invoice.firm_id,
            kind="invoice_reminder",
            payload={"invoice_id": invoice.id, "step": step},
            run_after=datetime.combine(when, time(9, 0), tzinfo=timezone.utc),
        )


@handler("recalculate_deadlines")
def recalculate_deadlines(session: Session, job: Job) -> None:
    """Recompute open deadlines, e.g. after a holiday calendar update.

    Scoped to the job's firm and optionally one calendar event (`payload.event_id`), the case meant for a
    hearing that moves. Delegates to deadline_service.recalculate; the worker commits.
    Note: see issue 10: nothing in app/ enqueues this job today, so it never runs on its own and deadlines
    are not recomputed when an event moves or a holiday calendar changes.
    """
    stmt = select(Deadline).where(Deadline.firm_id == job.firm_id, Deadline.status == "open")
    if "event_id" in job.payload:
        stmt = stmt.where(Deadline.event_id == job.payload["event_id"])
    changed = 0
    for d in session.scalars(stmt):
        trigger = d.event.starts_on if d.event is not None else None
        if deadline_service.recalculate(session, d, trigger):
            changed += 1
    logger.info("recalculated deadlines firm=%s changed=%s", job.firm_id, changed)


@handler("noop")
def noop(session: Session, job: Job) -> None:
    """Do nothing; used to test the queue/worker plumbing."""
    return None


def today() -> date:
    """Return today's date; a seam tests can patch to control "now" in handlers."""
    return date.today()
