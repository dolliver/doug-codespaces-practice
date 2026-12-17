from tests.conftest import headers


def test_deposit_and_balance(client):
    client.post("/trust/deposits", json={"client_id": 1, "amount": 500}, headers=headers(1))
    r = client.get("/clients/1/trust-balance", headers=headers(1))
    assert r.json()["balance"] == 500


def test_withdraw_more_than_firm_holds_is_rejected(client):
    client.post("/trust/deposits", json={"client_id": 1, "amount": 100}, headers=headers(1))
    r = client.post("/trust/withdrawals", json={"client_id": 1, "amount": 150}, headers=headers(1))
    assert r.status_code == 409
