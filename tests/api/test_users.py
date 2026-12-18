from app.models import User
from app.models.user import Role
from tests.conftest import DANA_OWNER, PRIYA_STAFF, SAM_LAWYER, US_FIRM, headers

OWNER_H = headers(US_FIRM, DANA_OWNER)
STAFF_H = headers(US_FIRM, PRIYA_STAFF)


def test_staff_cannot_promote_self_to_owner(client, session):
    r = client.patch(f"/users/{PRIYA_STAFF}", json={"role": "owner"}, headers=STAFF_H)
    assert r.status_code == 403
    session.expire_all()
    assert session.get(User, PRIYA_STAFF).role == Role.STAFF


def test_staff_cannot_change_another_users_rate(client, session):
    before = session.get(User, SAM_LAWYER).default_rate
    r = client.patch(f"/users/{SAM_LAWYER}", json={"default_rate": 1}, headers=STAFF_H)
    assert r.status_code == 403
    session.expire_all()
    assert session.get(User, SAM_LAWYER).default_rate == before


def test_staff_cannot_rename_another_user(client):
    r = client.patch(f"/users/{SAM_LAWYER}", json={"name": "Hacked"}, headers=STAFF_H)
    assert r.status_code == 403


def test_staff_can_rename_self(client):
    r = client.patch(f"/users/{PRIYA_STAFF}", json={"name": "Priya P."}, headers=STAFF_H)
    assert r.status_code == 200
    assert r.json()["name"] == "Priya P."


def test_owner_can_change_role_and_rate_and_it_is_audited(client):
    r = client.patch(f"/users/{SAM_LAWYER}", json={"role": "staff", "default_rate": 250}, headers=OWNER_H)
    assert r.status_code == 200
    assert r.json()["role"] == "staff"
    assert r.json()["default_rate"] == 250
    assert "user.updated" in client.get("/audit/export.csv", headers=OWNER_H).text


def test_owner_cannot_demote_last_active_owner(client):
    r = client.patch(f"/users/{DANA_OWNER}", json={"role": "lawyer"}, headers=OWNER_H)
    assert r.status_code == 409
    r = client.patch(f"/users/{DANA_OWNER}", json={"active": False}, headers=OWNER_H)
    assert r.status_code == 409
