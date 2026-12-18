"""Issue 14: GET /matters/search follows the ethical-wall and restricted-matter rules.

Kept in its own file so it does not collide with other open branches that edit
tests/api/test_matters.py. The base seed has no wall, so each test creates its own.
"""

from app.models import MatterAccess
from app.models.matter import AccessMode
from tests.conftest import ACME, ACME_MATTER, DANA_OWNER, PRIYA_STAFF, SAM_LAWYER, US_FIRM, headers
from tests.factories import make_matter


def _grant(session, matter_id, user_id, mode):
    session.add(MatterAccess(firm_id=US_FIRM, matter_id=matter_id, user_id=user_id, mode=mode))
    session.commit()


def _search_ids(client, user_id, q="acme"):
    r = client.get(f"/matters/search?q={q}", headers=headers(US_FIRM, user_id))
    assert r.status_code == 200
    return [h["id"] for h in r.json()]


def test_search_api_hides_walled_matter_from_blocked_user(client, session):
    _grant(session, ACME_MATTER, PRIYA_STAFF, AccessMode.BLOCK)

    assert client.get(f"/matters/{ACME_MATTER}", headers=headers(US_FIRM, PRIYA_STAFF)).status_code == 404
    assert ACME_MATTER not in _search_ids(client, PRIYA_STAFF)
    assert ACME_MATTER in _search_ids(client, SAM_LAWYER)  # not blocked: still finds it
    assert ACME_MATTER in _search_ids(client, DANA_OWNER)  # owner sees everything


def test_search_api_block_wins_over_allow_on_restricted_matter(client, session):
    """A user who is both blocked and on the allow list does not find the matter: BLOCK wins."""
    m = make_matter(session, US_FIRM, ACME, title="Acme restricted both", restricted=True)
    _grant(session, m.id, PRIYA_STAFF, AccessMode.ALLOW)
    _grant(session, m.id, PRIYA_STAFF, AccessMode.BLOCK)
    _grant(session, m.id, SAM_LAWYER, AccessMode.ALLOW)

    assert m.id not in _search_ids(client, PRIYA_STAFF)
    assert client.get(f"/matters/{m.id}", headers=headers(US_FIRM, PRIYA_STAFF)).status_code == 404
    assert m.id in _search_ids(client, SAM_LAWYER)  # allow only: finds it


def test_search_api_responsible_lawyer_finds_restricted_matter(client, session):
    """The responsible lawyer of a restricted matter finds it without an allow entry."""
    m = make_matter(session, US_FIRM, ACME, title="Acme restricted owned", restricted=True,
                    responsible_lawyer_id=SAM_LAWYER)
    session.commit()

    assert m.id in _search_ids(client, SAM_LAWYER)
    assert m.id not in _search_ids(client, PRIYA_STAFF)  # neither allowed nor responsible
