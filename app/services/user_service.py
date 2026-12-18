"""Firm users (owner, lawyer, staff): listing, creation and profile/role/rate updates."""

from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.core.permissions import require_role
from app.models import User
from app.models.user import Role
from app.repositories.firms import UserRepository
from app.services import audit_service


def list_users(session: Session, current: CurrentUser) -> list[User]:
    """List the users of the caller's firm."""
    return UserRepository(session, current.firm_id).list()


def get_user(session: Session, current: CurrentUser, user_id: int) -> User:
    """Load a user in the caller's firm or raise NotFound."""
    user = UserRepository(session, current.firm_id).get(user_id)
    if user is None:
        raise NotFound("user not found")
    return user


def create_user(session: Session, current: CurrentUser, data) -> User:
    """Create a firm user; owner only; writes `user.created` with the role; commits.

    Raises Conflict if the email is taken and ValidationFailed on a negative default rate.
    """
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


def update_user(session: Session, current: CurrentUser, user_id: int, data) -> User:
    """Apply a partial update to a firm user; writes `user.updated` with field names; commits.

    No role check, so any user (including staff) can change any user's role or rate, even their own to
    owner. Note: see issue 16.
    """
    user = get_user(session, current, user_id)
    changes = data.model_dump(exclude_unset=True)
    if "default_rate" in changes and changes["default_rate"] < 0:
        raise ValidationFailed("rate must not be negative")
    for field, value in changes.items():
        setattr(user, field, value)
    audit_service.record(session, current, "user.updated", "user", user.id, fields=sorted(changes))
    session.commit()
    return user
