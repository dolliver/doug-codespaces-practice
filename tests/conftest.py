import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401
from app.core.auth import CurrentUser
from app.core.db import Base, get_session, make_engine
from app.main import app as fastapi_app
from app.models import User
from app.seed import seed


# Builds a fresh in-memory SQLite engine with the full schema for each test.
# A new database per test keeps tests isolated; the engine is disposed afterwards to free it.
@pytest.fixture
def engine():
    eng = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


# Opens a session on the test engine and loads the standard seed data (firms, users, clients, matters).
# expire_on_commit=False lets tests keep reading objects after a commit without re-querying.
@pytest.fixture
def session(engine):
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as s:
        seed(s)
        s.commit()
        yield s


# Returns a FastAPI TestClient whose get_session dependency is swapped for the test session.
# That way API calls and direct session assertions see the same data; overrides are cleared after.
@pytest.fixture
def client(session):
    fastapi_app.dependency_overrides[get_session] = lambda: session
    yield TestClient(fastapi_app)
    fastapi_app.dependency_overrides.clear()


# Provides a context-manager class that counts the SQL statements run on the test engine.
# Used by performance tests to catch N+1 query regressions with a simple upper bound.
@pytest.fixture
def query_counter(engine):
    """Counts SQL statements executed inside the `with` block.

        with query_counter() as q:
            ...
        assert q.count < 10
    """

    class _Counter:
        # Starts the statement counter at zero.
        # Each `with` block gets its own instance, so counts never leak between measurements.
        def __init__(self):
            self.count = 0

        # Starts listening to the engine's before_cursor_execute event when the block is entered.
        # Returns self so the test can read `.count` once the block finishes.
        def __enter__(self):
            event.listen(engine, "before_cursor_execute", self._inc)
            return self

        # Removes the event listener when the block ends, even if the body raised.
        # Without this the listener would keep counting statements from later code.
        def __exit__(self, *exc):
            event.remove(engine, "before_cursor_execute", self._inc)

        # Event callback: adds one for every statement the engine is about to execute.
        # Accepts any arguments because SQLAlchemy passes cursor details we do not need.
        def _inc(self, *args, **kwargs):
            self.count += 1

    return _Counter


# Builds the CurrentUser value object for a seeded user id.
# Lets service-level tests call services directly without going through the HTTP auth dependency.
def as_user(session, user_id: int) -> CurrentUser:
    user = session.get(User, user_id)
    return CurrentUser(id=user.id, firm_id=user.firm_id, role=user.role, name=user.name)


# Builds the auth headers the API expects: X-Firm-Id always, X-User-Id only when given.
# Omitting the user id exercises the default of acting as the firm's owner.
def headers(firm_id: int, user_id: int | None = None) -> dict:
    h = {"X-Firm-Id": str(firm_id)}
    if user_id is not None:
        h["X-User-Id"] = str(user_id)
    return h


# Seed ids, for readability in tests.
US_FIRM, IE_FIRM, ES_FIRM = 1, 2, 3
DANA_OWNER, SAM_LAWYER, AOIFE_OWNER_IE, PRIYA_STAFF = 1, 2, 3, 4
ACME, REYES, MURPHY_IE = 1, 2, 3
ACME_MATTER, REYES_MATTER, MURPHY_MATTER_IE = 1, 2, 3
