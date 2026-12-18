from sqlalchemy import func, select

from app.models import TrustTransaction
from app.models.trust import TrustKind
from tests.conftest import ACME, IE_FIRM, MURPHY_IE, PRIYA_STAFF, REYES, US_FIRM, headers

H = headers(US_FIRM)


def test_deposit_and_balance(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 500}, headers=H)
    assert client.get(f"/clients/{ACME}/trust-balance", headers=H).json()["balance"] == 500


def test_deposit_for_unknown_client(client):
    assert client.post("/trust/deposits", json={"client_id": 3, "amount": 5}, headers=H).status_code == 404


def test_withdraw_more_than_client_holds_is_rejected(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 100}, headers=H)
    r = client.post("/trust/withdrawals", json={"client_id": ACME, "amount": 150}, headers=H)
    assert r.status_code == 409


def test_withdraw_cannot_use_another_clients_money(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 1000}, headers=H)
    r = client.post("/trust/withdrawals", json={"client_id": REYES, "amount": 300}, headers=H)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "insufficient_funds"
    assert client.get(f"/clients/{REYES}/trust-balance", headers=H).json()["balance"] == 0
    assert client.get(f"/clients/{ACME}/trust-balance", headers=H).json()["balance"] == 1000


def test_withdraw_exact_client_balance_is_allowed(client):
    client.post("/trust/deposits", json={"client_id": REYES, "amount": 200}, headers=H)
    r = client.post("/trust/withdrawals", json={"client_id": REYES, "amount": 200}, headers=H)
    assert r.status_code == 201
    assert r.json()["client_balance"] == 0


def test_withdraw_over_client_balance_rejected_even_if_firm_holds_enough(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 1000}, headers=H)
    client.post("/trust/deposits", json={"client_id": REYES, "amount": 100}, headers=H)
    r = client.post("/trust/withdrawals", json={"client_id": REYES, "amount": 100.01}, headers=H)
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


def test_withdraw_rejected_when_firm_trust_total_is_too_low(client, session):
    # A client left negative by the old bug (built directly: the API no longer allows it).
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 1000}, headers=H)
    session.add(TrustTransaction(firm_id=US_FIRM, client_id=REYES, kind=TrustKind.WITHDRAWAL, amount=300.0))
    session.commit()
    r = client.post("/trust/withdrawals", json={"client_id": ACME, "amount": 1000}, headers=H)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "insufficient_funds"
    assert client.get(f"/clients/{ACME}/trust-balance", headers=H).json()["balance"] == 1000
    assert client.get(f"/clients/{REYES}/trust-balance", headers=H).json()["balance"] == -300
    # Within both the client's balance and the firm's total (700) it still works.
    ok = client.post("/trust/withdrawals", json={"client_id": ACME, "amount": 700}, headers=H)
    assert ok.status_code == 201
    assert ok.json()["client_balance"] == 300


def test_withdraw_unknown_and_other_firm_client_get_the_same_answer(client, session):
    ie = headers(IE_FIRM)
    client.post("/trust/deposits", json={"client_id": MURPHY_IE, "amount": 500}, headers=ie)
    before = session.scalar(select(func.count()).select_from(TrustTransaction))
    other_firm = client.post("/trust/withdrawals", json={"client_id": MURPHY_IE, "amount": 1}, headers=H)
    unknown = client.post("/trust/withdrawals", json={"client_id": 99999, "amount": 1}, headers=H)
    assert other_firm.status_code == unknown.status_code == 409
    assert other_firm.json() == unknown.json()
    assert session.scalar(select(func.count()).select_from(TrustTransaction)) == before
    assert client.get(f"/clients/{MURPHY_IE}/trust-balance", headers=ie).json()["balance"] == 500
