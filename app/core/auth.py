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
    id: int
    firm_id: int
    role: Role
    name: str

    # Convenience flag telling callers whether this user holds the OWNER role.
    # Exposed as a property so permission checks read naturally (current.is_owner).
    @property
    def is_owner(self) -> bool:
        return self.role == Role.OWNER


# FastAPI dependency that resolves the acting user from the gateway-supplied X-Firm-Id / X-User-Id headers.
# Without X-User-Id (firm API key integrations) it falls back to the firm's lowest-id active owner.
# Raises Unauthorized when the firm is unknown or no matching active user exists in that firm.
def get_current_user(
    x_firm_id: int = Header(...),
    x_user_id: int | None = Header(None),
    session: Session = Depends(get_session),
) -> CurrentUser:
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
