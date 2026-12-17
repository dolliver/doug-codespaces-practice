"""Base repository: every query is scoped to one firm."""

from typing import Generic, TypeVar

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.db import Base

M = TypeVar("M", bound=Base)


class FirmRepository(Generic[M]):
    model: type[M]

    def __init__(self, session: Session, firm_id: int):
        self.session = session
        self.firm_id = firm_id

    def query(self) -> Select:
        return select(self.model).where(self.model.firm_id == self.firm_id)

    def get(self, id_: int) -> M | None:
        return self.session.scalar(self.query().where(self.model.id == id_))

    def list(self, **filters) -> list[M]:
        stmt = self.query()
        for name, value in filters.items():
            stmt = stmt.where(getattr(self.model, name) == value)
        return list(self.session.scalars(stmt.order_by(self.model.id)))

    def add(self, obj: M) -> M:
        if getattr(obj, "firm_id", None) is None:
            obj.firm_id = self.firm_id
        self.session.add(obj)
        self.session.flush()
        return obj
