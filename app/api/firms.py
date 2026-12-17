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
    return get_firm(session, current.firm_id)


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


@router.get("/users", response_model=list[UserOut])
def list_users(current: CurrentUser = Depends(get_current_user), session: Session = Depends(get_session)):
    return user_service.list_users(session, current)


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserIn, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    return user_service.create_user(session, current, body)


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, current: CurrentUser = Depends(get_current_user),
                session: Session = Depends(get_session)):
    return user_service.update_user(session, current, user_id, body)
