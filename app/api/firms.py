from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_session
from app.core.permissions import require_role
from app.models.user import Role
from app.repositories.firms import get_firm
from app.schemas.firms import FirmOut, FirmUpdate, UserIn, UserOut, UserUpdate
from app.services import audit_service, user_service

router = APIRouter(tags=["firm"])


# Returns the firm the authenticated user belongs to.
# There is no firm id in the path: the firm always comes from current.firm_id.
@router.get("/firm", response_model=FirmOut)
def read_firm(current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return get_firm(session, current.firm_id)


# Owner-only partial update of the caller's own firm settings.
# Applies only the fields actually sent (exclude_unset), records a firm.updated audit event listing
# the changed field names, then commits here in the route rather than in a service.
@router.patch("/firm", response_model=FirmOut)
def update_firm(body: FirmUpdate, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    require_role(current, Role.OWNER)
    firm = get_firm(session, current.firm_id)
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(firm, field, value)
    audit_service.record(session, current, "firm.updated", "firm", firm.id, fields=sorted(changes))
    session.commit()
    return firm


# Lists users via user_service.list_users for the current user.
# Thin HTTP wrapper; the response is shaped by the UserOut schema.
@router.get("/users", response_model=list[UserOut])
def list_users(current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return user_service.list_users(session, current)


# Creates a user from a UserIn body; responds 201 with the new user.
# Delegates to user_service.create_user, which owns the creation logic.
@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserIn, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    return user_service.create_user(session, current, body)


# Partially updates a user (PATCH) from a UserUpdate body.
# Delegates to user_service.update_user and returns the updated user.
@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    return user_service.update_user(session, current, user_id, body)
