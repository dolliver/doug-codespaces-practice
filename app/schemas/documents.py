"""Request/response schemas for documents and versions (metadata only, no file bytes)."""

from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class DocumentIn(BaseModel):
    """Request to register a new document and its first version; title defaults from filename."""

    filename: str
    content_type: str
    size_bytes: int
    title: str | None = None
    checksum: str | None = None


class VersionIn(BaseModel):
    """Request to add a new version to an existing document."""

    size_bytes: int
    checksum: str | None = None


class VersionOut(ORMModel):
    """Document version as returned by the API."""

    id: int
    version: int
    size_bytes: int
    checksum: str | None
    storage_key: str
    created_at: datetime


class DocumentOut(ORMModel):
    """Document with its version history as returned by the API."""

    id: int
    matter_id: int
    title: str
    filename: str
    content_type: str
    created_at: datetime
    versions: list[VersionOut] = []
