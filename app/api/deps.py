"""Shared FastAPI dependencies for routers."""

from app.core.auth import CurrentUser, get_current_user
from app.core.db import get_session
from app.core.pagination import PageParams, page_params

__all__ = ["CurrentUser", "PageParams", "get_current_user", "get_session", "page_params"]
