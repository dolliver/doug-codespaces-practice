from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.models import Document, DocumentVersion
from app.repositories.base import FirmRepository


class DocumentRepository(FirmRepository[Document]):
    model = Document

    def for_matter(self, matter_id: int) -> list[Document]:
        stmt = (
            self.query()
            .where(Document.matter_id == matter_id, Document.deleted_at.is_(None))
            .options(selectinload(Document.versions))
            .order_by(Document.created_at.desc())
        )
        return list(self.session.scalars(stmt))

    def get_with_versions(self, document_id: int) -> Document | None:
        stmt = select(Document).where(Document.id == document_id).options(selectinload(Document.versions))
        return self.session.scalar(stmt)

    def next_version_number(self, document_id: int) -> int:
        current = self.session.scalar(
            select(func.max(DocumentVersion.version)).where(DocumentVersion.document_id == document_id)
        )
        return (current or 0) + 1
