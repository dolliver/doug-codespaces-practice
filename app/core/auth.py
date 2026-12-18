"""Request authentication.

Real authentication lives in the gateway. By the time a request reaches this
service it carries:

- `X-Firm-Id`: the tenant (always required)
- `X-User-Id`: the acting user (optional; integrations using a firm API key
  act as the firm's first owner)
"""

from dataclasses import dataclass

from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_session
from app.core.errors import Unauthorized
from app.models import Firm, User
from app.models.user import Role


@dataclass(frozen=True)
class CurrentUser:
    """Identity of the caller for one request, resolved from the gateway headers.

    Immutable and detached from the ORM so services can pass it around freely; every tenant-scoped
    query filters on `firm_id` and permission checks read `role`.
    """

    id: int
    firm_id: int
    role: Role
    name: str

    @property
    def is_owner(self) -> bool:
        """Return True for firm owners, who bypass matter access lists (ethical walls)."""
        return self.role == Role.OWNER


def get_current_user(
    x_firm_id: int = Header(...),
    x_user_id: int | None = Header(None),
    session: Session = Depends(get_session),
) -> CurrentUser:
    """Resolve the acting user from `X-Firm-Id` / `X-User-Id` (FastAPI dependency).

    The gateway has already authenticated the caller; here we only check the firm exists and the user is
    active and belongs to it (tenant isolation). Without `X-User-Id` (firm API-key integrations) the
    firm's first active owner, by lowest id, is used. Raises Unauthorized if either lookup fails.
    """
    firm = session.get(Firm, x_firm_id)
    if firm is None:
        raise Unauthorized("unknown firm")

    if x_user_id is not None:
        user = session.scalar(
            select(User).where(User.id == x_user_id, User.firm_id == firm.id, User.active.is_(True))
        )
    else:
        user = session.scalar(
            select(User)
            .where(User.firm_id == firm.id, User.role == Role.OWNER, User.active.is_(True))
            .order_by(User.id)
        )
    if user is None:
        raise Unauthorized("unknown user")
    return CurrentUser(id=user.id, firm_id=firm.id, role=user.role, name=user.name)
