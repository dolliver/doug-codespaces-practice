"""Repository for the client trust (IOLTA) ledger.

Balances are computed by summing signed amounts: deposits add, withdrawals and transfers subtract."""

from sqlalchemy import case, func, select

from app.models import TrustTransaction
from app.models.trust import TrustKind
from app.repositories.base import FirmRepository

_signed = case((TrustTransaction.kind == TrustKind.DEPOSIT, TrustTransaction.amount), else_=-TrustTransaction.amount)


class TrustRepository(FirmRepository[TrustTransaction]):
    """Firm-scoped reads over the append-only trust ledger.

    Balances are recomputed from rows each time (no stored balance). Amounts are Float, so sums can drift by cents.
    """

    model = TrustTransaction

    def firm_balance(self) -> float:
        """Return the firm's total trust balance across all clients (0.0 when empty)."""
        return self.session.scalar(
            select(func.coalesce(func.sum(_signed), 0.0)).where(TrustTransaction.firm_id == self.firm_id)
        )

    def client_balance(self, client_id: int) -> float:
        """Return one client's trust balance within this firm.

        Meant to enforce that a client's trust funds never go negative (transfer_to_invoice uses it; withdraw
        checks firm_balance instead). Not locked, so callers' check-then-write can race.
        """
        return self.session.scalar(
            select(func.coalesce(func.sum(_signed), 0.0)).where(
                TrustTransaction.firm_id == self.firm_id, TrustTransaction.client_id == client_id
            )
        )

    def ledger(self, client_id: int) -> list[TrustTransaction]:
        """Return the client's trust transactions in insertion (id) order for a running-balance view."""
        stmt = self.query().where(TrustTransaction.client_id == client_id).order_by(TrustTransaction.id)
        return list(self.session.scalars(stmt))
