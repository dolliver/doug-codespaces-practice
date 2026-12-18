"""Initial schema: every table defined in app.models."""

revision = "0001_initial"


# Creates every table registered on the SQLAlchemy Base using the given connection.
# Models are imported inside the function so the migration runner can load this module cheaply
# and the tables are only registered when the migration actually runs.
def upgrade(conn):
    import app.models  # noqa: F401  (registers tables)
    from app.core.db import Base

    Base.metadata.create_all(conn)
