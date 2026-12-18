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


def page_params(
    page: int = Query(1, ge=1, description="1-based page number"),
    page_size: int = Query(settings.default_page_size, ge=1, le=settings.max_page_size),
) -> PageParams:
    return PageParams(page=page, page_size=page_size)


def paginate(
    session: Session,
    stmt: Select,
    params: PageParams,
    transform: Callable[[Any], Any] = lambda x: x,
) -> dict:
    total = session.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    offset = (params.page - 1) * params.page_size  # page is 1-based
    rows = session.scalars(stmt.limit(params.page_size).offset(offset)).all()
    return {
        "page": params.page,
        "page_size": params.page_size,
        "total": total or 0,
        "items": [transform(r) for r in rows],
    }
