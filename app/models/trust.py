"""Client trust account (IOLTA) ledger model."""

import enum

from sqlalchemy import Enum, Float, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import FirmScopedMixin, TimestampMixin


class TrustKind(str, enum.Enum):
    """Kind of trust movement; only DEPOSIT increases a balance."""

    DEPOSIT = "deposit"
    WITHDRAWAL = "withdrawal"
    TRANSFER = "transfer"  # trust -> operating, to pay an invoice


class TrustTransaction(FirmScopedMixin, TimestampMixin, Base):
    """Append-only client money ledger. Balances are sums over this table."""

    __tablename__ = "trust_transaction"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("client.id"), index=True)
    matter_id: Mapped[int | None] = mapped_column(ForeignKey("matter.id"))
    kind: Mapped[TrustKind] = mapped_column(Enum(TrustKind))
    amount: Mapped[float] = mapped_column(Float)
    memo: Mapped[str] = mapped_column(String(500), default="")
    invoice_id: Mapped[int | None] = mapped_column(ForeignKey("invoice.id"))
    created_by_id: Mapped[int | None] = mapped_column(ForeignKey("user.id"))

    @property
    def signed_amount(self) -> float:
        """Return amount signed for balance math: positive for deposits, negative otherwise.

        Mirrors the SQL CASE used by TrustRepository; amount itself is stored positive.
        """
        return self.amount if self.kind == TrustKind.DEPOSIT else -self.amount
