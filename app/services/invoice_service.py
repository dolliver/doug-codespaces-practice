"""Invoice lifecycle: draft -> issued -> (partially) paid, or void."""

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.config import settings
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.core.permissions import require_role
from app.jobs.queue import enqueue
from app.models import Expense, Invoice, InvoiceLine, Payment, TimeEntry
from app.models.billing import InvoiceStatus
from app.models.user import Role
from app.repositories.billing import ExpenseRepository, InvoiceRepository, TimeEntryRepository
from app.repositories.firms import get_firm
from app.services import audit_service, trust_service
from app.services.matter_service import get_matter

PAYMENT_METHODS = {"card", "bank", "trust"}


def get_invoice(session: Session, current: CurrentUser, invoice_id: int) -> Invoice:
    invoice = InvoiceRepository(session, current.firm_id).get(invoice_id)
    if invoice is None:
        raise NotFound("invoice not found")
    get_matter(session, current, invoice.matter_id)
    return invoice


def list_invoices(session: Session, current: CurrentUser, matter_id: int) -> list[Invoice]:
    matter = get_matter(session, current, matter_id)
    return InvoiceRepository(session, current.firm_id).list(matter_id=matter.id)


def create_draft(session: Session, current: CurrentUser, matter_id: int) -> Invoice:
    """Build a draft invoice from the matter's unbilled time and expenses."""
    require_role(current, Role.OWNER, Role.LAWYER)
    matter = get_matter(session, current, matter_id)
    entries = TimeEntryRepository(session, current.firm_id).unbilled(matter.id)
    expenses = ExpenseRepository(session, current.firm_id).unbilled(matter.id)
    if not entries and not expenses:
        raise ValidationFailed("nothing to bill")

    invoice = InvoiceRepository(session, current.firm_id).add(
        Invoice(matter_id=matter.id, currency=settings.default_currency, status=InvoiceStatus.DRAFT)
    )
    for e in entries:
        session.add(_line_for_time(invoice, e))
    for x in expenses:
        session.add(_line_for_expense(invoice, x))
    session.flush()
    _recalculate_totals(invoice)

    audit_service.record(session, current, "invoice.drafted", "invoice", invoice.id, matter_id=matter.id)
    session.commit()
    session.refresh(invoice)
    return invoice


def _line_for_time(invoice: Invoice, entry: TimeEntry) -> InvoiceLine:
    return InvoiceLine(
        firm_id=invoice.firm_id,
        invoice_id=invoice.id,
        kind="time",
        source_id=entry.id,
        description=entry.description or "Professional services",
        quantity=entry.hours,
        unit_price=entry.rate,
        amount=entry.hours * entry.rate,
    )


def _line_for_expense(invoice: Invoice, expense: Expense) -> InvoiceLine:
    return InvoiceLine(
        firm_id=invoice.firm_id,
        invoice_id=invoice.id,
        kind="expense",
        source_id=expense.id,
        description=expense.description or "Expense",
        quantity=1,
        unit_price=expense.amount,
        amount=expense.amount,
    )


def _recalculate_totals(invoice: Invoice) -> None:
    subtotal = 0.0
    for line in invoice.lines:
        subtotal += line.amount
    invoice.subtotal = subtotal
    invoice.tax = subtotal * settings.sales_tax_rate
    invoice.total = invoice.subtotal + invoice.tax


def issue(session: Session, current: CurrentUser, invoice_id: int) -> Invoice:
    require_role(current, Role.OWNER, Role.LAWYER)
    invoice = get_invoice(session, current, invoice_id)
    if invoice.status != InvoiceStatus.DRAFT:
        raise Conflict(f"cannot issue an invoice that is {invoice.status.value}")
    _ensure_sources_not_billed_elsewhere(session, invoice)

    firm = get_firm(session, current.firm_id)
    repo = InvoiceRepository(session, current.firm_id)
    invoice.number = f"{settings.invoice_number_prefix}{repo.next_number():05d}"
    invoice.issued_on = date.today()
    invoice.due_on = invoice.issued_on + timedelta(days=firm.payment_terms_days)
    invoice.status = InvoiceStatus.ISSUED

    _mark_sources_billed(session, invoice)

    first_reminder = invoice.due_on + timedelta(days=settings.reminder_days_after_due[0])
    enqueue(
        session,
        firm_id=current.firm_id,
        kind="invoice_reminder",
        payload={"invoice_id": invoice.id, "step": 0},
        run_after=datetime.combine(first_reminder, time(9, 0), tzinfo=timezone.utc),
    )
    audit_service.record(session, current, "invoice.issued", "invoice", invoice.id, number=invoice.number)
    session.commit()
    return invoice


