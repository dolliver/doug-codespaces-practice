"""Document models: a logical document on a matter and its stored versions."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.base import FirmScopedMixin, TimestampMixin


class Document(FirmScopedMixin, TimestampMixin, Base):
    """A document filed on a matter; content lives in DocumentVersion rows.

    Soft-deleted by setting deleted_at, so history is kept; versions are ordered by version number.
    """

    __tablename__ = "document"

    id: Mapped[int] = mapped_column(primary_key=True)
    matter_id: Mapped[int] = mapped_column(ForeignKey("matter.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    filename: Mapped[str] = mapped_column(String(300))
    content_type: Mapped[str] = mapped_column(String(100))
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    versions: Mapped[list["DocumentVersion"]] = relationship(
        back_populates="document", order_by="DocumentVersion.version"
    )


class DocumentVersion(FirmScopedMixin, TimestampMixin, Base):
    """One uploaded revision of a document, pointing at its blob via storage_key.

    No unique constraint on (document_id, version): numbering relies on the repository's max+1.
    """

    __tablename__ = "document_version"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("document.id"), index=True)
    version: Mapped[int] = mapped_column()
    size_bytes: Mapped[int] = mapped_column()
    checksum: Mapped[str | None] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(300))
    uploaded_by_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))

    document: Mapped[Document] = relationship(back_populates="versions")
