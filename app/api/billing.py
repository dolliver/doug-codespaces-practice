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

# Lists the time entries logged against a matter.
# Thin HTTP wrapper around time_service.list_time.
@router.get("/matters/{matter_id}/time-entries", response_model=list[TimeEntryOut])
def list_time(matter_id: int, current: CurrentUser = Depends(get_current_user),
              session: Session = Depends(get_session)):
    return time_service.list_time(session, current, matter_id)


# Logs a new time entry on a matter from a TimeEntryIn body; responds 201.
# Delegates to time_service.log_time, which builds and stores the entry.
@router.post("/matters/{matter_id}/time-entries", response_model=TimeEntryOut, status_code=201)
def log_time(matter_id: int, body: TimeEntryIn, current: CurrentUser = Depends(get_current_user),
             session: Session = Depends(get_session)):
    return time_service.log_time(session, current, matter_id, body)


# Partially updates a time entry (PATCH) from a TimeEntryUpdate body.
# Addressed by entry id alone, not nested under a matter; time_service.update_time does the work.
@router.patch("/time-entries/{entry_id}", response_model=TimeEntryOut)
def update_time(entry_id: int, body: TimeEntryUpdate, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    return time_service.update_time(session, current, entry_id, body)


# Deletes a time entry through time_service.delete_time.
# Returns no body: the route is declared with a 204 No Content status.
@router.delete("/time-entries/{entry_id}", status_code=204)
def delete_time(entry_id: int, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    time_service.delete_time(session, current, entry_id)


# ---- expenses ---------------------------------------------------------------

# Lists the expenses recorded against a matter.
# Thin HTTP wrapper around expense_service.list_expenses.
@router.get("/matters/{matter_id}/expenses", response_model=list[ExpenseOut])
def list_expenses(matter_id: int, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    return expense_service.list_expenses(session, current, matter_id)


# Records a new expense on a matter from an ExpenseIn body; responds 201.
# Delegates to expense_service.add_expense.
@router.post("/matters/{matter_id}/expenses", response_model=ExpenseOut, status_code=201)
def add_expense(matter_id: int, body: ExpenseIn, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    return expense_service.add_expense(session, current, matter_id, body)


# ---- invoices ---------------------------------------------------------------

# Lists the invoices that belong to a matter.
# Thin HTTP wrapper around invoice_service.list_invoices.
@router.get("/matters/{matter_id}/invoices", response_model=list[InvoiceOut])
def list_invoices(matter_id: int, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    return invoice_service.list_invoices(session, current, matter_id)


# Creates a draft invoice for a matter; responds 201.
# Takes no request body: create_draft builds it from the matter's unbilled time and expenses.
@router.post("/matters/{matter_id}/invoices", response_model=InvoiceOut, status_code=201)
def create_invoice(matter_id: int, current: CurrentUser = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    return invoice_service.create_draft(session, current, matter_id)


# Fetches a single invoice by id.
# Delegates to invoice_service.get_invoice, the same lookup render_invoice below relies on.
@router.get("/invoices/{invoice_id}", response_model=InvoiceOut)
def get_invoice(invoice_id: int, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    return invoice_service.get_invoice(session, current, invoice_id)


# Issues an invoice via invoice_service.issue and returns the updated invoice.
# Modelled as a POST action because issuing is a status transition, not a field edit.
@router.post("/invoices/{invoice_id}/issue", response_model=InvoiceOut)
def issue_invoice(invoice_id: int, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    return invoice_service.issue(session, current, invoice_id)


# Voids an invoice, passing along the reason supplied in the VoidIn body.
# A POST action like issue; the transition itself is implemented in invoice_service.void.
@router.post("/invoices/{invoice_id}/void", response_model=InvoiceOut)
def void_invoice(invoice_id: int, body: VoidIn, current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    return invoice_service.void(session, current, invoice_id, body.reason)


# Records a payment against an invoice from a PaymentIn body; responds 201 with the payment.
# Delegates to invoice_service.record_payment, which handles the invoice-side bookkeeping.
@router.post("/invoices/{invoice_id}/payments", response_model=PaymentOut, status_code=201)
def record_payment(invoice_id: int, body: PaymentIn, current: CurrentUser = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    return invoice_service.record_payment(session, current, invoice_id, body)


# Returns a plain-text rendering of an invoice.
# Loads the invoice through invoice_service.get_invoice, then passes it with the caller's firm to
# invoice_render.render_text, which needs the firm as well as the invoice to produce the text.
@router.get("/invoices/{invoice_id}/render", response_class=PlainTextResponse)
def render_invoice(invoice_id: int, current: CurrentUser = Depends(get_current_user),
                   session: Session = Depends(get_session)):
    invoice = invoice_service.get_invoice(session, current, invoice_id)
    return invoice_render.render_text(session, get_firm(session, current.firm_id), invoice)
