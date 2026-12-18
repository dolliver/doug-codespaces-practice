from sqlalchemy import case, func, select

from app.models import TrustTransaction
from app.models.trust import TrustKind
from app.repositories.base import FirmRepository

_signed = case((TrustTransaction.kind == TrustKind.DEPOSIT, TrustTransaction.amount), else_=-TrustTransaction.amount)


class TrustRepository(FirmRepository[TrustTransaction]):
    model = TrustTransaction

    # Net trust balance across the whole firm: deposits count positive, every other kind negative (see _signed).
    # Summed in SQL with COALESCE so an empty ledger yields 0.0.
    def firm_balance(self) -> float:
        return self.session.scalar(
            select(func.coalesce(func.sum(_signed), 0.0)).where(TrustTransaction.firm_id == self.firm_id)
        )

    # Net trust balance held for a single client of this firm, using the same signed-sum as firm_balance.
    # Kept per client so callers can check the funds available to that specific client.
    def client_balance(self, client_id: int) -> float:
        return self.session.scalar(
            select(func.coalesce(func.sum(_signed), 0.0)).where(
                TrustTransaction.firm_id == self.firm_id, TrustTransaction.client_id == client_id
            )
        )

    # Returns a client's trust transactions in insertion (id) order.
    # Id order gives a stable chronological ledger for statements and running balances.
    def ledger(self, client_id: int) -> list[TrustTransaction]:
        stmt = self.query().where(TrustTransaction.client_id == client_id).order_by(TrustTransaction.id)
        return list(self.session.scalars(stmt))
