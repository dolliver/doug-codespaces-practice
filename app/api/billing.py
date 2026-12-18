"""Billing endpoints: time entries, expenses, invoices, payments and invoice rendering.

Thin HTTP layer: matter access, role checks and audit events live in time/expense/invoice services.
"""

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_session
from app.repositories.firms import get_firm
from app.schemas.billing import (
    ExpenseIn,
    ExpenseOut,
    InvoiceOut,
    PaymentIn,
    PaymentOut,
    TimeEntryIn,
    TimeEntryOut,
    TimeEntryUpdate,
    VoidIn,
)
from app.services import expense_service, invoice_render, invoice_service, time_service

router = APIRouter(tags=["billing"])


# ---- time -------------------------------------------------------------------

@router.get("/matters/{matter_id}/time-entries", response_model=list[TimeEntryOut])
def list_time(matter_id: int, current: CurrentUser = Depends(get_current_user),
              session: Session = Depends(get_session)):
    """GET /matters/{matter_id}/time-entries: list time logged on a matter.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    time_service.list_time (matter access check).
    """
    return time_service.list_time(session, current, matter_id)


@router.post("/matters/{matter_id}/time-entries", response_model=TimeEntryOut, status_code=201)
def log_time(matter_id: int, body: TimeEntryIn, current: CurrentUser = Depends(get_current_user),
             session: Session = Depends(get_session)):
    """POST /matters/{matter_id}/time-entries: log billable time for the caller on a matter.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    time_service.log_time, which resolves the rate and rounds hours.
    """
    return time_service.log_time(session, current, matter_id, body)


@router.patch("/time-entries/{entry_id}", response_model=TimeEntryOut)
def update_time(entry_id: int, body: TimeEntryUpdate, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    """PATCH /time-entries/{entry_id}: edit an unbilled time entry.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    time_service.update_time.
    """
    return time_service.update_time(session, current, entry_id, body)


@router.delete("/time-entries/{entry_id}", status_code=204)
def delete_time(entry_id: int, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    """DELETE /time-entries/{entry_id}: remove a time entry; returns 204.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    time_service.delete_time.
    """
    time_service.delete_time(session, current, entry_id)


# ---- expenses ---------------------------------------------------------------

@router.get("/matters/{matter_id}/expenses", response_model=list[ExpenseOut])
def list_expenses(matter_id: int, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    """GET /matters/{matter_id}/expenses: list expenses recorded on a matter.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    expense_service.list_expenses.
    """
    return expense_service.list_expenses(session, current, matter_id)


@router.post("/matters/{matter_id}/expenses", response_model=ExpenseOut, status_code=201)
def add_expense(matter_id: int, body: ExpenseIn, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    """POST /matters/{matter_id}/expenses: record a disbursement to bill to the matter's client.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    expense_service.add_expense.
    """
    return expense_service.add_expense(session, current, matter_id, body)


# ---- invoices ---------------------------------------------------------------

@router.get("/matters/{matter_id}/invoices", response_model=list[InvoiceOut])
def list_invoices(matter_id: int, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    """GET /matters/{matter_id}/invoices: list invoices of a matter.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    invoice_service.list_invoices.
    """
    return invoice_service.list_invoices(session, current, matter_id)


@router.post("/matters/{matter_id}/invoices", response_model=InvoiceOut, status_code=201)
def create_invoice(matter_id: int, current: CurrentUser = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    """POST /matters/{matter_id}/invoices: build a draft invoice from the matter's unbilled time and expenses.

    Owner or lawyer (checked in invoice_service.create_draft).
    """
    return invoice_service.create_draft(session, current, matter_id)


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: int, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    """GET /invoices/{invoice_id}: fetch one invoice with its lines.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    invoice_service.get_invoice.
    """
    return invoice_service.get_invoice(session, current, invoice_id)


@router.post("/invoices/{invoice_id}/issue", response_model=InvoiceOut)
def issue_invoice(invoice_id: int, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    """POST /invoices/{invoice_id}/issue: finalise a draft so it can be sent and paid.

    Owner or lawyer (checked in invoice_service.issue), which also marks the source entries billed.
    """
    return invoice_service.issue(session, current, invoice_id)


@router.post("/invoices/{invoice_id}/void", response_model=InvoiceOut)
def void_invoice(invoice_id: int, body: VoidIn, current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    """POST /invoices/{invoice_id}/void: cancel an invoice with a mandatory reason (kept for the audit trail).

    Owner only (checked in invoice_service.void).
    """
    return invoice_service.void(session, current, invoice_id, body.reason)


@router.post("/invoices/{invoice_id}/payments", response_model=PaymentOut, status_code=201)
def record_payment(invoice_id: int, body: PaymentIn, current: CurrentUser = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    """POST /invoices/{invoice_id}/payments: record a payment against an invoice.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    invoice_service.record_payment, which requires owner/lawyer for some methods.
    """
    return invoice_service.record_payment(session, current, invoice_id, body)


@router.get("/invoices/{invoice_id}/render", response_class=PlainTextResponse)
def render_invoice(invoice_id: int, current: CurrentUser = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    """GET /invoices/{invoice_id}/render: plain-text rendering of an invoice using the firm's locale settings.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Loads via
    invoice_service.get_invoice, renders with invoice_render.render_text.
    """
    invoice = invoice_service.get_invoice(session, current, invoice_id)
    return invoice_render.render_text(session, get_firm(session, current.firm_id), invoice)
