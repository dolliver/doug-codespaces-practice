from tests.conftest import PRIYA_STAFF, SAM_LAWYER, US_FIRM, headers

H = headers(US_FIRM)


def _log(client, hours, user_id=SAM_LAWYER, **kw):
    body = {"user_id": user_id, "worked_on": "2026-03-02", "hours": hours, **kw}
    r = client.post("/matters/1/time-entries", json=body, headers=H)
    assert r.status_code == 201, r.text
    return r.json()


def test_invoice_requires_unbilled_time(client):
    assert client.post("/matters/1/invoices", headers=H).status_code == 400


def test_draft_then_issue_assigns_number(client):
    _log(client, 2)
    draft = client.post("/matters/1/invoices", headers=H).json()
    assert draft["status"] == "draft"
    assert draft["number"] is None
    issued = client.post(f"/invoices/{draft['id']}/issue", headers=H).json()
    assert issued["status"] == "issued"
    assert issued["number"] == "INV-00001"


def test_issued_time_is_not_billed_again(client):
    _log(client, 2)
    inv = client.post("/matters/1/invoices", headers=H).json()
    client.post(f"/invoices/{inv['id']}/issue", headers=H)
    assert client.post("/matters/1/invoices", headers=H).status_code == 400


def test_non_billable_time_is_excluded(client):
    _log(client, 1)
    _log(client, 5, billable=False)
    inv = client.post("/matters/1/invoices", headers=H).json()
    assert len(inv["lines"]) == 1


def test_expenses_are_billed(client):
    _log(client, 1)
    client.post("/matters/1/expenses", json={"incurred_on": "2026-03-02", "amount": 40, "description": "Filing fee"},
                headers=H)
    inv = client.post("/matters/1/invoices", headers=H).json()
    assert {line["kind"] for line in inv["lines"]} == {"time", "expense"}


def test_invoice_totals(client):
    _log(client, 1.1)
    _log(client, 0.3)
    inv = client.post("/matters/1/invoices", headers=H).json()
    assert inv["subtotal"] == 301.70
    assert inv["tax"] == 24.89
    assert inv["total"] == 326.59


def test_staff_cannot_create_invoice(client):
    _log(client, 1)
    assert client.post("/matters/1/invoices", headers=headers(US_FIRM, PRIYA_STAFF)).status_code == 403


def test_void_releases_time(client):
    _log(client, 1)
    inv = client.post("/matters/1/invoices", headers=H).json()
    client.post(f"/invoices/{inv['id']}/issue", headers=H)
    assert client.post(f"/invoices/{inv['id']}/void", json={"reason": "wrong client"}, headers=H).status_code == 200
    assert client.post("/matters/1/invoices", headers=H).status_code == 201


def test_billed_time_cannot_be_edited(client):
    entry = _log(client, 1)
    inv = client.post("/matters/1/invoices", headers=H).json()
    client.post(f"/invoices/{inv['id']}/issue", headers=H)
    assert client.patch(f"/time-entries/{entry['id']}", json={"hours": 3}, headers=H).status_code == 409


def test_time_entry_hours_validated(client):
    r = client.post("/matters/1/time-entries", json={"worked_on": "2026-03-02", "hours": 25}, headers=H)
    assert r.status_code == 400


def test_render_us_invoice(client):
    _log(client, 2)
    inv = client.post("/matters/1/invoices", headers=H).json()
    text = client.get(f"/invoices/{inv['id']}/render", headers=H).text
    assert "Harper & Cole LLP" in text
    assert "DRAFT" in text
    assert "$431.00" in text


def test_hours_stored_in_billing_units(client):
    assert _log(client, 1.5)["hours"] == 1.5


def test_double_generate_then_issue_both_bills_once(client):
    # Issue 09: a double click creates two identical drafts; only one may be issued.
    _log(client, 2.0)
    first = client.post("/matters/1/invoices", headers=H).json()
    second = client.post("/matters/1/invoices", headers=H).json()
    assert client.post(f"/invoices/{first['id']}/issue", headers=H).status_code == 200

    r = client.post(f"/invoices/{second['id']}/issue", headers=H)

    assert r.status_code == 409
    assert r.json()["error"]["code"] == "conflict"
    statuses = sorted(i["status"] for i in client.get("/matters/1/invoices", headers=H).json())
    assert statuses == ["draft", "issued"]
