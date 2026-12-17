from tests.conftest import IE_FIRM, US_FIRM, headers

H = headers(US_FIRM)
IE_H = headers(IE_FIRM)
DOC = {"filename": "brief.pdf", "content_type": "application/pdf", "size_bytes": 1200}


def test_create_and_list(client):
    r = client.post("/matters/1/documents", json=DOC, headers=H)
    assert r.status_code == 201
    assert r.json()["versions"][0]["version"] == 1
    assert [d["filename"] for d in client.get("/matters/1/documents", headers=H).json()] == ["brief.pdf"]


def test_get_own_document(client):
    doc = client.post("/matters/1/documents", json=DOC, headers=H).json()
    assert client.get(f"/documents/{doc['id']}", headers=H).status_code == 200


def test_cannot_get_other_firms_document(client):
    doc = client.post("/matters/1/documents", json=DOC, headers=H).json()
    assert client.get(f"/documents/{doc['id']}", headers=IE_H).status_code == 404


def test_new_version_increments(client):
    doc = client.post("/matters/1/documents", json=DOC, headers=H).json()
    v = client.post(f"/documents/{doc['id']}/versions", json={"size_bytes": 1500}, headers=H).json()
    assert v["version"] == 2


def test_cannot_add_version_to_other_firms_document(client):
    doc = client.post("/matters/1/documents", json=DOC, headers=H).json()
    r = client.post(f"/documents/{doc['id']}/versions", json={"size_bytes": 1500}, headers=IE_H)
    assert r.status_code == 404


def test_deleted_document_not_listed(client):
    doc = client.post("/matters/1/documents", json=DOC, headers=H).json()
    assert client.delete(f"/documents/{doc['id']}", headers=H).status_code == 204
    assert client.get("/matters/1/documents", headers=H).json() == []


def test_cannot_upload_to_other_firms_matter(client):
    assert client.post("/matters/3/documents", json=DOC, headers=H).status_code == 404
