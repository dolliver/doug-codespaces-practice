from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import ValidationFailed
from app.models import Expense
from app.repositories.billing import ExpenseRepository
from app.services.matter_service import get_matter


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


def list_expenses(session: Session, current: CurrentUser, matter_id: int) -> list[Expense]:
    matter = get_matter(session, current, matter_id)
    return ExpenseRepository(session, current.firm_id).list(matter_id=matter.id)
