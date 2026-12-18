from sqlalchemy import func, select

from app.models import Expense, Invoice, TimeEntry
from app.models.billing import InvoiceStatus
from app.repositories.base import FirmRepository


class TimeEntryRepository(FirmRepository[TimeEntry]):
    model = TimeEntry

    # Billable time entries on a matter that are not yet attached to an invoice, oldest work first.
    # This is the set of entries available to be pulled onto a new invoice.
    def unbilled(self, matter_id: int) -> list[TimeEntry]:
        stmt = self.query().where(
            TimeEntry.matter_id == matter_id,
            TimeEntry.billable.is_(True),
            TimeEntry.invoice_id.is_(None),
        )
        return list(self.session.scalars(stmt.order_by(TimeEntry.worked_on, TimeEntry.id)))

    # Sums the hours of the matter's billable, uninvoiced time entries in SQL.
    # COALESCE makes the result 0.0 instead of NULL when there are no such entries.
    def unbilled_hours(self, matter_id: int) -> float:
        return self.session.scalar(
            select(func.coalesce(func.sum(TimeEntry.hours), 0.0)).where(
                TimeEntry.firm_id == self.firm_id,
                TimeEntry.matter_id == matter_id,
                TimeEntry.billable.is_(True),
                TimeEntry.invoice_id.is_(None),
            )
        )


class ExpenseRepository(FirmRepository[Expense]):
    model = Expense

    # Billable expenses on a matter that are not yet attached to an invoice, ordered by date incurred.
    # Mirrors TimeEntryRepository.unbilled so invoicing can gather both kinds of line items.
    def unbilled(self, matter_id: int) -> list[Expense]:
        stmt = self.query().where(
            Expense.matter_id == matter_id,
            Expense.billable.is_(True),
            Expense.invoice_id.is_(None),
        )
        return list(self.session.scalars(stmt.order_by(Expense.incurred_on, Expense.id)))


class InvoiceRepository(FirmRepository[Invoice]):
    model = Invoice

    # Derives the next invoice sequence number as (count of this firm's invoices that have a number) + 1.
    # It is based on a count at call time rather than a stored sequence.
    def next_number(self) -> int:
        issued = self.session.scalar(
            select(func.count()).where(Invoice.firm_id == self.firm_id, Invoice.number.is_not(None))
        )
        return (issued or 0) + 1

    # Invoices still awaiting payment (issued or partially paid) whose due date is before `today`.
    # `today` is passed in by the caller so the cut-off date is explicit and controllable.
    def overdue(self, today) -> list[Invoice]:
        stmt = self.query().where(
            Invoice.status.in_([InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]),
            Invoice.due_on < today,
        )
        return list(self.session.scalars(stmt))
