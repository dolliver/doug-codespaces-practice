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
    code = "insufficient_funds"


# Shared guard that raises ValidationFailed for zero or negative amounts. Ledger rows store a positive
# amount and the transaction kind carries the direction, so every entry point validates this first.
def _positive(amount: float) -> None:
    if amount <= 0:
        raise ValidationFailed("amount must be positive")


# Adds a DEPOSIT transaction to a client's trust ledger after checking the amount and that the client
# exists in the firm. Audited and committed, then returns the client's new trust balance.
# No role check is applied here.
def deposit(session: Session, current: CurrentUser, client_id: int, amount: float, memo: str = "",
            matter_id: int | None = None) -> float:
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


# Owner/lawyer only. Adds a WITHDRAWAL transaction and returns the client's balance afterwards.
# The funds check compares the amount with the firm-wide trust balance (repo.firm_balance), not the
# individual client's balance; the client is not looked up and no audit event is recorded.
def withdraw(session: Session, current: CurrentUser, client_id: int, amount: float, memo: str = "",
             matter_id: int | None = None) -> float:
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


# Adds a TRANSFER transaction moving client trust money to an invoice, refusing with
# InsufficientFunds if that client's own balance is too low. Deliberately does not commit so
# invoice_service.record_payment can save the payment atomically with it.
def transfer_to_invoice(session: Session, current: CurrentUser, invoice: Invoice, amount: float) -> TrustTransaction:
    """Move money from the client's trust balance to pay an invoice.

    Does not commit: the caller records the payment in the same transaction.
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


# Thin wrapper returning a client's current trust balance from the firm-scoped repository.
# It does not check that the client exists.
def client_balance(session: Session, current: CurrentUser, client_id: int) -> float:
    return TrustRepository(session, current.firm_id).client_balance(client_id)


# Returns the client's trust transactions as dicts with a running balance, accumulated from each
# transaction's signed_amount in the order the repository returns them. Raises NotFound for unknown
# clients.
def ledger(session: Session, current: CurrentUser, client_id: int) -> list[dict]:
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
