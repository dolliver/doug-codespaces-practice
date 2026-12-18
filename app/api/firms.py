"""Firm (tenant) settings and user management endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_session
from app.core.permissions import require_role
from app.models.user import Role
from app.repositories.firms import get_firm
from app.schemas.firms import FirmOut, FirmUpdate, UserIn, UserOut, UserUpdate
from app.services import audit_service, user_service

router = APIRouter(tags=["firm"])


@router.get("/firm", response_model=FirmOut)
def read_firm(current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    """GET /firm: settings of the caller's firm (country, locale, jurisdiction).

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted).
    """
    return get_firm(session, current.firm_id)


@router.patch("/firm", response_model=FirmOut)
def update_firm(body: FirmUpdate, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    """PATCH /firm: change firm settings such as locale or jurisdiction.

    Owner only. Writes a firm.updated audit event listing the changed fields, then commits.
    """
    require_role(current, Role.OWNER)
    firm = get_firm(session, current.firm_id)
    changes = body.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(firm, field, value)
    audit_service.record(session, current, "firm.updated", "firm", firm.id, fields=sorted(changes))
    session.commit()
    return firm


@router.get("/users", response_model=list[UserOut])
def list_users(current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    """GET /users: list the users of the caller's firm.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    user_service.list_users.
    """
    return user_service.list_users(session, current)


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserIn, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    """POST /users: add a user to the caller's firm.

    Owner only (checked in user_service.create_user).
    """
    return user_service.create_user(session, current, body)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    """PATCH /users/{user_id}: update a user (name, role, rate, active).

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Role rules are
    enforced in user_service.update_user.
    """
    return user_service.update_user(session, current, user_id, body)
