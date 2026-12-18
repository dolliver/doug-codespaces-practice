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
    """Validated paging input: `page` is 1-based, `page_size` is capped by settings.max_page_size."""

    page: int
    page_size: int


def page_params(
    page: int = Query(1, ge=1, description="1-based page number"),
    page_size: int = Query(settings.default_page_size, ge=1, le=settings.max_page_size),
) -> PageParams:
    """FastAPI dependency that parses `?page=&page_size=` with bounds so endpoints share one contract."""
    return PageParams(page=page, page_size=page_size)


def paginate(
    session: Session,
    stmt: Select,
    params: PageParams,
    transform: Callable[[Any], Any] = lambda x: x,
) -> dict:
    """Run `stmt` for one page and return `{page, page_size, total, items}`.

    `total` counts the unpaged query (ORDER BY dropped for speed); `transform` maps each row, e.g. to a schema.
    Note: see issue 04: the offset treats `page` as 0-based, so page 1 skips the first page of rows.
    """
    total = session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    offset = params.page * params.page_size
    rows = session.scalars(stmt.limit(params.page_size).offset(offset)).all()
    return {
        "page": params.page,
        "page_size": params.page_size,
        "total": total or 0,
        "items": [transform(r) for r in rows],
    }
