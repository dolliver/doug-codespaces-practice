"""Repository for matter documents and their versions."""

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.models import Document, DocumentVersion
from app.repositories.base import FirmRepository


class DocumentRepository(FirmRepository[Document]):
    """Access to documents and their version history."""

    model = Document

    def for_matter(self, matter_id: int) -> list[Document]:
        """Return the matter's non-deleted documents with versions eager-loaded, newest first.

        Firm-scoped via query(); soft-deleted documents (deleted_at set) are hidden.
        """
        stmt = (
            self.query()
            .where(Document.matter_id == matter_id, Document.deleted_at.is_(None))
            .options(selectinload(Document.versions))
            .order_by(Document.created_at.desc())
        )
        return list(self.session.scalars(stmt))

    def get_with_versions(self, document_id: int) -> Document | None:
        """Return a document by id with its versions eager-loaded.

        Note: see issue 02: the lookup is by id only (select(Document), not the firm-scoped query()), and its
        only caller, document_service.get_document, does not check firm_id either, so another firm's document
        is returned. It also does not hide soft-deleted documents.
        """
        stmt = select(Document).where(Document.id == document_id).options(selectinload(Document.versions))
        return self.session.scalar(stmt)

    def next_version_number(self, document_id: int) -> int:
        """Return the next version number for a document: current max version + 1 (1 if none).

        Not firm-scoped (filters only on document_id) and not concurrency-safe: parallel uploads can collide.
        """
        current = self.session.scalar(
            select(func.max(DocumentVersion.version)).where(DocumentVersion.document_id == document_id)
        )
        return (current or 0) + 1
