"""Page-number pagination shared by list endpoints."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastapi import Query
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.core.config import settings


@dataclass(frozen=True)
class PageParams:
    page: int
    page_size: int


# FastAPI dependency that parses and validates the page / page_size query parameters.
# Bounds come from settings so every list endpoint shares the same default and maximum page size.
def page_params(
    page: int = Query(1, ge=1, description="1-based page number"),
    page_size: int = Query(settings.default_page_size, ge=1, le=settings.max_page_size),
) -> PageParams:
    return PageParams(page=page, page_size=page_size)


# Runs a SELECT as one page and returns the page / page_size / total / items envelope used by list endpoints.
# The total is counted over the statement with its ordering stripped; rows are skipped by page * page_size
# and each row is passed through `transform` (identity by default) so callers can serialise items.
def paginate(
    session: Session,
    stmt: Select,
    params: PageParams,
    transform: Callable[[Any], Any] = lambda x: x,
) -> dict:
    total = session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    offset = params.page * params.page_size
    rows = session.scalars(stmt.limit(params.page_size).offset(offset)).all()
    return {
        "page": params.page,
        "page_size": params.page_size,
        "total": total or 0,
        "items": [transform(r) for r in rows],
    }
