from tests.conftest import AOIFE_OWNER_IE, US_FIRM, headers


# Calls an endpoint with no X-Firm-Id header and expects a 422.
# The firm header is required because every request is scoped to a tenant.
def test_missing_firm_header_is_rejected(client):
    assert client.get("/matters/1").status_code == 422


# Uses a firm id that does not exist and expects 401 with the standard error body.
# Confirms unknown tenants are refused and errors use the shared error envelope.
def test_unknown_firm_is_unauthorized(client):
    r = client.get("/firm", headers=headers(999))
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthorized"


# Sends a US firm id with an Irish firm's user id and expects 401.
# A user must not be able to act inside a firm they do not belong to.
def test_user_from_other_firm_is_unauthorized(client):
    assert client.get("/firm", headers=headers(US_FIRM, AOIFE_OWNER_IE)).status_code == 401


# Sends only the firm header and checks the firm profile is returned.
# With no user header the request acts as the firm owner, which this relies on.
def test_defaults_to_firm_owner(client):
    r = client.get("/firm", headers=headers(US_FIRM))
    assert r.status_code == 200
    assert r.json()["name"] == "Harper & Cole LLP"


# Checks /health returns the fixed ok payload.
# The health check needs no auth so monitoring can call it.
def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


# Has the owner update a user's default billing rate and checks the new value is returned.
# Rates drive invoice amounts, so the update path must work.
def test_owner_can_change_user_rate(client):
    r = client.patch("/users/2", json={"default_rate": 240}, headers=headers(US_FIRM))
    assert r.status_code == 200
    assert r.json()["default_rate"] == 240


# Tries to set a negative default rate and expects 400.
# A negative rate would produce negative invoice lines.
def test_negative_user_rate_rejected(client):
    assert client.patch("/users/2", json={"default_rate": -1}, headers=headers(US_FIRM)).status_code == 400
