"""Database engine, session factory and declarative base."""

from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings


class Base(DeclarativeBase):
    pass


# Builds the SQLAlchemy engine for a URL, honouring the sql_echo setting.
# SQLite needs special care: cross-thread use is allowed, in-memory DBs share one connection via StaticPool,
# and a connect listener is attached because SQLite does not enforce foreign keys by default.
def make_engine(url: str) -> Engine:
    kwargs: dict = {"echo": settings.sql_echo}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if ":memory:" in url:
            kwargs["poolclass"] = StaticPool
    engine = create_engine(url, **kwargs)

    if url.startswith("sqlite"):

        # Runs on every new DBAPI connection to switch on SQLite foreign key enforcement.
        # The PRAGMA is per-connection, so it has to be issued in a connect hook rather than once.
        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(dbapi_conn, _record):
            dbapi_conn.execute("PRAGMA foreign_keys = ON")

    return engine


engine = make_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


# Yields a fresh session for the duration of one request and always closes it afterwards.
# Written as a generator so FastAPI runs the close in `finally` even if the handler raises.
def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
