"""Database engine, session factory and declarative base."""

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings


class Base(DeclarativeBase):
    """Declarative base shared by every ORM model so they share one metadata/registry."""


def make_engine(url: str) -> Engine:
    """Create a SQLAlchemy engine, adding the SQLite tweaks the app relies on.

    SQLite needs cross-thread connections for FastAPI's threadpool, a StaticPool for `:memory:` so
    tests share one database, and `PRAGMA foreign_keys = ON` because SQLite does not enforce FKs by default.
    """
    kwargs: dict = {"echo": settings.sql_echo}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if ":memory:" in url:
            kwargs["poolclass"] = StaticPool
    engine = create_engine(url, **kwargs)

    if url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(dbapi_conn, _record):
            """Turn on FK enforcement for each new SQLite connection (it is per-connection)."""
            dbapi_conn.execute("PRAGMA foreign_keys = ON")

    return engine


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request.

    The session is always closed, but never committed here: services own their transaction boundaries.
    """
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
