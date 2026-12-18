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


def _seed_many_matters(session, n=250):
    """n matters with distinct clients and lawyers, and a mix of billed/unbilled/non-billable time."""
    from tests.factories import make_client, make_time, make_user

    for i in range(n):
        c = make_client(session, US_FIRM)
        lawyer = make_user(session, US_FIRM)
        m = make_matter(session, US_FIRM, c.id, responsible_lawyer_id=lawyer.id if i % 3 else None)
        make_time(session, m, DANA_OWNER, hours=0.5 * (i % 4))
        make_time(session, m, DANA_OWNER, hours=2.0, billable=False)
    session.commit()
    session.expire_all()


def test_list_matters_query_count_is_constant(client, session, query_counter):
    # Issue 11: matters list ran one query per row (N+1). Uses page=1 for both sizes; with the
    # issue 04 offset bug page=1 is rows 10-19 / 100-199, still full pages, so both cases hold.
    _seed_many_matters(session)
    counts = {}
    for size in (10, 100):
        session.expire_all()
        with query_counter() as q:
            r = client.get(f"/matters?page=1&page_size={size}", headers=headers(US_FIRM))
        assert r.status_code == 200
        assert len(r.json()["items"]) == size
        counts[size] = q.count
    assert counts[100] == counts[10], counts
    assert counts[100] <= 8, counts  # auth + count + page + 2 eager loads + one hours query


def test_list_matters_values_match_per_row_lookup(client, session):
    # Same response values as the old per-row code: client name, lawyer name, unbilled hours.
    from app.models import Matter
    from app.repositories.billing import TimeEntryRepository

    _seed_many_matters(session, n=120)
    items = client.get("/matters?page=1&page_size=100", headers=headers(US_FIRM)).json()["items"]
    assert items
    repo = TimeEntryRepository(session, US_FIRM)
    for item in items:
        m = session.get(Matter, item["id"])
        assert item["client_name"] == m.client.name
        assert item["responsible_lawyer"] == (m.responsible_lawyer.name if m.responsible_lawyer else None)
        assert item["unbilled_hours"] == repo.unbilled_hours(m.id)


def test_list_matters_unbilled_hours_default_to_zero(client, session):
    # Review R-44-2: matters with no unbilled time get no row from the grouped hours query
    # and must still list with 0.0. The four cases are seeded twice so that a 4-row page holds
    # one full set with or without the issue 04 offset bug (rows 4-7 today, rows 0-3 once fixed).
    from app.models import Invoice
    from tests.factories import make_client, make_time

    c = make_client(session, US_FIRM)
    for _ in range(2):
        make_matter(session, US_FIRM, c.id, title="no entries")
        non_billable = make_matter(session, US_FIRM, c.id, title="non-billable only")
        make_time(session, non_billable, DANA_OWNER, hours=3.0, billable=False)
        billed = make_matter(session, US_FIRM, c.id, title="billed only")
        invoice = Invoice(firm_id=US_FIRM, matter_id=billed.id)
        session.add(invoice)
        session.flush()
        make_time(session, billed, DANA_OWNER, hours=4.0, invoice_id=invoice.id)
        unbilled = make_matter(session, US_FIRM, c.id, title="unbilled")
        make_time(session, unbilled, DANA_OWNER, hours=1.5)
    session.commit()
    session.expire_all()

    r = client.get(f"/matters?client_id={c.id}&page=1&page_size=4", headers=headers(US_FIRM))
    assert r.status_code == 200
    assert {i["title"]: i["unbilled_hours"] for i in r.json()["items"]} == {
        "no entries": 0.0,
        "non-billable only": 0.0,
        "billed only": 0.0,
        "unbilled": 1.5,
    }
