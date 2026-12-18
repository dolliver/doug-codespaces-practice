from app.core.pagination import PageParams
from app.services import matter_service
from tests.conftest import ACME, DANA_OWNER, US_FIRM, as_user
from tests.factories import make_matter, make_time


# Builds a matter summary with billable and non-billable time and checks only billable hours count.
# Also checks the client name is included, since lists show it next to the matter.
def test_summary_includes_unbilled_hours(session):
    m = make_matter(session, US_FIRM, ACME)
    make_time(session, m, DANA_OWNER, hours=1.5)
    make_time(session, m, DANA_OWNER, hours=0.5, billable=False)
    session.commit()
    from app.repositories.billing import TimeEntryRepository

    summary = matter_service.matter_summary(m, TimeEntryRepository(session, US_FIRM))
    assert summary["unbilled_hours"] == 1.5
    assert summary["client_name"] == "Acme Corp"


# Lists matters for the US firm and checks the total is the 2 seeded matters.
# The total drives pagination and must only count the firm's own matters.
def test_list_matters_total(session):
    result = matter_service.list_matters(session, as_user(session, DANA_OWNER), PageParams(page=1, page_size=50))
    assert result["total"] == 2
