from tests.conftest import ACME, SAM_LAWYER, US_FIRM, headers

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
