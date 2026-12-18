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


# Decorator factory that registers a function as the handler for a job kind in the HANDLERS table.
# The worker dispatches on job.kind through that table, so adding a job type is just decorating a function.
def handler(kind: str):
    # The actual decorator: stores fn under the captured kind and returns it unchanged.
    # Returning fn keeps the handler importable and callable directly, e.g. from tests.
    def register(fn):
        HANDLERS[kind] = fn
        return fn

    return register


# Creates a reminder Notification for an invoice that is still issued or partially paid, in the firm's locale.
# Silently skips missing/settled invoices and clients without an email, then schedules the next reminder step
# (due date plus the configured offset, 09:00 UTC) until the reminder_days_after_due list is exhausted.
@handler("invoice_reminder")
def send_invoice_reminder(session: Session, job: Job) -> None:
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


# Recomputes every open deadline of the job's firm, optionally limited to one calendar event via the payload.
# The work is delegated to deadline_service.recalculate using the event start as trigger; changes are counted
# only for logging.
@handler("recalculate_deadlines")
def recalculate_deadlines(session: Session, job: Job) -> None:
    """Recompute open deadlines, e.g. after a holiday calendar update."""
    stmt = select(Deadline).where(Deadline.firm_id == job.firm_id, Deadline.status == "open")
    if "event_id" in job.payload:
        stmt = stmt.where(Deadline.event_id == job.payload["event_id"])
    changed = 0
    for d in session.scalars(stmt):
        trigger = d.event.starts_on if d.event is not None else None
        if deadline_service.recalculate(session, d, trigger):
            changed += 1
    logger.info("recalculated deadlines firm=%s changed=%s", job.firm_id, changed)


# Handler that does nothing and therefore always succeeds.
# Gives the queue/worker a harmless job kind to exercise the dispatch path.
@handler("noop")
def noop(session: Session, job: Job) -> None:
    return None


# Returns the current local date.
# Wrapped in a function so callers have a single seam to replace when a fixed date is needed.
def today() -> date:
    return date.today()
