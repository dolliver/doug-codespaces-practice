from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.core.permissions import require_role
from app.models import User
from app.models.user import Role
from app.repositories.firms import UserRepository
from app.services import audit_service


def list_users(session: Session, current: CurrentUser) -> list[User]:
    return UserRepository(session, current.firm_id).list()


def get_user(session: Session, current: CurrentUser, user_id: int) -> User:
    user = UserRepository(session, current.firm_id).get(user_id)
    if user is None:
        raise NotFound("user not found")
    return user


def create_user(session: Session, current: CurrentUser, data) -> User:
    require_role(current, Role.OWNER)
    repo = UserRepository(session, current.firm_id)
    if repo.by_email(data.email):
        raise Conflict("email already in use")
    if data.default_rate < 0:
        raise ValidationFailed("rate must not be negative")
    user = repo.add(User(name=data.name, email=data.email, role=data.role, default_rate=data.default_rate))
    audit_service.record(session, current, "user.created", "user", user.id, role=user.role.value)
    session.commit()
    return user


# The only fields a non-owner may change, and only on their own profile.
# Anything else (including fields added later) is owner-only.
SELF_EDITABLE_FIELDS = {"name"}


def update_user(session: Session, current: CurrentUser, user_id: int, data) -> User:
    user = get_user(session, current, user_id)
    changes = data.model_dump(exclude_unset=True)
    if current.role != Role.OWNER and (user.id != current.id or changes.keys() - SELF_EDITABLE_FIELDS):
        require_role(current, Role.OWNER)
    if user.role == Role.OWNER and user.active and _removes_owner(changes):
        active_owners = UserRepository(session, current.firm_id).list(role=Role.OWNER, active=True)
        if len(active_owners) <= 1:
            raise Conflict("cannot demote or deactivate the last active owner")
    if "default_rate" in changes and changes["default_rate"] < 0:
        raise ValidationFailed("rate must not be negative")
    details: dict = {"fields": sorted(changes)}
    if changes.get("role") is not None:
        details.update(role_from=user.role.value, role_to=changes["role"].value)
    for field, value in changes.items():
        setattr(user, field, value)
    audit_service.record(session, current, "user.updated", "user", user.id, **details)
    session.commit()
    return user


def _removes_owner(changes: dict) -> bool:
    return ("role" in changes and changes["role"] != Role.OWNER) or changes.get("active") is False
