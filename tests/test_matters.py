from tests.conftest import headers


def test_create_and_get_matter(client):
    r = client.post("/matters", json={"client_id": 1, "title": "New matter"}, headers=headers(1))
    assert r.status_code == 201
    mid = r.json()["id"]
    assert client.get(f"/matters/{mid}", headers=headers(1)).json()["title"] == "New matter"


def test_cannot_read_other_firms_matter(client):
    # matter 3 belongs to firm 2
    assert client.get("/matters/3", headers=headers(1)).status_code == 404


def test_cannot_create_matter_for_other_firms_client(client):
    r = client.post("/matters", json={"client_id": 3, "title": "x"}, headers=headers(1))
    assert r.status_code == 404


def create_matters(client):
    for i in range(30):
        client.post("/matters", json={"client_id": 1, "title": f"m{i}"}, headers=headers(1))


def test_list_matters_first_page(client):
    create_matters(client)
    page1 = client.get("/matters?page=1&page_size=10", headers=headers(1)).json()["items"]
    assert len(page1) == 10
    assert page1[0]["title"] == "Acme v. Widgetco"


def test_list_matters_second_page(client):
    create_matters(client)
    page2 = client.get("/matters?page=2&page_size=10", headers=headers(1)).json()["items"]
    assert len(page2) == 10
    assert page2[0]["title"] == "m8"
