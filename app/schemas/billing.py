"""Request/response schemas for time, expenses, invoices and payments.

Validation is type-only: no positivity or range checks on hours or amounts here."""

from datetime import date

from pydantic import BaseModel

from app.models.billing import InvoiceStatus
from app.schemas.common import ORMModel


class TimeEntryIn(BaseModel):
    """Request to log time on a matter.

    user_id defaults to the caller; rate is not accepted, the service resolves it (override or default_rate).
    """

    user_id: int | None = None
    worked_on: date
    hours: float
    description: str = ""
    billable: bool = True


class TimeEntryUpdate(BaseModel):
    """Partial update of a time entry; omitted (None) fields are left unchanged."""

    worked_on: date | None = None
    hours: float | None = None
    description: str | None = None
    billable: bool | None = None


class TimeEntryOut(ORMModel):
    """Time entry as returned by the API, including the captured rate and invoice link."""

    id: int
    matter_id: int
    user_id: int
    worked_on: date
    hours: float
    rate: float
    billable: bool
    description: str
    invoice_id: int | None


class ExpenseIn(BaseModel):
    """Request to record an expense on a matter."""

    incurred_on: date
    amount: float
    description: str = ""
    billable: bool = True


class ExpenseOut(ORMModel):
    """Expense as returned by the API."""

    id: int
    matter_id: int
    incurred_on: date
    amount: float
    description: str
    billable: bool
    invoice_id: int | None


class InvoiceLineOut(ORMModel):
    """One invoice line as returned by the API (kind is time or expense)."""

    id: int
    kind: str
    source_id: int
    description: str
    quantity: float
    unit_price: float
    amount: float


class InvoiceOut(ORMModel):
    """Invoice with its totals, status and lines. number is null while the invoice is a draft."""

    id: int
    matter_id: int
    number: str | None
    status: InvoiceStatus
    issued_on: date | None
    due_on: date | None
    currency: str
    subtotal: float
    tax: float
    total: float
    amount_paid: float
    lines: list[InvoiceLineOut] = []


class VoidIn(BaseModel):
    """Request to void an invoice; the reason is kept for the audit trail."""

    reason: str


class PaymentIn(BaseModel):
    """Request to record a payment against an invoice.

    currency and received_on default server-side (invoice currency, today) when omitted.
    """

    amount: float
    method: str = "bank"
    currency: str | None = None
    received_on: date | None = None
    reference: str | None = None


class PaymentOut(ORMModel):
    """Payment as returned by the API."""

    id: int
    invoice_id: int
    amount: float
    currency: str
    method: str
    received_on: date
    reference: str | None
