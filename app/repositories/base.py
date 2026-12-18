"""Base repository: every query is scoped to one firm."""

from typing import Generic, TypeVar

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.db import Base

M = TypeVar("M", bound=Base)


class FirmRepository(Generic[M]):
    model: type[M]

    # Binds the repository to a session and a single firm.
    # Keeping firm_id on the instance is what lets every query below be tenant-scoped automatically.
    def __init__(self, session: Session, firm_id: int):
        self.session = session
        self.firm_id = firm_id

    # Base SELECT for the repository's model, already filtered to this firm.
    # Subclasses build on it so they cannot forget the tenant filter.
    def query(self) -> Select:
        return select(self.model).where(self.model.firm_id == self.firm_id)

    # Fetches one row by primary key within this firm, or None.
    # Goes through query() rather than session.get so ids belonging to other firms are not returned.
    def get(self, id_: int) -> M | None:
        return self.session.scalar(self.query().where(self.model.id == id_))

    # Lists this firm's rows matching simple column == value keyword filters, ordered by id.
    # Filter names are resolved with getattr on the model, so they must be real column attributes.
    def list(self, **filters) -> list[M]:
        stmt = self.query()
        for name, value in filters.items():
            stmt = stmt.where(getattr(self.model, name) == value)
        return list(self.session.scalars(stmt.order_by(self.model.id)))

    # Adds an object to the session, stamping this repository's firm_id when the object has none.
    # Flushes immediately so the generated primary key is available to the caller before commit.
    def add(self, obj: M) -> M:
        if getattr(obj, "firm_id", None) is None:
            obj.firm_id = self.firm_id
        self.session.add(obj)
        self.session.flush()
        return obj
