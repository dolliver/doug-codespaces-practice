from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.models import Document, DocumentVersion
from app.repositories.base import FirmRepository


class DocumentRepository(FirmRepository[Document]):
    model = Document

    # Non-deleted documents of a matter within this firm, newest first.
    # Versions are eager-loaded with selectinload to avoid one extra query per document when listing.
    def for_matter(self, matter_id: int) -> list[Document]:
        stmt = (
            self.query()
            .where(Document.matter_id == matter_id, Document.deleted_at.is_(None))
            .options(selectinload(Document.versions))
            .order_by(Document.created_at.desc())
        )
        return list(self.session.scalars(stmt))

    # Loads one of this firm's documents by id together with its versions, or None.
    # Builds on the firm-scoped query(), so another firm's document id returns None.
    def get_with_versions(self, document_id: int) -> Document | None:
        stmt = self.query().where(Document.id == document_id).options(selectinload(Document.versions))
        return self.session.scalar(stmt)

    # Returns the version number to use for a document's next upload: current maximum + 1, or 1 if none exist.
    # Computed from the existing DocumentVersion rows at call time, only for a document of this firm.
    def next_version_number(self, document_id: int) -> int:
        current = self.session.scalar(
            select(func.max(DocumentVersion.version))
            .join(Document, DocumentVersion.document_id == Document.id)
            .where(DocumentVersion.document_id == document_id, Document.firm_id == self.firm_id)
        )
        return (current or 0) + 1
