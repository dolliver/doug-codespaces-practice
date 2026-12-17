from tests.conftest import ACME, PRIYA_STAFF, US_FIRM, headers

H = headers(US_FIRM)


def test_deposit_and_balance(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 500}, headers=H)
    assert client.get(f"/clients/{ACME}/trust-balance", headers=H).json()["balance"] == 500


def test_deposit_for_unknown_client(client):
    assert client.post("/trust/deposits", json={"client_id": 3, "amount": 5}, headers=H).status_code == 404


def test_withdraw_more_than_firm_holds_is_rejected(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 100}, headers=H)
    r = client.post("/trust/withdrawals", json={"client_id": ACME, "amount": 150}, headers=H)
    assert r.status_code == 409


def test_staff_cannot_withdraw(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 100}, headers=H)
    r = client.post("/trust/withdrawals", json={"client_id": ACME, "amount": 10}, headers=headers(US_FIRM, PRIYA_STAFF))
    assert r.status_code == 403


def test_ledger_running_balance(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 100}, headers=H)
    client.post("/trust/withdrawals", json={"client_id": ACME, "amount": 30}, headers=H)
    rows = client.get(f"/clients/{ACME}/trust-ledger", headers=H).json()
    assert [r["balance"] for r in rows] == [100, 70]
