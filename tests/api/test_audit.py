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


def test_audit_list_first_page_starts_at_newest_event(client):
    for i in range(3):
        client.post("/matters", json={"client_id": ACME, "title": f"paged {i}"}, headers=H)
    full = client.get("/audit?page=1&page_size=100", headers=H).json()
    total = full["total"]
    newest_first_ids = [e["id"] for e in full["items"]]
    assert total == len(newest_first_ids) >= 3

    page1 = client.get("/audit?page=1&page_size=2", headers=H).json()
    page2 = client.get("/audit?page=2&page_size=2", headers=H).json()
    assert page1["total"] == total
    assert [e["id"] for e in page1["items"]] == newest_first_ids[:2]
    assert [e["id"] for e in page2["items"]] == newest_first_ids[2:4]


def test_audit_list_page_past_end_is_empty(client):
    total = client.get("/audit?page=1&page_size=100", headers=H).json()["total"]
    r = client.get(f"/audit?page={total + 1}&page_size=1", headers=H).json()
    assert r["items"] == []
    assert r["total"] == total
