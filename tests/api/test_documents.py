from tests.conftest import US_FIRM, headers

H = headers(US_FIRM)
DOC = {"filename": "brief.pdf", "content_type": "application/pdf", "size_bytes": 1200}


# Uploads a document, checks it starts at version 1 and appears in the matter's list.
# Basic round trip for document metadata.
def test_create_and_list(client):
    r = client.post("/matters/1/documents", json=DOC, headers=H)
    assert r.status_code == 201
    assert r.json()["versions"][0]["version"] == 1
    assert [d["filename"] for d in client.get("/matters/1/documents", headers=H).json()] == ["brief.pdf"]


# Fetches a document the firm just created and expects 200.
# Baseline for the cross-firm access checks.
def test_get_own_document(client):
    doc = client.post("/matters/1/documents", json=DOC, headers=H).json()
    assert client.get(f"/documents/{doc['id']}", headers=H).status_code == 200


# Adds a second version to a document and checks it is numbered 2.
# Version numbers must increase so earlier files are kept, not overwritten.
def test_new_version_increments(client):
    doc = client.post("/matters/1/documents", json=DOC, headers=H).json()
    v = client.post(f"/documents/{doc['id']}/versions", json={"size_bytes": 1500}, headers=H).json()
    assert v["version"] == 2


# Deletes a document and checks the matter's list is empty afterwards.
# Deleted documents must disappear from normal listings.
def test_deleted_document_not_listed(client):
    doc = client.post("/matters/1/documents", json=DOC, headers=H).json()
    assert client.delete(f"/documents/{doc['id']}", headers=H).status_code == 204
    assert client.get("/matters/1/documents", headers=H).json() == []


# Tries to upload to a matter owned by another firm and expects 404.
# 404 rather than 403 so the response does not reveal that the matter exists.
def test_cannot_upload_to_other_firms_matter(client):
    assert client.post("/matters/3/documents", json=DOC, headers=H).status_code == 404
