import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from app import trust
from app.seed import seed
from tests.conftest import headers


def test_deposit_and_balance(client):
    client.post("/trust/deposits", json={"client_id": 1, "amount": 500}, headers=headers(1))
    r = client.get("/clients/1/trust-balance", headers=headers(1))
    assert r.json()["balance"] == 500


def test_withdraw_more_than_firm_holds_is_rejected(client):
    client.post("/trust/deposits", json={"client_id": 1, "amount": 100}, headers=headers(1))
    r = client.post("/trust/withdrawals", json={"client_id": 1, "amount": 150}, headers=headers(1))
    assert r.status_code == 409


@pytest.mark.parametrize("endpoint", ["deposits", "withdrawals"])
def test_cross_firm_client_is_not_found(client, endpoint):
    r = client.post(
        f"/trust/{endpoint}",
        json={"client_id": 3, "amount": 100},
        headers=headers(1),
    )
    assert r.status_code == 404
    assert r.json() == {"detail": "client not found"}


def test_client_cannot_spend_another_clients_funds(client):
    client.post("/trust/deposits", json={"client_id": 1, "amount": 100}, headers=headers(1))
    r = client.post("/trust/withdrawals", json={"client_id": 2, "amount": 150}, headers=headers(1))

    assert r.status_code == 409
    balance = client.get("/clients/1/trust-balance", headers=headers(1))
    assert balance.json()["balance"] == 100


def test_concurrent_withdrawals_cannot_overdraw_client():
    uri = "file:trust-withdrawal-concurrency?mode=memory&cache=shared"
    conn1 = sqlite3.connect(uri, uri=True, check_same_thread=False)
    conn2 = sqlite3.connect(uri, uri=True, check_same_thread=False)
    conn1.row_factory = conn2.row_factory = sqlite3.Row
    conn1.execute("PRAGMA foreign_keys = ON")
    conn2.execute("PRAGMA foreign_keys = ON")
    barrier = Barrier(3)

    def withdraw(conn):
        barrier.wait()
        try:
            trust.withdraw(conn, 1, 1, 75)
            return "success"
        except trust.InsufficientFunds:
            return "insufficient"

    try:
        seed(conn1)
        trust.deposit(conn1, 1, 1, 100)
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(withdraw, conn) for conn in (conn1, conn2)]
            barrier.wait()
            results = [future.result() for future in futures]

        assert sorted(results) == ["insufficient", "success"]
        assert trust.client_trust_balance(conn1, 1, 1) == 25
    finally:
        conn1.close()
        conn2.close()
