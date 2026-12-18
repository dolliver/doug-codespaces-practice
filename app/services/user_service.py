from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.core.permissions import require_role
from app.models import User
from app.models.user import Role
from app.repositories.firms import UserRepository
from app.services import audit_service


# Lists all users of the current user's firm via the firm-scoped repository. No role restriction.
# Used for firm user listings; results never include users from other firms.
def list_users(session: Session, current: CurrentUser) -> list[User]:
    return UserRepository(session, current.firm_id).list()


# Fetches one user within the firm or raises NotFound, so users from other firms cannot be read.
# Also reused by update_user as its existence check.
def get_user(session: Session, current: CurrentUser, user_id: int) -> User:
    user = UserRepository(session, current.firm_id).get(user_id)
    if user is None:
        raise NotFound("user not found")
    return user


# Owner only. Creates a user after rejecting an email already known to the repository and a negative
# default rate. The new user's role is recorded in the audit event.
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


# The only fields a non-owner may change, and only on their own record (issue #16). An allow list, so
# a field added to UserUpdate later is owner-only until someone deliberately adds it here.
SELF_EDITABLE_FIELDS = frozenset({"name"})


# Partially updates a user with the fields sent, rejecting a negative default_rate, and audits the
# changed field names. Owners may change anything; any other user may only edit the fields in
# SELF_EDITABLE_FIELDS on their own record. Anything else, or a colleague's record, needs the OWNER role.
def update_user(session: Session, current: CurrentUser, user_id: int, data) -> User:
    user = get_user(session, current, user_id)
    changes = data.model_dump(exclude_unset=True)
    if user.id != current.id or not changes.keys() <= SELF_EDITABLE_FIELDS:
        require_role(current, Role.OWNER)
    if "default_rate" in changes and changes["default_rate"] < 0:
        raise ValidationFailed("rate must not be negative")
    for field, value in changes.items():
        setattr(user, field, value)
    audit_service.record(session, current, "user.updated", "user", user.id, fields=sorted(changes))
    session.commit()
    return user
