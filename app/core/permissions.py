"""Authorisation helpers shared by services."""

from sqlalchemy import Select, and_, exists, not_, or_, select
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import Forbidden
from app.models import Matter, MatterAccess
from app.models.matter import AccessMode
from app.models.user import Role


# Raises Forbidden unless the current user's role is one of the given roles.
# The error message lists the accepted roles so API clients can see what was required.
def require_role(current: CurrentUser, *roles: Role) -> None:
    if current.role not in roles:
        allowed = ", ".join(r.value for r in roles)
        raise Forbidden(f"requires role: {allowed}")


# Decides whether a user may see a single matter: same firm only, owners always, an explicit BLOCK always denies,
# and restricted matters need an ALLOW entry or being the responsible lawyer. Unrestricted matters are open.
# Used when one matter is already loaded; visible_matters_filter is the query-level counterpart.
def can_access_matter(session: Session, current: CurrentUser, matter: Matter) -> bool:
    """Owners see everything. Others are subject to the matter's access list."""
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


# Narrows a SELECT over Matter to the rows the user may see, mirroring can_access_matter in SQL.
# Doing it with EXISTS subqueries keeps filtering in the database so list endpoints paginate correctly.
def visible_matters_filter(stmt: Select, current: CurrentUser) -> Select:
    """Apply the same rules as `can_access_matter` to a SELECT over Matter."""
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
