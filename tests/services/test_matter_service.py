from app.core.pagination import PageParams
from app.services import matter_service
from tests.conftest import ACME, DANA_OWNER, US_FIRM, as_user
from tests.factories import make_matter, make_time


def test_summary_includes_unbilled_hours(session):
    m = make_matter(session, US_FIRM, ACME)
    make_time(session, m, DANA_OWNER, hours=1.5)
    make_time(session, m, DANA_OWNER, hours=0.5, billable=False)
    session.commit()
    from app.repositories.billing import TimeEntryRepository

    summary = matter_service.matter_summary(m, TimeEntryRepository(session, US_FIRM))
    assert summary["unbilled_hours"] == 1.5
    assert summary["client_name"] == "Acme Corp"


def test_list_matters_total(session):
    result = matter_service.list_matters(session, as_user(session, DANA_OWNER), PageParams(page=1, page_size=50))
    assert result["total"] == 2


def test_summary_needs_a_repo_or_precomputed_hours(session):
    # Review R-44-3: calling with neither argument is a programming error; fail with a clear message.
    import pytest

    m = make_matter(session, US_FIRM, ACME)
    session.commit()
    with pytest.raises(ValueError, match="time_repo or unbilled_hours"):
        matter_service.matter_summary(m)
    assert matter_service.matter_summary(m, unbilled_hours=0.0)["unbilled_hours"] == 0.0
