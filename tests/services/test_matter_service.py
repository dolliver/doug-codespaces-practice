from app.core.pagination import PageParams
from app.models import MatterAccess
from app.models.matter import AccessMode
from app.services import matter_service
from tests.conftest import (
    ACME,
    ACME_MATTER,
    AOIFE_OWNER_IE,
    DANA_OWNER,
    PRIYA_STAFF,
    SAM_LAWYER,
    US_FIRM,
    as_user,
)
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


def _search_ids(session, user_id, q="acme"):
    return [h["id"] for h in matter_service.search_matters(session, as_user(session, user_id), q)]


def test_search_hides_matter_from_blocked_user(session):
    """Issue 14: an ethical wall (BLOCK) must also hide the matter from search."""
    session.add(MatterAccess(firm_id=US_FIRM, matter_id=ACME_MATTER, user_id=PRIYA_STAFF, mode=AccessMode.BLOCK))
    session.commit()

    assert ACME_MATTER not in _search_ids(session, PRIYA_STAFF)
    assert ACME_MATTER in _search_ids(session, SAM_LAWYER)  # not blocked: still finds it
    assert ACME_MATTER in _search_ids(session, DANA_OWNER)  # owner sees everything


def test_search_restricted_matter_only_for_allowed_users(session):
    m = make_matter(session, US_FIRM, ACME, title="Acme restricted", restricted=True)
    session.add(MatterAccess(firm_id=US_FIRM, matter_id=m.id, user_id=SAM_LAWYER, mode=AccessMode.ALLOW))
    session.commit()

    assert m.id not in _search_ids(session, PRIYA_STAFF)
    assert m.id in _search_ids(session, SAM_LAWYER)
    assert m.id in _search_ids(session, DANA_OWNER)


def test_search_never_returns_other_firm_matters(session):
    assert ACME_MATTER not in _search_ids(session, AOIFE_OWNER_IE)
