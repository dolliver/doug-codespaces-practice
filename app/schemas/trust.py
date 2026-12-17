from datetime import datetime

from pydantic import BaseModel

from app.models.trust import TrustKind


class TrustIn(BaseModel):
    client_id: int
    amount: float
    memo: str = ""
    matter_id: int | None = None


class TrustBalanceOut(BaseModel):
    client_id: int
    balance: float


class LedgerRow(BaseModel):
    id: int
    kind: TrustKind
    amount: float
    memo: str
    invoice_id: int | None
    created_at: datetime
    balance: float
