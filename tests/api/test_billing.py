from tests.conftest import PRIYA_STAFF, SAM_LAWYER, US_FIRM, headers

H = headers(US_FIRM)


# Helper: logs a time entry on matter 1 through the API and returns the created entry.
# Asserts the 201 here so a failing setup step shows its response text instead of a confusing later error.
def _log(client, hours, user_id=SAM_LAWYER, **kw):
    body = {"user_id": user_id, "worked_on": "2026-03-02", "hours": hours, **kw}
    r = client.post("/matters/1/time-entries", json=body, headers=H)
    assert r.status_code == 201, r.text
    return r.json()


# Tries to draft an invoice for a matter with nothing to bill and expects 400.
# Stops empty invoices from being created.
def test_invoice_requires_unbilled_time(client):
    assert client.post("/matters/1/invoices", headers=H).status_code == 400


# Drafts an invoice, then issues it, checking status and number at each step.
# Numbers are only assigned on issue so drafts do not use up the sequence.
def test_draft_then_issue_assigns_number(client):
    _log(client, 2)
    draft = client.post("/matters/1/invoices", headers=H).json()
    assert draft["status"] == "draft"
    assert draft["number"] is None
    issued = client.post(f"/invoices/{draft['id']}/issue", headers=H).json()
    assert issued["status"] == "issued"
    assert issued["number"] == "INV-00001"


# Issues an invoice, then expects a second draft for the same matter to fail.
# Time already on an issued invoice must never be billed twice.
def test_issued_time_is_not_billed_again(client):
    _log(client, 2)
    inv = client.post("/matters/1/invoices", headers=H).json()
    client.post(f"/invoices/{inv['id']}/issue", headers=H)
    assert client.post("/matters/1/invoices", headers=H).status_code == 400


# Logs one billable and one non-billable entry and expects a single invoice line.
# Non-billable work is tracked for reporting but never charged.
def test_non_billable_time_is_excluded(client):
    _log(client, 1)
    _log(client, 5, billable=False)
    inv = client.post("/matters/1/invoices", headers=H).json()
    assert len(inv["lines"]) == 1


# Adds a time entry and an expense and checks the invoice has both line kinds.
# Expenses are passed on to the client alongside time.
def test_expenses_are_billed(client):
    _log(client, 1)
    client.post("/matters/1/expenses", json={"incurred_on": "2026-03-02", "amount": 40, "description": "Filing fee"},
                headers=H)
    inv = client.post("/matters/1/invoices", headers=H).json()
    assert {line["kind"] for line in inv["lines"]} == {"time", "expense"}


# Bills 1.1h and 0.3h and checks subtotal, tax and total to the cent.
# Uses awkward decimals on purpose to catch floating-point and rounding mistakes in money maths.
def test_invoice_totals(client):
    _log(client, 1.1)
    _log(client, 0.3)
    inv = client.post("/matters/1/invoices", headers=H).json()
    assert inv["subtotal"] == 301.70
    assert inv["tax"] == 24.89
    assert inv["total"] == 326.59


# Has a staff user try to draft an invoice and expects 403.
# Billing is restricted to lawyers and owners.
def test_staff_cannot_create_invoice(client):
    _log(client, 1)
    assert client.post("/matters/1/invoices", headers=headers(US_FIRM, PRIYA_STAFF)).status_code == 403


# Issues and voids an invoice, then checks a new draft can be created for the matter.
# Voiding must free the time entries so the work can be billed again correctly.
def test_void_releases_time(client):
    _log(client, 1)
    inv = client.post("/matters/1/invoices", headers=H).json()
    client.post(f"/invoices/{inv['id']}/issue", headers=H)
    assert client.post(f"/invoices/{inv['id']}/void", json={"reason": "wrong client"}, headers=H).status_code == 200
    assert client.post("/matters/1/invoices", headers=H).status_code == 201


# Tries to change the hours of an entry on an issued invoice and expects 409.
# Editing billed time would make the entry disagree with the invoice sent to the client.
def test_billed_time_cannot_be_edited(client):
    entry = _log(client, 1)
    inv = client.post("/matters/1/invoices", headers=H).json()
    client.post(f"/invoices/{inv['id']}/issue", headers=H)
    assert client.patch(f"/time-entries/{entry['id']}", json={"hours": 3}, headers=H).status_code == 409


# Posts a 25 hour entry for a single day and expects 400.
# More than 24 hours in a day is always a data entry mistake.
def test_time_entry_hours_validated(client):
    r = client.post("/matters/1/time-entries", json={"worked_on": "2026-03-02", "hours": 25}, headers=H)
    assert r.status_code == 400


# Renders a draft invoice for the US firm and checks firm name, DRAFT marker and dollar total.
# Covers the text rendering path and US money formatting end to end.
def test_render_us_invoice(client):
    _log(client, 2)
    inv = client.post("/matters/1/invoices", headers=H).json()
    text = client.get(f"/invoices/{inv['id']}/render", headers=H).text
    assert "Harper & Cole LLP" in text
    assert "DRAFT" in text
    assert "$431.00" in text


# Logs 1.5 hours and checks 1.5 comes back.
# Hours are stored in billing increments; a value on an increment must not change.
def test_hours_stored_in_billing_units(client):
    assert _log(client, 1.5)["hours"] == 1.5
