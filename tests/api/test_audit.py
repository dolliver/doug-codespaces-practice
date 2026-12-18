import ast
import csv
import io

from tests.conftest import ACME, PRIYA_STAFF, SAM_LAWYER, US_FIRM, headers

H = headers(US_FIRM)


def test_matter_creation_is_audited(client):
    client.post("/matters", json={"client_id": ACME, "title": "Audited"}, headers=H)
    csv_text = client.get("/audit/export.csv", headers=H).text
    assert "matter.created" in csv_text


def test_trust_deposit_is_audited(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 10}, headers=H)
    assert "trust.deposit" in client.get("/audit/export.csv", headers=H).text


def test_only_owner_reads_audit(client):
    assert client.get("/audit/export.csv", headers=headers(US_FIRM, SAM_LAWYER)).status_code == 403


def test_trust_withdrawal_is_audited_with_actor_and_amount(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 500}, headers=H)
    r = client.post("/trust/withdrawals", json={"client_id": ACME, "amount": 120}, headers=headers(US_FIRM, SAM_LAWYER))
    assert r.status_code == 201, r.text
    tx_id = client.get(f"/clients/{ACME}/trust-ledger", headers=H).json()[-1]["id"]
    rows = list(csv.DictReader(io.StringIO(client.get("/audit/export.csv", headers=H).text)))
    withdrawals = [row for row in rows if row["action"] == "trust.withdrawal"]
    assert len(withdrawals) == 1
    event = withdrawals[0]
    assert event["actor_id"] == str(SAM_LAWYER)
    assert event["entity_type"] == "trust_transaction"
    assert event["entity_id"] == str(tx_id)
    assert ast.literal_eval(event["details"]) == {"client_id": ACME, "amount": 120}


def test_rejected_trust_withdrawal_is_not_audited(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 10}, headers=H)
    assert client.post("/trust/withdrawals", json={"client_id": ACME, "amount": 50}, headers=H).status_code == 409
    assert "trust.withdrawal" not in client.get("/audit/export.csv", headers=H).text


def test_staff_trust_withdrawal_is_forbidden_and_not_audited(client):
    client.post("/trust/deposits", json={"client_id": ACME, "amount": 500}, headers=H)
    r = client.post("/trust/withdrawals", json={"client_id": ACME, "amount": 50}, headers=headers(US_FIRM, PRIYA_STAFF))
    assert r.status_code == 403, r.text
    assert "trust.withdrawal" not in client.get("/audit/export.csv", headers=H).text
    assert [tx["kind"] for tx in client.get(f"/clients/{ACME}/trust-ledger", headers=H).json()] == ["deposit"]
