from types import SimpleNamespace

import pytest

from app.core.errors import Conflict
from app.models import Job
from app.services import invoice_service
from tests.conftest import DANA_OWNER, US_FIRM, as_user
from tests.factories import make_expense, make_matter, make_time


@pytest.fixture
def owner(session):
    return as_user(session, DANA_OWNER)


def test_issue_schedules_reminder(session, owner):
    m = make_matter(session, US_FIRM, 1)
    make_time(session, m, DANA_OWNER, hours=1, rate=100)
    session.commit()
    inv = invoice_service.create_draft(session, owner, m.id)
    invoice_service.issue(session, owner, inv.id)
    job = session.query(Job).filter_by(kind="invoice_reminder").one()
    assert job.payload == {"invoice_id": inv.id, "step": 0}


def test_cannot_issue_twice(session, owner):
    m = make_matter(session, US_FIRM, 1)
    make_expense(session, m, amount=10)
    session.commit()
    inv = invoice_service.create_draft(session, owner, m.id)
    invoice_service.issue(session, owner, inv.id)
    with pytest.raises(Conflict):
        invoice_service.issue(session, owner, inv.id)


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


def test_totals_are_rounded_to_cents(session, owner):
    # Issue 01: 1.4 h at 215.50 -> subtotal 301.70, tax 24.89025 must become 24.89.
    m = make_matter(session, US_FIRM, 1)
    make_time(session, m, DANA_OWNER, hours=1.1, rate=215.50)
    make_time(session, m, DANA_OWNER, hours=0.3, rate=215.50)
    session.commit()
    inv = invoice_service.create_draft(session, owner, m.id)
    assert (inv.subtotal, inv.tax, inv.total) == (301.70, 24.89, 326.59)


def test_tax_rounds_half_up(session, owner):
    # 10.00 at 8.25% = 0.825 exactly in decimal; half-up gives 0.83 (float/banker's would give 0.82).
    m = make_matter(session, US_FIRM, 1)
    make_expense(session, m, amount=10)
    session.commit()
    inv = invoice_service.create_draft(session, owner, m.id)
    assert (inv.tax, inv.total) == (0.83, 10.83)


def test_line_amount_is_rounded_half_up_from_exact_product(session, owner):
    # 0.1 h at 64.85 = 6.485 exactly; the float product is 6.484999..., which used to bill 6.48.
    m = make_matter(session, US_FIRM, 1)
    make_time(session, m, DANA_OWNER, hours=0.1, rate=64.85)
    session.commit()
    inv = invoice_service.create_draft(session, owner, m.id)
    assert [line.amount for line in inv.lines] == [6.49]
    assert inv.subtotal == 6.49


def test_subtotal_is_the_sum_of_the_rounded_lines(session, owner):
    # Three lines of 0.1 h at 33.33 = 3.333 each: shown as 3.33, so the subtotal is 9.99, not 10.00.
    m = make_matter(session, US_FIRM, 1)
    for _ in range(3):
        make_time(session, m, DANA_OWNER, hours=0.1, rate=33.33)
    session.commit()
    inv = invoice_service.create_draft(session, owner, m.id)
    assert [line.amount for line in inv.lines] == [3.33, 3.33, 3.33]
    assert (inv.subtotal, inv.tax, inv.total) == (9.99, 0.82, 10.81)
