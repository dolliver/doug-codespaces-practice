"""Repositories for time entries, expenses and invoices (all firm-scoped)."""

from sqlalchemy import func, select

from app.models import Expense, Invoice, TimeEntry
from app.models.billing import InvoiceStatus
from app.repositories.base import FirmRepository


class TimeEntryRepository(FirmRepository[TimeEntry]):
    """Firm-scoped access to time entries (hours worked on a matter)."""

    model = TimeEntry

    def unbilled(self, matter_id: int) -> list[TimeEntry]:
        """Return the matter's billable time entries not yet on an invoice, oldest first.

        This is the set an invoice draft pulls in; firm-scoped via query().
        """
        stmt = self.query().where(
            TimeEntry.matter_id == matter_id,
            TimeEntry.billable.is_(True),
            TimeEntry.invoice_id.is_(None),
        )
        return list(self.session.scalars(stmt.order_by(TimeEntry.worked_on, TimeEntry.id)))

    def unbilled_hours(self, matter_id: int) -> float:
        """Return the total unbilled billable hours on a matter (0.0 when none).

        Firm-scoped by an explicit firm_id filter; used for matter summaries/WIP.
        """
        return self.session.scalar(
            select(func.coalesce(func.sum(TimeEntry.hours), 0.0)).where(
                TimeEntry.firm_id == self.firm_id,
                TimeEntry.matter_id == matter_id,
                TimeEntry.billable.is_(True),
                TimeEntry.invoice_id.is_(None),
            )
        )


class ExpenseRepository(FirmRepository[Expense]):
    """Firm-scoped access to matter expenses (disbursements)."""

    model = Expense

    def unbilled(self, matter_id: int) -> list[Expense]:
        """Return the matter's billable expenses not yet on an invoice, oldest first.

        Firm-scoped via query(); invoice drafting bills these alongside unbilled time.
        """
        stmt = self.query().where(
            Expense.matter_id == matter_id,
            Expense.billable.is_(True),
            Expense.invoice_id.is_(None),
        )
        return list(self.session.scalars(stmt.order_by(Expense.incurred_on, Expense.id)))


class InvoiceRepository(FirmRepository[Invoice]):
    """Firm-scoped access to invoices."""

    model = Invoice

    def next_number(self) -> int:
        """Return the next invoice number for this firm: count of numbered invoices + 1.

        Count-based, not a sequence or lock: two concurrent issues can get the same number, and a number
        can repeat if numbered invoices are ever deleted. Firm-scoped.
        """
        issued = self.session.scalar(
            select(func.count()).where(Invoice.firm_id == self.firm_id, Invoice.number.is_not(None))
        )
        return (issued or 0) + 1

    def overdue(self, today) -> list[Invoice]:
        """Return this firm's issued or partially paid invoices whose due date is before today.

        Drives overdue reminders; invoices with no due_on never match.
        """
        stmt = self.query().where(
            Invoice.status.in_([InvoiceStatus.ISSUED, InvoiceStatus.PARTIALLY_PAID]),
            Invoice.due_on < today,
        )
        return list(self.session.scalars(stmt))
