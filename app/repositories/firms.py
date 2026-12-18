"""Repositories for firm users and clients, plus an unscoped firm lookup."""

from sqlalchemy import select

from app.models import Client, Firm, User
from app.repositories.base import FirmRepository


class UserRepository(FirmRepository[User]):
    """Firm-scoped access to users (lawyers and staff)."""

    model = User

    def by_email(self, email: str) -> User | None:
        """Return this firm's user with exactly this email, or None.

        Case-sensitive match; email is not unique in the schema, so with duplicates an arbitrary first row wins.
        """
        return self.session.scalar(self.query().where(User.email == email))


class ClientRepository(FirmRepository[Client]):
    """Firm-scoped access to clients (people or companies the firm represents)."""

    model = Client

    def search(self, text: str) -> list[Client]:
        """Return this firm's clients whose name contains text (case-insensitive), by name.

        LIKE wildcards in text (% and _) are not escaped.
        """
        return list(self.session.scalars(self.query().where(Client.name.ilike(f"%{text}%")).order_by(Client.name)))


def get_firm(session, firm_id: int) -> Firm | None:
    """Return the Firm row by id, or None.

    Deliberately not a FirmRepository: Firm is the tenant itself and has no firm_id column.
    """
    return session.scalar(select(Firm).where(Firm.id == firm_id))
