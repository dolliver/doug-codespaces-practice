import hashlib
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import NotFound
from app.models import Document, DocumentVersion
from app.repositories.documents import DocumentRepository
from app.services import audit_service
from app.services.matter_service import get_matter


# Builds the object-storage path for a document version under the firm/matter prefix.
# A short SHA-1 digest of firm, matter, filename and version is prefixed to the filename so each
# version of the same file gets a distinct, deterministic key.
def _storage_key(firm_id: int, matter_id: int, filename: str, version: int) -> str:
    digest = hashlib.sha1(f"{firm_id}/{matter_id}/{filename}/{version}".encode()).hexdigest()[:16]
    return f"firms/{firm_id}/matters/{matter_id}/{digest}-{filename}"


# Registers a document on an accessible matter together with its version 1 record (size, checksum,
# storage key). Only metadata is stored here; the title falls back to the filename. Document,
# first version and audit event are committed together.
def create_document(session: Session, current: CurrentUser, matter_id: int, data) -> Document:
    matter = get_matter(session, current, matter_id)
    repo = DocumentRepository(session, current.firm_id)
    doc = repo.add(
        Document(
            matter_id=matter.id,
            title=data.title or data.filename,
            filename=data.filename,
            content_type=data.content_type,
            uploaded_by_id=current.id,
        )
    )
    session.add(
        DocumentVersion(
            firm_id=current.firm_id,
            document_id=doc.id,
            version=1,
            size_bytes=data.size_bytes,
            checksum=data.checksum,
            storage_key=_storage_key(current.firm_id, matter.id, data.filename, 1),
            uploaded_by_id=current.id,
        )
    )
    audit_service.record(session, current, "document.created", "document", doc.id, matter_id=matter.id)
    session.commit()
    session.refresh(doc)
    return doc


# Appends a new version to an existing document using the repository's next version number, and
# derives a fresh storage key for it. Audited with the version number and committed.
def add_version(session: Session, current: CurrentUser, document_id: int, data) -> DocumentVersion:
    doc = get_document(session, current, document_id)
    repo = DocumentRepository(session, current.firm_id)
    number = repo.next_version_number(doc.id)
    version = DocumentVersion(
        firm_id=current.firm_id,
        document_id=doc.id,
        version=number,
        size_bytes=data.size_bytes,
        checksum=data.checksum,
        storage_key=_storage_key(current.firm_id, doc.matter_id, doc.filename, number),
        uploaded_by_id=current.id,
    )
    session.add(version)
    audit_service.record(session, current, "document.version_added", "document", doc.id, version=number)
    session.commit()
    return version


# Loads one of the caller's firm's documents with its versions or raises NotFound.
# Like delete_document, a soft-deleted document is NotFound and get_matter enforces matter access
# (restricted matters, ethical walls), so a document is only visible to users who can see its matter.
# A caller who can't see the matter gets the same "document not found" as for a missing id, so the
# answer doesn't reveal that the document exists.
def get_document(session: Session, current: CurrentUser, document_id: int) -> Document:
    doc = DocumentRepository(session, current.firm_id).get_with_versions(document_id)
    if doc is None or doc.deleted_at is not None:
        raise NotFound("document not found")
    try:
        get_matter(session, current, doc.matter_id)
    except NotFound as exc:
        raise NotFound("document not found") from exc
    return doc


# Lists the documents of a matter; get_matter runs first so the caller must be allowed to see
# the matter before any document metadata is returned.
def list_documents(session: Session, current: CurrentUser, matter_id: int) -> list[Document]:
    matter = get_matter(session, current, matter_id)
    return DocumentRepository(session, current.firm_id).for_matter(matter.id)


# Soft-deletes a document by stamping deleted_at (UTC) instead of removing the row, keeping history.
# Already-deleted documents are reported as NotFound, and get_matter enforces matter access before
# the audited change is committed.
def delete_document(session: Session, current: CurrentUser, document_id: int) -> None:
    doc = DocumentRepository(session, current.firm_id).get(document_id)
    if doc is None or doc.deleted_at is not None:
        raise NotFound("document not found")
    get_matter(session, current, doc.matter_id)
    doc.deleted_at = datetime.now(timezone.utc)
    audit_service.record(session, current, "document.deleted", "document", doc.id)
    session.commit()
