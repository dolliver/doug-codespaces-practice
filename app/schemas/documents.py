from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class DocumentIn(BaseModel):
    filename: str
    content_type: str
    size_bytes: int
    title: str | None = None
    checksum: str | None = None


class VersionIn(BaseModel):
    size_bytes: int
    checksum: str | None = None


class VersionOut(ORMModel):
    id: int
    version: int
    size_bytes: int
    checksum: str | None
    storage_key: str
    created_at: datetime


class DocumentOut(ORMModel):
    id: int
    matter_id: int
    title: str
    filename: str
    content_type: str
    created_at: datetime
    versions: list[VersionOut] = []
