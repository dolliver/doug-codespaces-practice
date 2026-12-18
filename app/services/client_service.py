"""Client CRUD, scoped to the caller's firm, with an audit event on every write."""

from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import NotFound
from app.core.pagination import PageParams, paginate
from app.models import Client
from app.repositories.firms import ClientRepository
from app.services import audit_service


def create_client(session: Session, current: CurrentUser, data) -> Client:
    """Create a client in the caller's firm and write a `client.created` audit event; commits.

    No role check: any firm user may add a client.
    """
    client = ClientRepository(session, current.firm_id).add(
        Client(name=data.name, email=data.email, kind=data.kind, locale=data.locale)
    )
    audit_service.record(session, current, "client.created", "client", client.id)
    session.commit()
    return client


def get_client(session: Session, current: CurrentUser, client_id: int) -> Client:
    """Load a client in the caller's firm or raise NotFound (other firms' clients look missing)."""
    client = ClientRepository(session, current.firm_id).get(client_id)
    if client is None:
        raise NotFound("client not found")
    return client


def list_clients(session: Session, current: CurrentUser, params: PageParams, transform) -> dict:
    """Return one page of the firm's clients ordered by name then id (stable order for pagination)."""
    stmt = ClientRepository(session, current.firm_id).query().order_by(Client.name, Client.id)
    return paginate(session, stmt, params, transform)


def update_client(session: Session, current: CurrentUser, client_id: int, data) -> Client:
    """Apply a partial update to a client and write a `client.updated` audit event; commits.

    The event does not record which fields changed (unlike matter and user updates).
    """
    client = get_client(session, current, client_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(client, field, value)
    audit_service.record(session, current, "client.updated", "client", client.id)
    session.commit()
    return client
