from tests.conftest import US_FIRM, headers

H = headers(US_FIRM)


def test_clients_list_first_page_starts_at_first_client(client):
    for i in range(3):
        assert client.post("/clients", json={"name": f"Paged client {i}"}, headers=H).status_code == 201
    full = client.get("/clients?page=1&page_size=100", headers=H).json()
    total = full["total"]
    by_name_ids = [c["id"] for c in full["items"]]
    assert total == len(by_name_ids) >= 3

    page1 = client.get("/clients?page=1&page_size=2", headers=H).json()
    page2 = client.get("/clients?page=2&page_size=2", headers=H).json()
    assert page1["total"] == total
    assert [c["id"] for c in page1["items"]] == by_name_ids[:2]
    assert [c["id"] for c in page2["items"]] == by_name_ids[2:4]


def test_clients_list_pages_have_no_gap_or_repeat(client):
    for i in range(3):
        assert client.post("/clients", json={"name": f"Paged client {i}"}, headers=H).status_code == 201
    full = client.get("/clients?page=1&page_size=100", headers=H).json()
    by_name_ids = [c["id"] for c in full["items"]]

    paged_ids = []
    for page in range(1, full["total"] // 2 + 3):
        paged_ids += [c["id"] for c in client.get(f"/clients?page={page}&page_size=2", headers=H).json()["items"]]
    assert paged_ids == by_name_ids
    assert len(set(paged_ids)) == len(paged_ids)
