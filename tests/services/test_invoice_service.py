from types import SimpleNamespace

import pytest

from app.core.errors import Conflict
from app.models import Job
from app.services import invoice_service
from tests.conftest import DANA_OWNER, US_FIRM, as_user
from tests.factories import make_expense, make_matter, make_time


# Fixture: the seeded US firm owner as a CurrentUser.
# The service functions need an acting user with permission to bill.
@pytest.fixture
def owner(session):
    return as_user(session, DANA_OWNER)


# Issues an invoice and checks one invoice_reminder job is queued at step 0.
# Issuing starts the overdue reminder sequence.
def test_issue_schedules_reminder(session, owner):
    m = make_matter(session, US_FIRM, 1)
    make_time(session, m, DANA_OWNER, hours=1, rate=100)
    session.commit()
    inv = invoice_service.create_draft(session, owner, m.id)
    invoice_service.issue(session, owner, inv.id)
    job = session.query(Job).filter_by(kind="invoice_reminder").one()
    assert job.payload == {"invoice_id": inv.id, "step": 0}


# Issues an invoice twice and expects Conflict the second time.
# A second issue would assign another number and queue duplicate reminders.
def test_cannot_issue_twice(session, owner):
    m = make_matter(session, US_FIRM, 1)
    make_expense(session, m, amount=10)
    session.commit()
    inv = invoice_service.create_draft(session, owner, m.id)
    invoice_service.issue(session, owner, inv.id)
    with pytest.raises(Conflict):
        invoice_service.issue(session, owner, inv.id)


# Records a payment with method 'bitcoin' and expects ValidationFailed.
# Calls the service directly with a SimpleNamespace to check it validates the method itself,
# not only the API schema.
def test_payment_method_validated(session, owner):
    m = make_matter(session, US_FIRM, 1)
    make_expense(session, m, amount=10)
    session.commit()
    inv = invoice_service.issue(session, owner, invoice_service.create_draft(session, owner, m.id).id)
    from app.core.errors import ValidationFailed

    with pytest.raises(ValidationFailed):
        invoice_service.record_payment(
            session, owner, inv.id,
            SimpleNamespace(amount=1, method="bitcoin", currency=None, received_on=None, reference=None),
        )
