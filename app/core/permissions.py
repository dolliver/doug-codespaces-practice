"""Authorisation helpers shared by services."""

from sqlalchemy import Select, and_, exists, not_, or_, select
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import Forbidden
from app.models import Matter, MatterAccess
from app.models.matter import AccessMode
from app.models.user import Role


def require_role(current: CurrentUser, *roles: Role) -> None:
    """Raise Forbidden unless the caller has one of `roles`; guards admin-only and billing actions."""
    if current.role not in roles:
        allowed = ", ".join(r.value for r in roles)
        raise Forbidden(f"requires role: {allowed}")


def can_access_matter(session: Session, current: CurrentUser, matter: Matter) -> bool:
    """Return True if the caller may see `matter` (ethical walls / conflict screens).

    Other firms never; owners always; an explicit BLOCK entry always denies; a restricted matter needs an
    ALLOW entry or the caller being its responsible lawyer; otherwise open to everyone in the firm.
    """
    if matter.firm_id != current.firm_id:
        return False
    if current.role == Role.OWNER:
        return True
    modes = set(
        session.scalars(
            select(MatterAccess.mode).where(
                MatterAccess.matter_id == matter.id, MatterAccess.user_id == current.id
            )
        )
    )
    if AccessMode.BLOCK in modes:
        return False
    if matter.restricted:
        return AccessMode.ALLOW in modes or matter.responsible_lawyer_id == current.id
    return True


def visible_matters_filter(stmt: Select, current: CurrentUser) -> Select:
    """Apply the same rules as `can_access_matter` to a SELECT over Matter.

    Lets list/search endpoints filter in SQL (EXISTS subqueries on MatterAccess) instead of per row;
    any query returning matters, or rows hanging off matters, must go through this to respect walls.
    """
    stmt = stmt.where(Matter.firm_id == current.firm_id)
    if current.role == Role.OWNER:
        return stmt

    blocked = exists().where(
        MatterAccess.matter_id == Matter.id,
        MatterAccess.user_id == current.id,
        MatterAccess.mode == AccessMode.BLOCK,
    )
    allowed = exists().where(
        MatterAccess.matter_id == Matter.id,
        MatterAccess.user_id == current.id,
        MatterAccess.mode == AccessMode.ALLOW,
    )
    return stmt.where(
        not_(blocked),
        or_(
            Matter.restricted.is_(False),
            and_(Matter.restricted.is_(True), or_(allowed, Matter.responsible_lawyer_id == current.id)),
        ),
    )
