from app.models.matter import AccessMode
from tests.conftest import ACME, DANA_OWNER, MURPHY_IE, PRIYA_STAFF, SAM_LAWYER, US_FIRM, headers
from tests.factories import make_matter


# Creates a matter and reads it back by id.
# Basic create and fetch round trip for the core entity.
def test_create_and_get_matter(client):
    r = client.post("/matters", json={"client_id": ACME, "title": "New matter"}, headers=headers(US_FIRM))
    assert r.status_code == 201
    mid = r.json()["id"]
    assert client.get(f"/matters/{mid}", headers=headers(US_FIRM)).json()["title"] == "New matter"


# Requests the Irish firm's matter as the US firm and expects 404.
# Tenant isolation: other firms' data must look like it does not exist.
def test_cannot_read_other_firms_matter(client):
    assert client.get("/matters/3", headers=headers(US_FIRM)).status_code == 404


# Tries to open a matter for another firm's client and expects 404.
# Stops records being linked across tenants.
def test_cannot_create_matter_for_other_firms_client(client):
    r = client.post("/matters", json={"client_id": MURPHY_IE, "title": "x"}, headers=headers(US_FIRM))
    assert r.status_code == 404


# Adds 30 matters and checks page 1 has 10 items starting with the oldest seeded matter.
# Guards pagination offsets and ordering, e.g. page 1 must not skip the first rows.
def test_list_matters_first_page(client):
    for i in range(30):
        client.post("/matters", json={"client_id": ACME, "title": f"m{i}"}, headers=headers(US_FIRM))
    page1 = client.get("/matters?page=1&page_size=10", headers=headers(US_FIRM)).json()["items"]
    assert len(page1) == 10
    assert page1[0]["title"] == "Acme v. Widgetco"


# Asks for a page of 500 and expects 422.
# The cap protects the API from very large, slow responses.
def test_page_size_is_capped(client):
    assert client.get("/matters?page_size=500", headers=headers(US_FIRM)).status_code == 422


# Makes a restricted matter and checks another lawyer gets 404 while the responsible lawyer gets 200.
# Restricted matters are only visible to people explicitly involved.
def test_restricted_matter_hidden_from_lawyer_without_access(client, session):
    m = make_matter(session, US_FIRM, ACME, restricted=True, responsible_lawyer_id=DANA_OWNER)
    session.commit()
    assert client.get(f"/matters/{m.id}", headers=headers(US_FIRM, SAM_LAWYER)).status_code == 404
    assert client.get(f"/matters/{m.id}", headers=headers(US_FIRM, DANA_OWNER)).status_code == 200


# Owner adds a lawyer to a restricted matter's allow list; the lawyer can then open it.
# Shows the allow list is how access to restricted matters is granted.
def test_allow_list_grants_access(client, session):
    m = make_matter(session, US_FIRM, ACME, restricted=True)
    session.commit()
    r = client.put(f"/matters/{m.id}/access", json={"user_id": SAM_LAWYER, "mode": AccessMode.ALLOW.value},
                   headers=headers(US_FIRM, DANA_OWNER))
    assert r.status_code == 204
    assert client.get(f"/matters/{m.id}", headers=headers(US_FIRM, SAM_LAWYER)).status_code == 200


# Owner blocks a staff user on a matter; that user then gets 404.
# Blocks support ethical walls, e.g. conflicts of interest.
def test_blocked_user_cannot_open_matter(client):
    client.put("/matters/1/access", json={"user_id": PRIYA_STAFF, "mode": "block"},
               headers=headers(US_FIRM, DANA_OWNER))
    assert client.get("/matters/1", headers=headers(US_FIRM, PRIYA_STAFF)).status_code == 404


# Has a staff user try to change matter access and expects 403.
# Otherwise staff could grant themselves access or lock others out.
def test_staff_cannot_change_access(client):
    r = client.put("/matters/1/access", json={"user_id": SAM_LAWYER, "mode": "block"},
                   headers=headers(US_FIRM, PRIYA_STAFF))
    assert r.status_code == 403


# Logs time, then tries to close the matter; expects 400 with the unbilled hours in the details.
# Closing with unbilled work would silently lose revenue.
def test_cannot_close_matter_with_unbilled_time(client):
    client.post("/matters/1/time-entries", json={"worked_on": "2026-03-02", "hours": 1}, headers=headers(US_FIRM))
    r = client.patch("/matters/1", json={"status": "closed"}, headers=headers(US_FIRM))
    assert r.status_code == 400
    assert r.json()["error"]["details"]["unbilled_hours"] == 1


# Sets a matter-specific rate for a lawyer and checks new time uses it.
# Firms agree special rates per matter, which take priority over the user's default.
def test_matter_rate_override_used_for_new_time(client):
    client.put("/matters/1/rates", json={"user_id": SAM_LAWYER, "rate": 250}, headers=headers(US_FIRM))
    r = client.post("/matters/1/time-entries", json={"user_id": SAM_LAWYER, "worked_on": "2026-03-02", "hours": 1},
                    headers=headers(US_FIRM))
    assert r.json()["rate"] == 250


# Searches for 'acme' and expects the matter whose client is Acme.
# Search matches client names, case-insensitively, not just matter titles.
def test_search_by_client_name(client):
    hits = client.get("/matters/search?q=acme", headers=headers(US_FIRM)).json()
    assert [h["title"] for h in hits] == ["Acme v. Widgetco"]


# Searches as the US firm for an Irish firm's client and expects no hits.
# Search must not leak other tenants' matters.
def test_search_is_firm_scoped(client):
    assert client.get("/matters/search?q=murphy", headers=headers(US_FIRM)).json() == []
