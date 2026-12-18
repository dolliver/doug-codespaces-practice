from types import SimpleNamespace

import pytest

from app.core.errors import Conflict
from app.models import AuditEvent, Invoice, Job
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


def test_same_work_cannot_be_issued_on_two_invoices(session, owner):
    # Issue 09: "Generate invoice" clicked twice gives two drafts with the same lines.
    m = make_matter(session, US_FIRM, 1)
    entry = make_time(session, m, DANA_OWNER, hours=2, rate=100)
    expense = make_expense(session, m, amount=10)
    session.commit()
    first = invoice_service.create_draft(session, owner, m.id)
    second = invoice_service.create_draft(session, owner, m.id)
    invoice_service.issue(session, owner, first.id)
    audits = session.query(AuditEvent).count()

    with pytest.raises(Conflict) as exc:
        invoice_service.issue(session, owner, second.id)

    assert "already billed" in exc.value.message
    assert first.number in exc.value.message  # names the invoice that holds the work (same firm)
    session.expire_all()
    assert session.query(AuditEvent).count() == audits
    assert second.status.value == "draft"
    assert second.number is None
    assert entry.invoice_id == first.id
    assert expense.invoice_id == first.id
    assert session.query(Job).filter_by(kind="invoice_reminder").count() == 1


def test_duplicate_draft_can_be_issued_after_first_is_voided(session, owner):
    m = make_matter(session, US_FIRM, 1)
    entry = make_time(session, m, DANA_OWNER, hours=2, rate=100)
    session.commit()
    first = invoice_service.create_draft(session, owner, m.id)
    second = invoice_service.create_draft(session, owner, m.id)
    invoice_service.issue(session, owner, first.id)
    invoice_service.void(session, owner, first.id, "duplicate")

    invoice_service.issue(session, owner, second.id)

    assert second.status.value == "issued"
    assert entry.invoice_id == second.id


def test_rejected_duplicate_draft_can_be_voided_without_releasing_work(session, owner):
    m = make_matter(session, US_FIRM, 1)
    entry = make_time(session, m, DANA_OWNER, hours=2, rate=100)
    session.commit()
    first = invoice_service.create_draft(session, owner, m.id)
    second = invoice_service.create_draft(session, owner, m.id)
    invoice_service.issue(session, owner, first.id)
    with pytest.raises(Conflict):
        invoice_service.issue(session, owner, second.id)

    invoice_service.void(session, owner, second.id, "duplicate draft")

    assert second.status.value == "void"
    assert entry.invoice_id == first.id


def _written(session):
    """Counts of everything an issue writes: audit events, jobs, numbered invoices."""
    return (
        session.query(AuditEvent).count(),
        session.query(Job).count(),
        session.query(Invoice).filter(Invoice.number.is_not(None)).count(),
    )


def _overlapping_drafts(session, owner):
    """First draft holds one time entry; second holds that entry plus a new entry and expense."""
    m = make_matter(session, US_FIRM, 1)
    old = make_time(session, m, DANA_OWNER, hours=1, rate=100)
    session.commit()
    first = invoice_service.create_draft(session, owner, m.id)
    new_entry = make_time(session, m, DANA_OWNER, hours=3, rate=100)
    new_expense = make_expense(session, m, amount=10)
    session.commit()
    second = invoice_service.create_draft(session, owner, m.id)
    assert len(second.lines) == 3
    return first, second, old, new_entry, new_expense


def test_partial_overlap_rejects_whole_issue_and_writes_nothing(session, owner):
    first, second, old, new_entry, new_expense = _overlapping_drafts(session, owner)
    invoice_service.issue(session, owner, first.id)
    before = _written(session)

    with pytest.raises(Conflict):
        invoice_service.issue(session, owner, second.id)

    assert not session.dirty and not session.new
    session.expire_all()
    assert second.status.value == "draft" and second.number is None
    assert old.invoice_id == first.id
    assert new_entry.invoice_id is None and new_expense.invoice_id is None
    assert _written(session) == before


def test_issue_that_loses_the_race_is_rejected_and_writes_nothing(session, owner, monkeypatch):
    # Simulates two issue requests in the same instant: the pre-check saw the work as free
    # (patched out here), but another invoice took it before this one could claim it.
    first, second, old, new_entry, new_expense = _overlapping_drafts(session, owner)
    invoice_service.issue(session, owner, first.id)
    before = _written(session)
    monkeypatch.setattr(invoice_service, "_ensure_sources_not_billed_elsewhere", lambda *a, **k: None)

    with pytest.raises(Conflict) as exc:
        invoice_service.issue(session, owner, second.id)

    assert "already billed" in exc.value.message
    session.expire_all()
    assert second.status.value == "draft" and second.number is None
    assert old.invoice_id == first.id
    assert new_entry.invoice_id is None and new_expense.invoice_id is None
    assert _written(session) == before
