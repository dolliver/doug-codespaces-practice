import pytest
from sqlalchemy import func, select

from app.models import MatterRate
from app.models.matter import AccessMode
from tests.conftest import ACME, DANA_OWNER, MURPHY_IE, PRIYA_STAFF, SAM_LAWYER, US_FIRM, headers
from tests.factories import make_matter


def test_create_and_get_matter(client):
    r = client.post("/matters", json={"client_id": ACME, "title": "New matter"}, headers=headers(US_FIRM))
    assert r.status_code == 201
    mid = r.json()["id"]
    assert client.get(f"/matters/{mid}", headers=headers(US_FIRM)).json()["title"] == "New matter"


def test_cannot_read_other_firms_matter(client):
    assert client.get("/matters/3", headers=headers(US_FIRM)).status_code == 404


def test_cannot_create_matter_for_other_firms_client(client):
    r = client.post("/matters", json={"client_id": MURPHY_IE, "title": "x"}, headers=headers(US_FIRM))
    assert r.status_code == 404


def test_list_matters_first_page(client):
    for i in range(30):
        client.post("/matters", json={"client_id": ACME, "title": f"m{i}"}, headers=headers(US_FIRM))
    page1 = client.get("/matters?page=1&page_size=10", headers=headers(US_FIRM)).json()["items"]
    assert len(page1) == 10
    assert page1[0]["title"] == "Acme v. Widgetco"


def test_page_size_is_capped(client):
    assert client.get("/matters?page_size=500", headers=headers(US_FIRM)).status_code == 422


def test_restricted_matter_hidden_from_lawyer_without_access(client, session):
    m = make_matter(session, US_FIRM, ACME, restricted=True, responsible_lawyer_id=DANA_OWNER)
    session.commit()
    assert client.get(f"/matters/{m.id}", headers=headers(US_FIRM, SAM_LAWYER)).status_code == 404
    assert client.get(f"/matters/{m.id}", headers=headers(US_FIRM, DANA_OWNER)).status_code == 200


def test_allow_list_grants_access(client, session):
    m = make_matter(session, US_FIRM, ACME, restricted=True)
    session.commit()
    r = client.put(f"/matters/{m.id}/access", json={"user_id": SAM_LAWYER, "mode": AccessMode.ALLOW.value},
                   headers=headers(US_FIRM, DANA_OWNER))
    assert r.status_code == 204
    assert client.get(f"/matters/{m.id}", headers=headers(US_FIRM, SAM_LAWYER)).status_code == 200


def test_blocked_user_cannot_open_matter(client):
    client.put("/matters/1/access", json={"user_id": PRIYA_STAFF, "mode": "block"},
               headers=headers(US_FIRM, DANA_OWNER))
    assert client.get("/matters/1", headers=headers(US_FIRM, PRIYA_STAFF)).status_code == 404


def test_staff_cannot_change_access(client):
    r = client.put("/matters/1/access", json={"user_id": SAM_LAWYER, "mode": "block"},
                   headers=headers(US_FIRM, PRIYA_STAFF))
    assert r.status_code == 403


def test_cannot_close_matter_with_unbilled_time(client):
    client.post("/matters/1/time-entries", json={"worked_on": "2026-03-02", "hours": 1}, headers=headers(US_FIRM))
    r = client.patch("/matters/1", json={"status": "closed"}, headers=headers(US_FIRM))
    assert r.status_code == 400
    assert r.json()["error"]["details"]["unbilled_hours"] == 1


def test_matter_rate_override_used_for_new_time(client):
    client.put("/matters/1/rates", json={"user_id": SAM_LAWYER, "rate": 250}, headers=headers(US_FIRM))
    r = client.post("/matters/1/time-entries", json={"user_id": SAM_LAWYER, "worked_on": "2026-03-02", "hours": 1},
                    headers=headers(US_FIRM))
    assert r.json()["rate"] == 250


def test_search_by_client_name(client):
    hits = client.get("/matters/search?q=acme", headers=headers(US_FIRM)).json()
    assert [h["title"] for h in hits] == ["Acme v. Widgetco"]


def test_search_is_firm_scoped(client):
    assert client.get("/matters/search?q=murphy", headers=headers(US_FIRM)).json() == []


def test_negative_matter_rate_rejected(client, session):
    # Issue 17: a typo like -250 must not become a matter rate (it would bill negative time lines).
    rows_before = session.scalar(select(func.count()).select_from(MatterRate))
    r = client.put("/matters/1/rates", json={"user_id": SAM_LAWYER, "rate": -250}, headers=headers(US_FIRM))
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "validation_failed"
    # Nothing is written and nothing is audited for a rejected rate.
    assert session.scalar(select(func.count()).select_from(MatterRate)) == rows_before
    assert "matter.rate_set" not in client.get("/audit/export.csv", headers=headers(US_FIRM)).text
    entry = client.post(
        "/matters/1/time-entries",
        json={"user_id": SAM_LAWYER, "worked_on": "2026-03-02", "hours": 1},
        headers=headers(US_FIRM),
    )
    assert entry.json()["rate"] >= 0


def test_zero_matter_rate_allowed(client):
    r = client.put("/matters/1/rates", json={"user_id": SAM_LAWYER, "rate": 0}, headers=headers(US_FIRM))
    assert r.status_code == 200


@pytest.mark.parametrize("literal", ["NaN", "Infinity", "-Infinity"])
def test_non_finite_matter_rate_rejected(client, session, literal):
    # The JSON parser accepts these literals, so they reach the service as floats.
    rows_before = session.scalar(select(func.count()).select_from(MatterRate))
    body = f'{{"user_id": {SAM_LAWYER}, "rate": {literal}}}'
    r = client.put(
        "/matters/1/rates", content=body, headers={**headers(US_FIRM), "Content-Type": "application/json"}
    )
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "validation_failed"
    assert session.scalar(select(func.count()).select_from(MatterRate)) == rows_before


def test_staff_cannot_set_matter_rate(client):
    r = client.put("/matters/1/rates", json={"user_id": SAM_LAWYER, "rate": 250}, headers=headers(US_FIRM, PRIYA_STAFF))
    assert r.status_code == 403
    assert "matter.rate_set" not in client.get("/audit/export.csv", headers=headers(US_FIRM)).text
