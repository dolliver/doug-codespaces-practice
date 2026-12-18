from sqlalchemy import select

from app.models import Client, Firm, User
from app.repositories.base import FirmRepository


class UserRepository(FirmRepository[User]):
    model = User

    # Finds a user of this firm by exact email match, or None.
    # Scoped through query() so the lookup only considers users of this firm.
    def by_email(self, email: str) -> User | None:
        return self.session.scalar(self.query().where(User.email == email))


class ClientRepository(FirmRepository[Client]):
    model = Client

    # Case-insensitive substring search over this firm's client names, sorted by name.
    # The text is wrapped in % wildcards and matched with ILIKE to drive client pickers and search boxes.
    def search(self, text: str) -> list[Client]:
        return list(self.session.scalars(self.query().where(Client.name.ilike(f"%{text}%")).order_by(Client.name)))


# Fetches a Firm row by id, or None.
# A module-level function because Firm is the tenant itself and has no firm_id for FirmRepository to scope on.
def get_firm(session, firm_id: int) -> Firm | None:
    return session.scalar(select(Firm).where(Firm.id == firm_id))
