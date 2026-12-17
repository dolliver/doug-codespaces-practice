from sqlalchemy import case, func, select

from app.models import TrustTransaction
from app.models.trust import TrustKind
from app.repositories.base import FirmRepository

_signed = case((TrustTransaction.kind == TrustKind.DEPOSIT, TrustTransaction.amount), else_=-TrustTransaction.amount)


class TrustRepository(FirmRepository[TrustTransaction]):
    model = TrustTransaction

    def firm_balance(self) -> float:
        return self.session.scalar(
            select(func.coalesce(func.sum(_signed), 0.0)).where(TrustTransaction.firm_id == self.firm_id)
        )

    def client_balance(self, client_id: int) -> float:
        return self.session.scalar(
            select(func.coalesce(func.sum(_signed), 0.0)).where(
                TrustTransaction.firm_id == self.firm_id, TrustTransaction.client_id == client_id
            )
        )

    def ledger(self, client_id: int) -> list[TrustTransaction]:
        stmt = self.query().where(TrustTransaction.client_id == client_id).order_by(TrustTransaction.id)
        return list(self.session.scalars(stmt))
