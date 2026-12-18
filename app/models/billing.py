"""Billing models: time, expenses, invoices, invoice lines and payments.

All money columns are Float (not Decimal), so totals can carry binary rounding errors."""

import enum
from datetime import date

from sqlalchemy import Date, Enum, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import FirmScopedMixin, TimestampMixin


class TimeEntry(FirmScopedMixin, TimestampMixin, Base):
    """Hours a user worked on a matter, priced at the rate captured when the entry was made.

    invoice_id is set once the entry is billed; unbilled = billable and invoice_id is NULL.
    """

    __tablename__ = "time_entry"

    id: Mapped[int] = mapped_column(primary_key=True)
    matter_id: Mapped[int] = mapped_column(ForeignKey("matter.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user.id"))
    worked_on: Mapped[date] = mapped_column(Date)
    hours: Mapped[float] = mapped_column(Float)
    rate: Mapped[float] = mapped_column(Float)
    billable: Mapped[bool] = mapped_column(default=True)
    description: Mapped[str] = mapped_column(String(1000), default="")
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoice.id"))


class Expense(FirmScopedMixin, TimestampMixin, Base):
    """A cost incurred on a matter (filing fee, courier...) that may be re-billed to the client.

    Same billed/unbilled rule as TimeEntry via invoice_id.
    """

    __tablename__ = "expense"

    id: Mapped[int] = mapped_column(primary_key=True)
    matter_id: Mapped[int] = mapped_column(ForeignKey("matter.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    incurred_on: Mapped[date] = mapped_column(Date)
    amount: Mapped[float] = mapped_column(Float)
    description: Mapped[str] = mapped_column(String(1000), default="")
    billable: Mapped[bool] = mapped_column(default=True)
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoice.id"))


class InvoiceStatus(str, enum.Enum):
    """Invoice lifecycle: draft -> issued -> partially_paid -> paid; void cancels an invoice."""

    DRAFT = "draft"
    ISSUED = "issued"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    VOID = "void"


class Invoice(FirmScopedMixin, TimestampMixin, Base):
    """A bill to the client for one matter, built from unbilled time and expenses.

    number stays NULL while draft and is assigned on issue; totals and amount_paid are stored, not derived.
    """

    __tablename__ = "invoice"

    id: Mapped[int] = mapped_column(primary_key=True)
    matter_id: Mapped[int] = mapped_column(ForeignKey("matter.id"), index=True)
    number: Mapped[str | None] = mapped_column(String(30))
    status: Mapped[InvoiceStatus] = mapped_column(Enum(InvoiceStatus), default=InvoiceStatus.DRAFT)
    issued_on: Mapped[date | None] = mapped_column(Date)
    due_on: Mapped[date | None] = mapped_column(Date)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    subtotal: Mapped[float] = mapped_column(Float, default=0.0)
    tax: Mapped[float] = mapped_column(Float, default=0.0)
    total: Mapped[float] = mapped_column(Float, default=0.0)
    amount_paid: Mapped[float] = mapped_column(Float, default=0.0)

    lines: Mapped[list["InvoiceLine"]] = relationship(back_populates="invoice", order_by="InvoiceLine.id")
    payments: Mapped[list["Payment"]] = relationship(back_populates="invoice", order_by="Payment.id")

    @property
    def balance_due(self) -> float:
        """Return what the client still owes: total minus amount_paid (Float arithmetic)."""
        return self.total - self.amount_paid


class InvoiceLine(FirmScopedMixin, Base):
    """One line on an invoice, copied from a TimeEntry or Expense.

    source_id points at that row according to kind, with no FK, so the link is not enforced by the DB.
    """

    __tablename__ = "invoice_line"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoice.id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))  # time | expense
    source_id: Mapped[int] = mapped_column()
    description: Mapped[str] = mapped_column(String(1000), default="")
    quantity: Mapped[float] = mapped_column(Float)
    unit_price: Mapped[float] = mapped_column(Float)
    amount: Mapped[float] = mapped_column(Float)

    invoice: Mapped[Invoice] = relationship(back_populates="lines")


class Payment(FirmScopedMixin, TimestampMixin, Base):
    """Money received against an invoice (card, bank transfer, or a transfer from trust).

    Recording one is expected to bump Invoice.amount_paid and status in the billing service.
    """

    __tablename__ = "payment"

    id: Mapped[int] = mapped_column(primary_key=True)
    invoice_id: Mapped[int] = mapped_column(ForeignKey("invoice.id"), index=True)
    amount: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    method: Mapped[str] = mapped_column(String(20))  # card | bank | trust
    received_on: Mapped[date] = mapped_column(Date)
    reference: Mapped[str | None] = mapped_column(String(100))

    invoice: Mapped[Invoice] = relationship(back_populates="payments")
