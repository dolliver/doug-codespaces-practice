from tests.conftest import ACME, US_FIRM, headers

H = headers(US_FIRM)


def _issued_invoice(client, hours=2):
    client.post("/matters/1/time-entries", json={"user_id": 1, "worked_on": "2026-03-02", "hours": hours}, headers=H)
    inv = client.post("/matters/1/invoices", headers=H).json()
    return client.post(f"/invoices/{inv['id']}/issue", headers=H).json()


def test_partial_then_full_payment(client):
    inv = _issued_invoice(client)
    client.post(f"/invoices/{inv['id']}/payments", json={"amount": 100, "method": "bank"}, headers=H)
    assert client.get(f"/invoices/{inv['id']}", headers=H).json()["status"] == "partially_paid"
    rest = round(inv["total"] - 100, 2)
    client.post(f"/invoices/{inv['id']}/payments", json={"amount": rest, "method": "card"}, headers=H)
    assert client.get(f"/invoices/{inv['id']}", headers=H).json()["status"] == "paid"


def test_overpayment_rejected(client):
    inv = _issued_invoice(client)
    r = client.post(f"/invoices/{inv['id']}/payments", json={"amount": inv["total"] + 50}, headers=H)
    assert r.status_code == 400


def test_cannot_pay_draft(client):
    client.post("/matters/1/time-entries", json={"worked_on": "2026-03-02", "hours": 1}, headers=H)
    inv = client.post("/matters/1/invoices", headers=H).json()
    assert client.post(f"/invoices/{inv['id']}/payments", json={"amount": 10}, headers=H).status_code == 409


def test_pay_from_trust(client):
    inv = _issued_invoice(client, hours=1)
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 1000}, headers=H)
    r = client.post(f"/invoices/{inv['id']}/payments", json={"amount": 300, "method": "trust"}, headers=H)
    assert r.status_code == 201
    assert client.get(f"/clients/{ACME}/trust-balance", headers=H).json()["balance"] == 700


def test_pay_from_trust_needs_client_funds(client):
    inv = _issued_invoice(client, hours=1)
    r = client.post(f"/invoices/{inv['id']}/payments", json={"amount": 300, "method": "trust"}, headers=H)
    assert r.status_code == 409
