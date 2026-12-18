"""Request/response schemas for the client trust ledger."""

from datetime import datetime

from pydantic import BaseModel

from app.models.trust import TrustKind


class TrustIn(BaseModel):
    """Request to deposit to or withdraw from a client's trust balance.

    amount is not validated here; trust_service rejects non-positive amounts and the endpoint picks the direction.
    """

    client_id: int
    amount: float
    memo: str = ""
    matter_id: int | None = None


class TrustBalanceOut(BaseModel):
    """A client's current trust balance."""

    client_id: int
    balance: float


class LedgerRow(BaseModel):
    """One ledger line with the running balance after it, for statements."""

    id: int
    kind: TrustKind
    amount: float
    memo: str
    invoice_id: int | None
    created_at: datetime
    balance: float
