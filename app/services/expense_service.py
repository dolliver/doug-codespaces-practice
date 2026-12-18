from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import ValidationFailed
from app.models import Expense
from app.repositories.billing import ExpenseRepository
from app.services.matter_service import get_matter


# Records an expense against an accessible matter for the current user, rejecting non-positive amounts.
# Committed immediately; no audit event is written for expenses.
def add_expense(session: Session, current: CurrentUser, matter_id: int, data) -> Expense:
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


# Lists a matter's expenses, calling get_matter first so the matter access check gates the result.
# Billed and unbilled expenses are both returned; the repository filters by firm and matter only.
def list_expenses(session: Session, current: CurrentUser, matter_id: int) -> list[Expense]:
    matter = get_matter(session, current, matter_id)
    return ExpenseRepository(session, current.firm_id).list(matter_id=matter.id)
