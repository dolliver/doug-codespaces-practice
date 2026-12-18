"""Issue #2: a document is only visible to users of its own firm who can see its matter."""

import pytest

from app.repositories.documents import DocumentRepository
from tests.conftest import ACME_MATTER, IE_FIRM, PRIYA_STAFF, US_FIRM, headers

DOC = {"filename": "acme-secret-settlement.pdf", "content_type": "application/pdf", "size_bytes": 1200}
NEW_VERSION = {"size_bytes": 1, "checksum": "x"}


# Creates a document as firm 1 on the Acme matter and returns its id.
def _create_doc(client) -> int:
    return client.post(f"/matters/{ACME_MATTER}/documents", json=DOC, headers=headers(US_FIRM)).json()["id"]


# Creates the document, then applies the setup that should hide it from the caller:
# "wall" blocks staff user 4 from the Acme matter, "delete" soft-deletes the document.
def _arrange(client, setup: str | None) -> int:
    doc_id = _create_doc(client)
    if setup == "wall":
        body = {"user_id": PRIYA_STAFF, "mode": "block"}
        assert client.put(f"/matters/{ACME_MATTER}/access", json=body, headers=headers(US_FIRM)).status_code == 204
    elif setup == "delete":
        assert client.delete(f"/documents/{doc_id}", headers=headers(US_FIRM)).status_code == 204
    return doc_id


# Who must not see the document: another firm, a user walled off from its matter, and anyone once it is deleted.
DENIED = [
    pytest.param(headers(IE_FIRM), None, id="other-firm"),
    pytest.param(headers(US_FIRM, PRIYA_STAFF), "wall", id="walled-user"),
    pytest.param(headers(US_FIRM), "delete", id="soft-deleted"),
]


# Reading the document: 404 with the same message as a missing id, and the file name must not appear.
@pytest.mark.parametrize(("hdrs", "setup"), DENIED)
def test_denied_caller_cannot_read_document(client, hdrs: dict, setup: str | None):
    doc_id = _arrange(client, setup)
    resp = client.get(f"/documents/{doc_id}", headers=hdrs)
    assert resp.status_code == 404
    assert resp.json()["error"]["message"] == "document not found"
    assert "acme-secret-settlement.pdf" not in resp.text


# Adding a version: 404, and the document still has only version 1 in the database.
@pytest.mark.parametrize(("hdrs", "setup"), DENIED)
def test_denied_caller_cannot_add_version(client, session, hdrs: dict, setup: str | None):
    doc_id = _arrange(client, setup)
    resp = client.post(f"/documents/{doc_id}/versions", json=NEW_VERSION, headers=hdrs)
    assert resp.status_code == 404
    assert resp.json()["error"]["message"] == "document not found"
    doc = DocumentRepository(session, US_FIRM).get_with_versions(doc_id)
    assert [v.version for v in doc.versions] == [1]


# Guards existing behaviour: the owning firm still reads its document and adds versions.
def test_own_firm_still_reads_and_versions_document(client):
    doc_id = _create_doc(client)
    resp = client.get(f"/documents/{doc_id}", headers=headers(US_FIRM))
    assert resp.status_code == 200
    assert resp.json()["filename"] == "acme-secret-settlement.pdf"
    added = client.post(f"/documents/{doc_id}/versions", json=NEW_VERSION, headers=headers(US_FIRM))
    assert added.status_code == 201
    assert added.json()["version"] == 2


# Guards existing behaviour: an id that does not exist is still 404.
def test_unknown_document_is_404(client):
    resp = client.get("/documents/999", headers=headers(US_FIRM))
    assert resp.status_code == 404
    assert resp.json()["error"]["message"] == "document not found"


# The version counter is firm-scoped too: another firm's repository does not count the document's versions.
def test_next_version_number_is_firm_scoped(client, session):
    doc_id = _create_doc(client)
    assert DocumentRepository(session, US_FIRM).next_version_number(doc_id) == 2
    assert DocumentRepository(session, IE_FIRM).next_version_number(doc_id) == 1
