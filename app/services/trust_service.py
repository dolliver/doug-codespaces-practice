"""Client money (trust / IOLTA) ledger.

Money held in trust belongs to the client. The ledger is append-only:
corrections are new transactions, never edits.
"""

from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.core.permissions import require_role
from app.models import Invoice, Matter, TrustTransaction
from app.models.trust import TrustKind
from app.models.user import Role
from app.repositories.firms import ClientRepository
from app.repositories.trust import TrustRepository
from app.services import audit_service


class InsufficientFunds(Conflict):
    """Conflict raised when a trust withdrawal or transfer would overdraw the balance."""

    code = "insufficient_funds"


def _positive(amount: float) -> None:
    """Raise ValidationFailed unless the amount is positive (ledger rows are unsigned; kind gives the sign)."""
    if amount <= 0:
        raise ValidationFailed("amount must be positive")


def deposit(session: Session, current: CurrentUser, client_id: int, amount: float, memo: str = "",
            matter_id: int | None = None) -> float:
    """Record a trust deposit for a client of the caller's firm and return the client's new balance; commits.

    Any role may deposit. Writes `trust.deposit`. matter_id is not checked to belong to the client or firm.
    """
    _positive(amount)
    if ClientRepository(session, current.firm_id).get(client_id) is None:
        raise NotFound("client not found")
    repo = TrustRepository(session, current.firm_id)
    tx = repo.add(
        TrustTransaction(
            client_id=client_id, matter_id=matter_id, kind=TrustKind.DEPOSIT, amount=amount, memo=memo,
            created_by_id=current.id,
        )
    )
    audit_service.record(session, current, "trust.deposit", "trust_transaction", tx.id, client_id=client_id,
                         amount=amount)
    session.commit()
    return repo.client_balance(client_id)


def withdraw(session: Session, current: CurrentUser, client_id: int, amount: float, memo: str = "",
             matter_id: int | None = None) -> float:
    """Record a trust withdrawal for a client and return the client's new balance; commits.

    Owner/lawyer only. Checks the whole firm's trust balance, not the client's, so one client's money can
    cover another's withdrawal and the client balance can go negative (issue 05). The client is not checked
    to exist, and no audit event is written (issue 12).
    """
    require_role(current, Role.OWNER, Role.LAWYER)
    _positive(amount)
    repo = TrustRepository(session, current.firm_id)
    if repo.firm_balance() < amount:
        raise InsufficientFunds("not enough money in trust")
    repo.add(
        TrustTransaction(
            client_id=client_id, matter_id=matter_id, kind=TrustKind.WITHDRAWAL, amount=amount, memo=memo,
            created_by_id=current.id,
        )
    )
    session.commit()
    return repo.client_balance(client_id)


def transfer_to_invoice(session: Session, current: CurrentUser, invoice: Invoice, amount: float) -> TrustTransaction:
    """Move money from the client's trust balance to pay an invoice.

    Does not commit: the caller records the payment in the same transaction. Checks the client balance
    (InsufficientFunds) and writes `trust.transfer`.
    """
    _positive(amount)
    matter = session.get(Matter, invoice.matter_id)
    repo = TrustRepository(session, current.firm_id)
    if repo.client_balance(matter.client_id) < amount:
        raise InsufficientFunds("client trust balance is too low")
    tx = repo.add(
        TrustTransaction(
            client_id=matter.client_id, matter_id=matter.id, kind=TrustKind.TRANSFER, amount=amount,
            memo=f"Payment of invoice {invoice.number}", invoice_id=invoice.id, created_by_id=current.id,
        )
    )
    audit_service.record(session, current, "trust.transfer", "trust_transaction", tx.id, invoice_id=invoice.id,
                         amount=amount)
    return tx


def client_balance(session: Session, current: CurrentUser, client_id: int) -> float:
    """Return a client's current trust balance (does not check the client exists)."""
    return TrustRepository(session, current.firm_id).client_balance(client_id)


def ledger(session: Session, current: CurrentUser, client_id: int) -> list[dict]:
    """Return the client's trust ledger rows with a running balance (client statement view).

    Raises NotFound if the client is not in the caller's firm.
    """
    if ClientRepository(session, current.firm_id).get(client_id) is None:
        raise NotFound("client not found")
    running = 0.0
    rows = []
    for tx in TrustRepository(session, current.firm_id).ledger(client_id):
        running += tx.signed_amount
        rows.append(
            {
                "id": tx.id,
                "kind": tx.kind,
                "amount": tx.amount,
                "memo": tx.memo,
                "invoice_id": tx.invoice_id,
                "created_at": tx.created_at,
                "balance": running,
            }
        )
    return rows
