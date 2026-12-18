"""Billable and non-billable expenses (disbursements) logged against a matter."""

from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import ValidationFailed
from app.models import Expense
from app.repositories.billing import ExpenseRepository
from app.services.matter_service import get_matter


def add_expense(session: Session, current: CurrentUser, matter_id: int, data) -> Expense:
    """Log an expense on a visible matter for the caller; amount must be positive; commits.

    Unbilled expenses are picked up by the next draft invoice. No audit event is written (suspected gap).
    """
    matter = get_matter(session, current, matter_id)
    if data.amount <= 0:
        raise ValidationFailed("amount must be positive")
    expense = ExpenseRepository(session, current.firm_id).add(
        Expense(
            matter_id=matter.id,
            user_id=current.id,
            incurred_on=data.incurred_on,
            amount=data.amount,
            description=data.description,
            billable=data.billable,
        )
    )
    session.commit()
    return expense


def list_expenses(session: Session, current: CurrentUser, matter_id: int) -> list[Expense]:
    """List the expenses of a matter the caller may access (raises NotFound otherwise)."""
    matter = get_matter(session, current, matter_id)
    return ExpenseRepository(session, current.firm_id).list(matter_id=matter.id)
