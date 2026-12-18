from tests.conftest import ACME, PRIYA_STAFF, US_FIRM, headers

H = headers(US_FIRM)


# Deposits 500 and checks the client's trust balance is 500.
# Basic check that deposits show in the balance.
def test_deposit_and_balance(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 500}, headers=H)
    assert client.get(f"/clients/{ACME}/trust-balance", headers=H).json()["balance"] == 500


# Deposits for a client id that belongs to another firm and expects 404.
# Trust money can only be recorded against the firm's own clients.
def test_deposit_for_unknown_client(client):
    assert client.post("/trust/deposits", json={"client_id": 3, "amount": 5}, headers=H).status_code == 404


# Deposits 100, tries to withdraw 150 and expects 409.
# Trust accounts must never be overdrawn.
def test_withdraw_more_than_firm_holds_is_rejected(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 100}, headers=H)
    r = client.post("/trust/withdrawals", json={"client_id": ACME, "amount": 150}, headers=H)
    assert r.status_code == 409


# Has a staff user try a trust withdrawal and expects 403.
# Moving client money out is limited to more senior roles.
def test_staff_cannot_withdraw(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 100}, headers=H)
    r = client.post("/trust/withdrawals", json={"client_id": ACME, "amount": 10}, headers=headers(US_FIRM, PRIYA_STAFF))
    assert r.status_code == 403


# Deposits 100, withdraws 30 and checks the ledger rows show balances 100 then 70.
# The ledger carries a running balance so each row can be reconciled.
def test_ledger_running_balance(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 100}, headers=H)
    client.post("/trust/withdrawals", json={"client_id": ACME, "amount": 30}, headers=H)
    rows = client.get(f"/clients/{ACME}/trust-ledger", headers=H).json()
    assert [r["balance"] for r in rows] == [100, 70]
