import pytest
from fastapi.testclient import TestClient

from app import main
from app.db import connect
from app.seed import seed


@pytest.fixture
def conn():
    c = connect(":memory:")
    seed(c)
    yield c
    c.close()


@pytest.fixture
def client(conn):
    main.app.dependency_overrides[main.get_conn] = lambda: conn
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def headers(firm_id):
    return {"X-Firm-Id": str(firm_id)}
