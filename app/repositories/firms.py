from sqlalchemy import select

from app.models import Client, Firm, User
from app.repositories.base import FirmRepository


class UserRepository(FirmRepository[User]):
    model = User

    def by_email(self, email: str) -> User | None:
        return self.session.scalar(self.query().where(User.email == email))


class ClientRepository(FirmRepository[Client]):
    model = Client

    def search(self, text: str) -> list[Client]:
        return list(self.session.scalars(self.query().where(Client.name.ilike(f"%{text}%")).order_by(Client.name)))


def get_firm(session, firm_id: int) -> Firm | None:
    return session.scalar(select(Firm).where(Firm.id == firm_id))
