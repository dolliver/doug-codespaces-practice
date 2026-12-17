from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import NotFound
from app.core.pagination import PageParams, paginate
from app.models import Client
from app.repositories.firms import ClientRepository
from app.services import audit_service


def create_client(session: Session, current: CurrentUser, data) -> Client:
    client = ClientRepository(session, current.firm_id).add(
        Client(name=data.name, email=data.email, kind=data.kind, locale=data.locale)
    )
    audit_service.record(session, current, "client.created", "client", client.id)
    session.commit()
    return client


def get_client(session: Session, current: CurrentUser, client_id: int) -> Client:
    client = ClientRepository(session, current.firm_id).get(client_id)
    if client is None:
        raise NotFound("client not found")
    return client


def list_clients(session: Session, current: CurrentUser, params: PageParams, transform) -> dict:
    stmt = ClientRepository(session, current.firm_id).query().order_by(Client.name, Client.id)
    return paginate(session, stmt, params, transform)


def update_client(session: Session, current: CurrentUser, client_id: int, data) -> Client:
    client = get_client(session, current, client_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(client, field, value)
    audit_service.record(session, current, "client.updated", "client", client.id)
    session.commit()
    return client