def _ensure_sources_not_billed_elsewhere(session: Session, invoice: Invoice) -> None:
    """The same time entry or expense must never be on two issued invoices (issue 09)."""
    time_repo = TimeEntryRepository(session, invoice.firm_id)
    expense_repo = ExpenseRepository(session, invoice.firm_id)
    for line in invoice.lines:
        source = (time_repo if line.kind == "time" else expense_repo).get(line.source_id)
        if source is not None and source.invoice_id not in (None, invoice.id):
            raise _already_billed(session, invoice, line, source.invoice_id)


def _already_billed(session: Session, invoice: Invoice, line: InvoiceLine, other_id: int) -> Conflict:
    other = InvoiceRepository(session, invoice.firm_id).get(other_id)  # firm-scoped: never another firm's number
    number = f" ({other.number})" if other is not None and other.number else ""
    return Conflict(
        f"cannot issue: this invoice includes work already billed on another invoice{number}",
        kind=line.kind,
        source_id=line.source_id,
        billed_on_invoice_id=other_id,
    )


def _mark_sources_billed(session: Session, invoice: Invoice) -> None:
    """Claim each source with a conditional UPDATE, so an issue that lost a race cannot also take it."""
    for line in invoice.lines:
        model = TimeEntry if line.kind == "time" else Expense
        mine = (model.id == line.source_id, model.firm_id == invoice.firm_id)
        free = or_(model.invoice_id.is_(None), model.invoice_id == invoice.id)
        if session.execute(update(model).where(*mine, free).values(invoice_id=invoice.id)).rowcount:
            continue
        holder = session.execute(select(model.invoice_id).where(*mine)).scalar_one_or_none()
        if holder is not None:  # a missing source is skipped, as before
            error = _already_billed(session, invoice, line, holder)
            session.rollback()  # undo the number, status and any sources claimed so far
            raise error


def void(session: Session, current: CurrentUser, invoice_id: int, reason: str) -> Invoice:
    require_role(current, Role.OWNER)
    invoice = get_invoice(session, current, invoice_id)
    if invoice.status in (InvoiceStatus.PAID, InvoiceStatus.PARTIALLY_PAID, InvoiceStatus.VOID):
        raise Conflict(f"cannot void an invoice that is {invoice.status.value}")
    for line in invoice.lines:
        model = TimeEntry if line.kind == "time" else Expense
        source = session.get(model, line.source_id)
        if source is not None and source.invoice_id == invoice.id:
            source.invoice_id = None
    invoice.status = InvoiceStatus.VOID
    audit_service.record(session, current, "invoice.voided", "invoice", invoice.id, reason=reason)
    session.commit()
    return invoice


def record_payment(session: Session, current: CurrentUser, invoice_id: int, data) -> Payment:
    invoice = get_invoice(session, current, invoice_id)
    if invoice.status not in (InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID):
        raise Conflict(f"cannot pay an invoice that is {invoice.status.value}")
    if data.method not in PAYMENT_METHODS:
        raise ValidationFailed(f"unknown payment method: {data.method}")
    if data.amount <= 0:
        raise ValidationFailed("amount must be positive")
    if data.amount > invoice.balance_due + 0.005:
        raise ValidationFailed("payment exceeds balance due", balance_due=invoice.balance_due)

    if data.method == "trust":
        require_role(current, Role.OWNER, Role.LAWYER)
        trust_service.transfer_to_invoice(session, current, invoice, data.amount)

    payment = Payment(
        firm_id=current.firm_id,
        invoice_id=invoice.id,
        amount=data.amount,
        currency=data.currency or invoice.currency,
        method=data.method,
        received_on=data.received_on or date.today(),
        reference=data.reference,
    )
    session.add(payment)
    invoice.amount_paid += data.amount
    invoice.status = InvoiceStatus.PAID if invoice.balance_due <= 0.005 else InvoiceStatus.PARTIALLY_PAID
    audit_service.record(
        session, current, "invoice.payment_recorded", "invoice", invoice.id, amount=data.amount, method=data.method
    )
    session.commit()
    return payment
