"""Base repository: every query is scoped to one firm."""

from typing import Generic, TypeVar

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.db import Base

M = TypeVar("M", bound=Base)


class FirmRepository(Generic[M]):
    """Generic repository bound to one session and one firm_id.

    Tenant isolation lives here: query() always filters on firm_id, so subclasses inherit it as long as they
    build on query(). Nothing in this class commits; the calling service decides when to commit.
    """

    model: type[M]

    def __init__(self, session: Session, firm_id: int):
        """Bind the repository to a DB session and the caller's firm."""
        self.session = session
        self.firm_id = firm_id

    def query(self) -> Select:
        """Return a SELECT of the model already filtered to this firm.

        Every subclass query should start from here so cross-firm rows can never leak.
        """
        return select(self.model).where(self.model.firm_id == self.firm_id)

    def get(self, id_: int) -> M | None:
        """Return the row with this id if it belongs to this firm, else None.

        A row from another firm looks the same as a missing row, so callers turn it into a 404.
        """
        return self.session.scalar(self.query().where(self.model.id == id_))

    def list(self, **filters) -> list[M]:
        """Return this firm's rows matching equality filters, ordered by id.

        Filter names are model attribute names; an unknown name raises AttributeError.
        """
        stmt = self.query()
        for name, value in filters.items():
            stmt = stmt.where(getattr(self.model, name) == value)
        return list(self.session.scalars(stmt.order_by(self.model.id)))

    def add(self, obj: M) -> M:
        """Stamp firm_id if missing, add the object and flush to get its id.

        Flushes (so ids/defaults are populated) but does not commit. A firm_id already set on obj is kept as is.
        """
        if getattr(obj, "firm_id", None) is None:
            obj.firm_id = self.firm_id
        self.session.add(obj)
        self.session.flush()
        return obj
