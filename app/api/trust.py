from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_session
from app.schemas.trust import TrustIn
from app.services import trust_service

router = APIRouter(prefix="/trust", tags=["trust"])


# Records a deposit of client money into trust via trust_service.deposit.
# Returns the client's balance as reported by the service so the caller sees the effect right away.
@router.post("/deposits", status_code=201)
def deposit(body: TrustIn, current: CurrentUser = Depends(get_current_user),
            session: Session = Depends(get_session)):
    balance = trust_service.deposit(session, current, body.client_id, body.amount, body.memo, body.matter_id)
    return {"client_balance": balance}


# Records a withdrawal of client money from trust via trust_service.withdraw.
# Shares the TrustIn body with deposits and likewise returns the resulting client balance.
@router.post("/withdrawals", status_code=201)
def withdraw(body: TrustIn, current: CurrentUser = Depends(get_current_user),
             session: Session = Depends(get_session)):
    balance = trust_service.withdraw(session, current, body.client_id, body.amount, body.memo, body.matter_id)
    return {"client_balance": balance}
