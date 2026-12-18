from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import NotFound
from app.core.pagination import PageParams, paginate
from app.models import Client
from app.repositories.firms import ClientRepository
from app.services import audit_service


# Creates a client in the current user's firm (the repository scopes it by firm_id) and writes a
# client.created audit event in the same commit.
def create_client(session: Session, current: CurrentUser, data) -> Client:
    client = ClientRepository(session, current.firm_id).add(
        Client(name=data.name, email=data.email, kind=data.kind, locale=data.locale)
    )
    audit_service.record(session, current, "client.created", "client", client.id)
    session.commit()
    return client


# Fetches one client through the firm-scoped repository and raises NotFound when missing, so clients
# of other firms are indistinguishable from non-existent ones.
def get_client(session: Session, current: CurrentUser, client_id: int) -> Client:
    client = ClientRepository(session, current.firm_id).get(client_id)
    if client is None:
        raise NotFound("client not found")
    return client


# Returns a paginated page of the firm's clients ordered by name then id (id keeps the order stable
# between pages). The caller supplies `transform` to shape each row for the response.
def list_clients(session: Session, current: CurrentUser, params: PageParams, transform) -> dict:
    stmt = ClientRepository(session, current.firm_id).query().order_by(Client.name, Client.id)
    return paginate(session, stmt, params, transform)


# Partially updates a client: only fields present in the request (exclude_unset) are copied onto
# the model, then the change is audited and committed.
def update_client(session: Session, current: CurrentUser, client_id: int, data) -> Client:
    client = get_client(session, current, client_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(client, field, value)
    audit_service.record(session, current, "client.updated", "client", client.id)
    session.commit()
    return client
