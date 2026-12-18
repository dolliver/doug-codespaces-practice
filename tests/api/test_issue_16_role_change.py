import pytest

from app.core.errors import Forbidden
from app.schemas.firms import UserUpdate
from app.services.user_service import update_user
from tests.conftest import AOIFE_OWNER_IE, DANA_OWNER, IE_FIRM, PRIYA_STAFF, SAM_LAWYER, US_FIRM, as_user, headers


# Reads the firm's users back as the owner, keyed by id, to see what was actually stored.
def _users_as_owner(client) -> dict[int, dict]:
    return {u["id"]: u for u in client.get("/users", headers=headers(US_FIRM, DANA_OWNER)).json()}


# Issue #16 (reported case): a staff user tries to make themselves owner and must be refused.
# The role read back by the owner must still be staff.
def test_staff_cannot_promote_self(client):
    r = client.patch(f"/users/{PRIYA_STAFF}", json={"role": "owner"}, headers=headers(US_FIRM, PRIYA_STAFF))
    assert r.status_code == 403
    assert _users_as_owner(client)[PRIYA_STAFF]["role"] == "staff"


# Issue #16 variations: a non-owner must not change role, default_rate or active status, on themselves or a
# colleague, and must not edit a colleague's record at all. Each gets 403 and the stored value is unchanged.
@pytest.mark.parametrize(
    ("actor", "target", "body", "field", "unchanged"),
    [
        pytest.param(PRIYA_STAFF, SAM_LAWYER, {"default_rate": 1}, "default_rate", 215.5, id="staff_sets_other_rate"),
        pytest.param(PRIYA_STAFF, DANA_OWNER, {"active": False}, "active", True, id="staff_deactivates_owner"),
        pytest.param(SAM_LAWYER, SAM_LAWYER, {"role": "owner"}, "role", "lawyer", id="lawyer_promotes_self"),
        pytest.param(PRIYA_STAFF, PRIYA_STAFF, {"default_rate": 999}, "default_rate", 120.0, id="staff_sets_own_rate"),
        pytest.param(PRIYA_STAFF, SAM_LAWYER, {"name": "X"}, "name", "Sam Cole", id="staff_renames_other"),
    ],
)
def test_non_owner_cannot_change_protected_fields(client, actor, target, body, field, unchanged):
    r = client.patch(f"/users/{target}", json=body, headers=headers(US_FIRM, actor))
    assert r.status_code == 403
    assert _users_as_owner(client)[target][field] == unchanged


# Guard: the owner may still change another user's role.
def test_owner_can_change_role(client):
    r = client.patch(f"/users/{PRIYA_STAFF}", json={"role": "lawyer"}, headers=headers(US_FIRM, DANA_OWNER))
    assert r.status_code == 200
    assert _users_as_owner(client)[PRIYA_STAFF]["role"] == "lawyer"


# Guard: another firm's owner cannot even find a firm-1 user (tenant scoping), so 404 and nothing changes.
def test_other_firm_gets_404(client):
    r = client.patch(f"/users/{PRIYA_STAFF}", json={"role": "owner"}, headers=headers(IE_FIRM, AOIFE_OWNER_IE))
    assert r.status_code == 404
    assert _users_as_owner(client)[PRIYA_STAFF]["role"] == "staff"


# Guard, product default: a non-owner may still edit their own name, and the role stays as it was.
def test_staff_can_edit_own_name(client):
    r = client.patch(f"/users/{PRIYA_STAFF}", json={"name": "Priya S"}, headers=headers(US_FIRM, PRIYA_STAFF))
    assert r.status_code == 200
    stored = _users_as_owner(client)[PRIYA_STAFF]
    assert stored["name"] == "Priya S"
    assert stored["role"] == "staff"


# A field added to UserUpdate later, standing in for e.g. email or permissions.
class _FutureUserUpdate(UserUpdate):
    email: str | None = None


# Guard: the self-edit rule is an allow list, so a field it doesn't name is owner-only by default.
# Staff sending an unknown field on their own record is refused before anything is written.
def test_unknown_field_is_not_self_editable(session):
    staff = as_user(session, PRIYA_STAFF)
    with pytest.raises(Forbidden):
        update_user(session, staff, PRIYA_STAFF, _FutureUserUpdate(email="priya@evil.example"))
