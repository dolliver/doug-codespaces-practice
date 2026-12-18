"""Shared schema bases."""

from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class ORMModel(BaseModel):
    """Base for response schemas built directly from ORM objects (from_attributes=True)."""

    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    """Generic paginated response: one page of items plus the total count."""

    page: int
    page_size: int
    total: int
    items: list[T]
