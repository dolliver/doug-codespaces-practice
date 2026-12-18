"""Matter documents and their immutable versions (metadata only; bytes live in object storage)."""

import hashlib
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import NotFound
from app.models import Document, DocumentVersion
from app.repositories.documents import DocumentRepository
from app.services import audit_service
from app.services.matter_service import get_matter


def _storage_key(firm_id: int, matter_id: int, filename: str, version: int) -> str:
    """Build the object-storage key for one document version.

    Prefixed by firm and matter so storage is partitioned per tenant; the hash keeps versions distinct.
    """
    digest = hashlib.sha1(f"{firm_id}/{matter_id}/{filename}/{version}".encode()).hexdigest()[:16]
    return f"firms/{firm_id}/matters/{matter_id}/{digest}-{filename}"


def create_document(session: Session, current: CurrentUser, matter_id: int, data) -> Document:
    """Create a document and its version 1 on a visible matter; writes `document.created`; commits.

    Only metadata is stored here; the uploader is the caller.
    """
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


def add_version(session: Session, current: CurrentUser, document_id: int, data) -> DocumentVersion:
    """Append the next version to a document; writes `document.version_added`; commits.

    Versions are never edited, so history is preserved. Access rules are those of get_document.
    """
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


def get_document(session: Session, current: CurrentUser, document_id: int) -> Document:
    """Load a document with its versions, or raise NotFound.

    Note: see issue 02: DocumentRepository.get_with_versions looks up by id with no firm filter and this
    function does not check doc.firm_id either, so another firm's document can be read here and versioned
    through add_version. Matter access is not checked either, so restricted matters are not enforced.
    """
    doc = DocumentRepository(session, current.firm_id).get_with_versions(document_id)
    if doc is None:
        raise NotFound("document not found")
    return doc


def list_documents(session: Session, current: CurrentUser, matter_id: int) -> list[Document]:
    """List the documents of a matter the caller may access (raises NotFound otherwise)."""
    matter = get_matter(session, current, matter_id)
    return DocumentRepository(session, current.firm_id).for_matter(matter.id)


def delete_document(session: Session, current: CurrentUser, document_id: int) -> None:
    """Soft-delete a document (sets deleted_at) after firm and matter-access checks; commits.

    Soft delete keeps the record for audit/retention; writes `document.deleted`. Already-deleted -> NotFound.
    """
    doc = DocumentRepository(session, current.firm_id).get(document_id)
    if doc is None or doc.deleted_at is not None:
        raise NotFound("document not found")
    get_matter(session, current, doc.matter_id)
    doc.deleted_at = datetime.now(timezone.utc)
    audit_service.record(session, current, "document.deleted", "document", doc.id)
    session.commit()
