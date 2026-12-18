"""Client endpoints: CRUD on the firm's clients plus their trust (client money) balance and ledger."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, PageParams, get_current_user, get_session, page_params
from app.schemas.common import Page
from app.schemas.firms import ClientIn, ClientOut, ClientUpdate
from app.schemas.trust import LedgerRow, TrustBalanceOut
from app.services import client_service, trust_service

router = APIRouter(prefix="/clients", tags=["clients"])


@router.get("", response_model=Page[ClientOut])
def list_clients(params: PageParams = Depends(page_params), current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    """GET /clients: paginated list of the caller firm's clients.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    client_service.list_clients.
    """
    return client_service.list_clients(session, current, params, ClientOut.model_validate)


@router.post("", response_model=ClientOut, status_code=201)
def create_client(body: ClientIn, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    """POST /clients: create a client in the caller's firm.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    client_service.create_client.
    """
    return client_service.create_client(session, current, body)


@router.get("/{client_id}", response_model=ClientOut)
def get_client(client_id: int, current: CurrentUser = Depends(get_current_user),
               session: Session = Depends(get_session)):
    """GET /clients/{client_id}: fetch one client of the caller's firm.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    client_service.get_client.
    """
    return client_service.get_client(session, current, client_id)


@router.patch("/{client_id}", response_model=ClientOut)
def update_client(client_id: int, body: ClientUpdate, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    """PATCH /clients/{client_id}: partially update a client.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    client_service.update_client.
    """
    return client_service.update_client(session, current, client_id, body)


@router.get("/{client_id}/trust-balance", response_model=TrustBalanceOut)
def trust_balance(client_id: int, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    """GET /clients/{client_id}/trust-balance: money currently held in trust for the client.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    trust_service.client_balance.
    """
    return {"client_id": client_id, "balance": trust_service.client_balance(session, current, client_id)}


@router.get("/{client_id}/trust-ledger", response_model=list[LedgerRow])
def trust_ledger(client_id: int, current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    """GET /clients/{client_id}/trust-ledger: the client's trust transactions with running balance.

    Any active user of the firm in X-Firm-Id (X-User-Id, or the firm's first owner if omitted). Delegates to
    trust_service.ledger; this is what reconciliations are checked against.
    """
    return trust_service.ledger(session, current, client_id)
