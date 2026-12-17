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


@pytest.fixture
def engine():
    eng = make_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def session(engine):
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    with Session() as s:
        seed(s)
        s.commit()
        yield s


@pytest.fixture
def client(session):
    fastapi_app.dependency_overrides[get_session] = lambda: session
    yield TestClient(fastapi_app)
    fastapi_app.dependency_overrides.clear()


@pytest.fixture
def query_counter(engine):
    """Counts SQL statements executed inside the `with` block.

        with query_counter() as q:
            ...
        assert q.count < 10
    """

    class _Counter:
        def __init__(self):
            self.count = 0

        def __enter__(self):
            event.listen(engine, "before_cursor_execute", self._inc)
            return self

        def __exit__(self, *exc):
            event.remove(engine, "before_cursor_execute", self._inc)

        def _inc(self, *args, **kwargs):
            self.count += 1

    return _Counter


def as_user(session, user_id: int) -> CurrentUser:
    user = session.get(User, user_id)
    return CurrentUser(id=user.id, firm_id=user.firm_id, role=user.role, name=user.name)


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
