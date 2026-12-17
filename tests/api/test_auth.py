from tests.conftest import AOIFE_OWNER_IE, US_FIRM, headers


def test_missing_firm_header_is_rejected(client):
    assert client.get("/matters/1").status_code == 422


def test_unknown_firm_is_unauthorized(client):
    r = client.get("/firm", headers=headers(999))
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthorized"


def test_user_from_other_firm_is_unauthorized(client):
    assert client.get("/firm", headers=headers(US_FIRM, AOIFE_OWNER_IE)).status_code == 401


def test_defaults_to_firm_owner(client):
    r = client.get("/firm", headers=headers(US_FIRM))
    assert r.status_code == 200
    assert r.json()["name"] == "Harper & Cole LLP"


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_owner_can_change_user_rate(client):
    r = client.patch("/users/2", json={"default_rate": 240}, headers=headers(US_FIRM))
    assert r.status_code == 200
    assert r.json()["default_rate"] == 240


def test_negative_user_rate_rejected(client):
    assert client.patch("/users/2", json={"default_rate": -1}, headers=headers(US_FIRM)).status_code == 400
