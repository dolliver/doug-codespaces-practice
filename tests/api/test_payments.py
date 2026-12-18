from tests.conftest import ACME, US_FIRM, headers

H = headers(US_FIRM)


# Helper: logs time on matter 1, drafts an invoice and issues it, returning the issued invoice.
# Payments can only be recorded against issued invoices, so every test here starts from one.
def _issued_invoice(client, hours=2):
    client.post("/matters/1/time-entries", json={"user_id": 1, "worked_on": "2026-03-02", "hours": hours}, headers=H)
    inv = client.post("/matters/1/invoices", headers=H).json()
    return client.post(f"/invoices/{inv['id']}/issue", headers=H).json()


# Pays part of an invoice, then the rest, checking partially_paid then paid.
# The status must follow the outstanding balance.
def test_partial_then_full_payment(client):
    inv = _issued_invoice(client)
    client.post(f"/invoices/{inv['id']}/payments", json={"amount": 100, "method": "bank"}, headers=H)
    assert client.get(f"/invoices/{inv['id']}", headers=H).json()["status"] == "partially_paid"
    rest = round(inv["total"] - 100, 2)
    client.post(f"/invoices/{inv['id']}/payments", json={"amount": rest, "method": "card"}, headers=H)
    assert client.get(f"/invoices/{inv['id']}", headers=H).json()["status"] == "paid"


# Tries to pay more than the invoice total and expects 400.
# Overpayments would leave a negative balance with nowhere to record it.
def test_overpayment_rejected(client):
    inv = _issued_invoice(client)
    r = client.post(f"/invoices/{inv['id']}/payments", json={"amount": inv["total"] + 50}, headers=H)
    assert r.status_code == 400


# Tries to record a payment on a draft invoice and expects 409.
# A draft can still change, so money must not be taken against it.
def test_cannot_pay_draft(client):
    client.post("/matters/1/time-entries", json={"worked_on": "2026-03-02", "hours": 1}, headers=H)
    inv = client.post("/matters/1/invoices", headers=H).json()
    assert client.post(f"/invoices/{inv['id']}/payments", json={"amount": 10}, headers=H).status_code == 409


# Deposits 1000 into trust, pays 300 of an invoice from it and checks the balance is 700.
# Paying from trust must reduce the client's trust balance by the same amount.
def test_pay_from_trust(client):
    inv = _issued_invoice(client, hours=1)
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 1000}, headers=H)
    r = client.post(f"/invoices/{inv['id']}/payments", json={"amount": 300, "method": "trust"}, headers=H)
    assert r.status_code == 201
    assert client.get(f"/clients/{ACME}/trust-balance", headers=H).json()["balance"] == 700


# Tries a trust payment when the client has no trust funds and expects 409.
# A firm must never spend client money that is not there.
def test_pay_from_trust_needs_client_funds(client):
    inv = _issued_invoice(client, hours=1)
    r = client.post(f"/invoices/{inv['id']}/payments", json={"amount": 300, "method": "trust"}, headers=H)
    assert r.status_code == 409
