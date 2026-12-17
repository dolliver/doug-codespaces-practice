from datetime import date

from pydantic import BaseModel

from app.models.billing import InvoiceStatus
from app.schemas.common import ORMModel


class TimeEntryIn(BaseModel):
    user_id: int | None = None
    worked_on: date
    hours: float
    description: str = ""
    billable: bool = True


class TimeEntryUpdate(BaseModel):
    worked_on: date | None = None
    hours: float | None = None
    description: str | None = None
    billable: bool | None = None


class TimeEntryOut(ORMModel):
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
    incurred_on: date
    amount: float
    description: str = ""
    billable: bool = True


class ExpenseOut(ORMModel):
    id: int
    matter_id: int
    incurred_on: date
    amount: float
    description: str
    billable: bool
    invoice_id: int | None


class InvoiceLineOut(ORMModel):
    id: int
    kind: str
    source_id: int
    description: str
    quantity: float
    unit_price: float
    amount: float


class InvoiceOut(ORMModel):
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
    reason: str


class PaymentIn(BaseModel):
    amount: float
    method: str = "bank"
    currency: str | None = None
    received_on: date | None = None
    reference: str | None = None


class PaymentOut(ORMModel):
    id: int
    invoice_id: int
    amount: float
    currency: str
    method: str
    received_on: date
    reference: str | None
