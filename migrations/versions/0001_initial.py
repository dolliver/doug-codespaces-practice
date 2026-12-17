"""Initial schema: every table defined in app.models."""

revision = "0001_initial"


def upgrade(conn):
    import app.models  # noqa: F401  (registers tables)
    from app.core.db import Base

    Base.metadata.create_all(conn)
