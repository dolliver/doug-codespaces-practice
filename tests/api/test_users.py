import pytest
from sqlalchemy import select

from app.core.errors import Forbidden
from app.models import AuditEvent, User
from app.models.user import Role
from app.schemas.firms import UserUpdate
from app.services import user_service
from tests.conftest import DANA_OWNER, PRIYA_STAFF, SAM_LAWYER, US_FIRM, as_user, headers

OWNER_H = headers(US_FIRM, DANA_OWNER)
STAFF_H = headers(US_FIRM, PRIYA_STAFF)
LAWYER_H = headers(US_FIRM, SAM_LAWYER)

# A valid value for every field of the update schema. A field added to the schema
# without a value here fails test_non_owner_may_only_send_allow_listed_fields.
SAMPLE_VALUES = {"name": "New Name", "role": "owner", "default_rate": 1, "active": False}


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


def test_lawyer_cannot_promote_self_to_owner(client, session):
    r = client.patch(f"/users/{SAM_LAWYER}", json={"role": "owner"}, headers=LAWYER_H)
    assert r.status_code == 403
    session.expire_all()
    assert session.get(User, SAM_LAWYER).role == Role.LAWYER


def test_lawyer_can_rename_self_but_not_someone_else(client):
    r = client.patch(f"/users/{SAM_LAWYER}", json={"name": "Sam R."}, headers=LAWYER_H)
    assert r.status_code == 200
    assert r.json()["name"] == "Sam R."
    r = client.patch(f"/users/{PRIYA_STAFF}", json={"name": "Hacked"}, headers=LAWYER_H)
    assert r.status_code == 403


def test_non_owner_may_only_send_allow_listed_fields(client, session):
    """Every update field outside the allow-list is refused for a non-owner, on their own record."""
    assert set(UserUpdate.model_fields) == set(SAMPLE_VALUES), "add a sample value for the new field"
    refused = set(UserUpdate.model_fields) - user_service.SELF_EDITABLE_FIELDS
    assert refused == {"role", "default_rate", "active"}
    for field in sorted(refused):
        r = client.patch(f"/users/{PRIYA_STAFF}", json={field: SAMPLE_VALUES[field]}, headers=STAFF_H)
        assert r.status_code == 403, field
        r = client.patch(f"/users/{PRIYA_STAFF}", json={"name": "X", field: SAMPLE_VALUES[field]}, headers=STAFF_H)
        assert r.status_code == 403, field
    session.expire_all()
    priya = session.get(User, PRIYA_STAFF)
    assert (priya.role, priya.active, priya.name) == (Role.STAFF, True, "Priya Shah")


def test_field_added_to_the_schema_later_is_refused_for_non_owner(session):
    """Fails closed: a field nobody remembered to protect is still owner-only."""

    class FutureUserUpdate(UserUpdate):
        email: str | None = None

    before = session.get(User, PRIYA_STAFF).email
    with pytest.raises(Forbidden):
        user_service.update_user(
            session, as_user(session, PRIYA_STAFF), PRIYA_STAFF, FutureUserUpdate(email="attacker@example.com")
        )
    session.expire_all()
    assert session.get(User, PRIYA_STAFF).email == before


def test_role_change_audit_records_old_and_new_role(client, session):
    r = client.patch(f"/users/{PRIYA_STAFF}", json={"role": "lawyer"}, headers=OWNER_H)
    assert r.status_code == 200
    event = session.scalars(
        select(AuditEvent).where(AuditEvent.action == "user.updated", AuditEvent.entity_id == PRIYA_STAFF)
    ).one()
    assert event.actor_id == DANA_OWNER
    assert event.details == {"fields": ["role"], "role_from": "staff", "role_to": "lawyer"}
