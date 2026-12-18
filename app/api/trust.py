"""Trust (client money) endpoints: deposits and withdrawals on a client's trust ledger.

Trust money belongs to the client, so balances must never go negative and moves must be audited.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, get_current_user, get_session
from app.schemas.trust import TrustIn
from app.services import trust_service

router = APIRouter(prefix="/trust", tags=["trust"])


@router.post("/deposits", status_code=201)
def deposit(body: TrustIn, current: CurrentUser = Depends(get_current_user),
            session: Session = Depends(get_session)):
    """POST /trust/deposits: record money received into trust for a client; returns the new client balance.

    Any active user of the firm in X-Firm-Id.
    """
    # Delegates to trust_service.deposit. No role check here or in the service, unlike withdrawals (suspected gap,
    # no issue filed yet).
    balance = trust_service.deposit(session, current, body.client_id, body.amount, body.memo, body.matter_id)
    return {"client_balance": balance}


@router.post("/withdrawals", status_code=201)
def withdraw(body: TrustIn, current: CurrentUser = Depends(get_current_user),
             session: Session = Depends(get_session)):
    """POST /trust/withdrawals: record money paid out of trust for a client; returns the new client balance.

    Owner or lawyer.
    """
    # Role is checked in trust_service.withdraw.
    balance = trust_service.withdraw(session, current, body.client_id, body.amount, body.memo, body.matter_id)
    return {"client_balance": balance}
