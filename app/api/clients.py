from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, PageParams, get_current_user, get_session, page_params
from app.schemas.common import Page
from app.schemas.firms import ClientIn, ClientOut, ClientUpdate
from app.schemas.trust import LedgerRow, TrustBalanceOut
from app.services import client_service, trust_service

router = APIRouter(prefix="/clients", tags=["clients"])


# Paginated list of clients.
# Passes ClientOut.model_validate to client_service.list_clients so rows are serialized per page.
@router.get("", response_model=Page[ClientOut])
def list_clients(params: PageParams = Depends(page_params), current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    return client_service.list_clients(session, current, params, ClientOut.model_validate)


# Creates a client from a ClientIn body; responds 201 with the new client.
# Thin HTTP wrapper around client_service.create_client.
@router.post("", response_model=ClientOut, status_code=201)
def create_client(body: ClientIn, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    return client_service.create_client(session, current, body)


# Fetches a single client by id.
# Delegates to client_service.get_client with the current user.
@router.get("/{client_id}", response_model=ClientOut)
def get_client(client_id: int, current: CurrentUser = Depends(get_current_user),
               session: Session = Depends(get_session)):
    return client_service.get_client(session, current, client_id)


# Partially updates a client (PATCH) from a ClientUpdate body.
# Delegates to client_service.update_client and returns the updated client.
@router.patch("/{client_id}", response_model=ClientOut)
def update_client(client_id: int, body: ClientUpdate, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    return client_service.update_client(session, current, client_id, body)


# Returns the client's current trust balance as computed by trust_service.client_balance.
# Wraps the bare number with the client_id from the path to match the TrustBalanceOut schema.
@router.get("/{client_id}/trust-balance", response_model=TrustBalanceOut)
def trust_balance(client_id: int, current: CurrentUser = Depends(get_current_user),
                  session: Session = Depends(get_session)):
    return {"client_id": client_id, "balance": trust_service.client_balance(session, current, client_id)}


# Returns the client's trust ledger rows (the transaction history behind the balance).
# Delegates to trust_service.ledger; the response is shaped by the LedgerRow schema.
@router.get("/{client_id}/trust-ledger", response_model=list[LedgerRow])
def trust_ledger(client_id: int, current: CurrentUser = Depends(get_current_user),
                 session: Session = Depends(get_session)):
    return trust_service.ledger(session, current, client_id)
