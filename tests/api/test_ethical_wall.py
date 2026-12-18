from datetime import date, timedelta

import pytest

from app.models.user import Role
from tests.conftest import ACME_MATTER, DANA_OWNER, IE_FIRM, PRIYA_STAFF, SAM_LAWYER, US_FIRM, headers
from tests.factories import make_user

OWNER = headers(US_FIRM, DANA_OWNER)
PRIYA = headers(US_FIRM, PRIYA_STAFF)
SAM = headers(US_FIRM, SAM_LAWYER)
OTHER_FIRM = headers(IE_FIRM)


# Puts Priya behind an ethical wall on Acme v. Widgetco, as issue #14 describes.
def _wall_off_priya(client) -> None:
    r = client.put(f"/matters/{ACME_MATTER}/access", json={"user_id": PRIYA_STAFF, "mode": "block"}, headers=OWNER)
    assert r.status_code == 204


# Search must apply the same visibility rule as GET /matters/{id}: the blocked user and another
# firm do not find the walled matter; the owner and the unblocked lawyer still do (#14).
@pytest.mark.parametrize(
    ("caller", "visible"),
    [(PRIYA, False), (SAM, True), (OWNER, True), (OTHER_FIRM, False)],
    ids=["blocked-staff", "unblocked-lawyer", "owner", "other-firm"],
)
def test_search_respects_ethical_wall(client, caller: dict, visible: bool):
    _wall_off_priya(client)
    r = client.get("/matters/search", params={"q": "acme"}, headers=caller)
    assert r.status_code == 200
    assert (ACME_MATTER in [hit["id"] for hit in r.json()]) is visible


# The blocked user also gets 404 when opening the matter directly; search must agree with it.
def test_blocked_user_gets_404_on_walled_matter(client):
    _wall_off_priya(client)
    assert client.get(f"/matters/{ACME_MATTER}", headers=PRIYA).status_code == 404


# Restricted matters are hidden from staff without an ALLOW entry, in search as in the list.
def test_search_hides_restricted_matter_without_allow(client):
    r = client.patch(f"/matters/{ACME_MATTER}", json={"restricted": True}, headers=OWNER)
    assert r.status_code == 200
    hits = client.get("/matters/search", params={"q": "acme"}, headers=PRIYA).json()
    assert ACME_MATTER not in [hit["id"] for hit in hits]


# Upcoming deadlines must not list deadlines of a matter the caller cannot see (sibling of #14).
@pytest.mark.parametrize(
    ("caller", "visible"),
    [(PRIYA, False), (SAM, True), (OWNER, True), (OTHER_FIRM, False)],
    ids=["blocked-staff", "unblocked-lawyer", "owner", "other-firm"],
)
def test_upcoming_deadlines_respect_ethical_wall(client, caller: dict, visible: bool):
    starts_on = (date.today() + timedelta(days=45)).isoformat()
    ev = client.post(
        f"/matters/{ACME_MATTER}/events", json={"title": "Motion hearing", "starts_on": starts_on}, headers=OWNER
    )
    assert ev.status_code == 201
    _wall_off_priya(client)
    r = client.get("/deadlines/upcoming", params={"days": 60}, headers=caller)
    assert r.status_code == 200
    assert (ACME_MATTER in [d["matter_id"] for d in r.json()]) is visible


# A restricted matter stays visible to the users the rule lets in: a staff user with an ALLOW entry and
# the responsible lawyer (Sam) find it in search and see its deadline in upcoming; staff without ALLOW
# see neither. Covers the allow and responsible-lawyer branches of visible_matters_filter (#14).
@pytest.mark.parametrize(
    ("caller", "visible"),
    [("allowed-staff", True), ("responsible-lawyer", True), ("other-staff", False)],
    ids=["allowed-staff", "responsible-lawyer", "other-staff"],
)
def test_restricted_matter_visible_to_allowed_users(client, session, caller: str, visible: bool):
    other_staff = make_user(session, US_FIRM, role=Role.STAFF)
    session.commit()
    starts_on = (date.today() + timedelta(days=45)).isoformat()
    ev = client.post(
        f"/matters/{ACME_MATTER}/events", json={"title": "Motion hearing", "starts_on": starts_on}, headers=OWNER
    )
    assert ev.status_code == 201
    assert client.patch(f"/matters/{ACME_MATTER}", json={"restricted": True}, headers=OWNER).status_code == 200
    r = client.put(f"/matters/{ACME_MATTER}/access", json={"user_id": PRIYA_STAFF, "mode": "allow"}, headers=OWNER)
    assert r.status_code == 204
    who = {"allowed-staff": PRIYA, "responsible-lawyer": SAM, "other-staff": headers(US_FIRM, other_staff.id)}[caller]

    hits = client.get("/matters/search", params={"q": "acme"}, headers=who)
    assert hits.status_code == 200
    assert (ACME_MATTER in [hit["id"] for hit in hits.json()]) is visible
    upcoming = client.get("/deadlines/upcoming", params={"days": 60}, headers=who)
    assert upcoming.status_code == 200
    assert (ACME_MATTER in [d["matter_id"] for d in upcoming.json()]) is visible
