from sqlalchemy import func, select

from app.models import AuditEvent, DocumentVersion, Matter
from tests.conftest import AOIFE_OWNER_IE, DANA_OWNER, IE_FIRM, MURPHY_MATTER_IE, US_FIRM, headers
from tests.factories import make_document

H = headers(US_FIRM)
DOC = {"filename": "brief.pdf", "content_type": "application/pdf", "size_bytes": 1200}


def test_create_and_list(client):
    r = client.post("/matters/1/documents", json=DOC, headers=H)
    assert r.status_code == 201
    assert r.json()["versions"][0]["version"] == 1
    assert [d["filename"] for d in client.get("/matters/1/documents", headers=H).json()] == ["brief.pdf"]


def test_get_own_document(client):
    doc = client.post("/matters/1/documents", json=DOC, headers=H).json()
    assert client.get(f"/documents/{doc['id']}", headers=H).status_code == 200


def test_new_version_increments(client):
    doc = client.post("/matters/1/documents", json=DOC, headers=H).json()
    v = client.post(f"/documents/{doc['id']}/versions", json={"size_bytes": 1500}, headers=H).json()
    assert v["version"] == 2


def test_deleted_document_not_listed(client):
    doc = client.post("/matters/1/documents", json=DOC, headers=H).json()
    assert client.delete(f"/documents/{doc['id']}", headers=H).status_code == 204
    assert client.get("/matters/1/documents", headers=H).json() == []


def test_cannot_upload_to_other_firms_matter(client):
    assert client.post("/matters/3/documents", json=DOC, headers=H).status_code == 404


def _ie_document(session):
    doc = make_document(session, session.get(Matter, MURPHY_MATTER_IE), filename="murphy-lease.pdf")
    session.commit()
    return doc


def _version_count(session, document_id: int) -> int:
    return session.scalar(
        select(func.count()).select_from(DocumentVersion).where(DocumentVersion.document_id == document_id)
    )


def test_other_firm_cannot_read_document(client, session):
    doc = _ie_document(session)
    for h in (headers(US_FIRM, DANA_OWNER), headers(US_FIRM)):
        r = client.get(f"/documents/{doc.id}", headers=h)
        assert r.status_code == 404
        assert "murphy-lease.pdf" not in r.text


def test_other_firm_cannot_add_version(client, session):
    doc = _ie_document(session)
    r = client.post(f"/documents/{doc.id}/versions", json={"size_bytes": 1}, headers=headers(US_FIRM, DANA_OWNER))
    assert r.status_code == 404
    assert _version_count(session, doc.id) == 1
    added = select(func.count()).select_from(AuditEvent).where(AuditEvent.action == "document.version_added")
    assert session.scalar(added) == 0


def test_owning_firm_still_reads_and_versions_its_document(client, session):
    doc = _ie_document(session)
    h = headers(IE_FIRM, AOIFE_OWNER_IE)
    r = client.get(f"/documents/{doc.id}", headers=h)
    assert r.status_code == 200
    assert r.json()["filename"] == "murphy-lease.pdf"
    assert client.post(f"/documents/{doc.id}/versions", json={"size_bytes": 2}, headers=h).json()["version"] == 2
