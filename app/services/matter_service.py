from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.auth import CurrentUser
from app.core.errors import NotFound, ValidationFailed
from app.core.pagination import PageParams, paginate
from app.core.permissions import can_access_matter, require_role, visible_matters_filter
from app.models import Matter, MatterRate
from app.models.matter import AccessMode, MatterStatus
from app.models.user import Role
from app.repositories.billing import TimeEntryRepository
from app.repositories.firms import ClientRepository, UserRepository
from app.repositories.matters import MatterRepository
from app.services import audit_service


def get_matter(session: Session, current: CurrentUser, matter_id: int) -> Matter:
    """Load a matter the current user may see, or raise NotFound."""
    matter = MatterRepository(session, current.firm_id).get(matter_id)
    if matter is None or not can_access_matter(session, current, matter):
        raise NotFound("matter not found")
    return matter


def create_matter(session: Session, current: CurrentUser, data) -> Matter:
    if ClientRepository(session, current.firm_id).get(data.client_id) is None:
        raise NotFound("client not found")
    lawyer_id = data.responsible_lawyer_id
    if lawyer_id is not None and UserRepository(session, current.firm_id).get(lawyer_id) is None:
        raise NotFound("responsible lawyer not found")

    matter = MatterRepository(session, current.firm_id).add(
        Matter(
            client_id=data.client_id,
            title=data.title,
            practice_area=data.practice_area,
            responsible_lawyer_id=lawyer_id,
            restricted=data.restricted,
            opened_on=date.today(),
        )
    )
    audit_service.record(session, current, "matter.created", "matter", matter.id)
    session.commit()
    return matter


def update_matter(session: Session, current: CurrentUser, matter_id: int, data) -> Matter:
    matter = get_matter(session, current, matter_id)
    changes = data.model_dump(exclude_unset=True)

    if changes.get("status") == MatterStatus.CLOSED and matter.status != MatterStatus.CLOSED:
        unbilled = TimeEntryRepository(session, current.firm_id).unbilled_hours(matter.id)
        if unbilled > 0:
            raise ValidationFailed("matter has unbilled time", unbilled_hours=unbilled)
        matter.closed_on = date.today()

    for field, value in changes.items():
        setattr(matter, field, value)
    audit_service.record(session, current, "matter.updated", "matter", matter.id, fields=sorted(changes))
    session.commit()
    return matter


def list_matters(
    session: Session,
    current: CurrentUser,
    params: PageParams,
    status: MatterStatus | None = None,
    client_id: int | None = None,
) -> dict:
    stmt = visible_matters_filter(select(Matter), current)
    if status is not None:
        stmt = stmt.where(Matter.status == status)
    if client_id is not None:
        stmt = stmt.where(Matter.client_id == client_id)
    # Load client and lawyer for the whole page up front instead of one lazy load per row (issue 11).
    stmt = stmt.order_by(Matter.id).options(selectinload(Matter.client), selectinload(Matter.responsible_lawyer))
    page = paginate(session, stmt, params)
    hours = TimeEntryRepository(session, current.firm_id).unbilled_hours_by_matter([m.id for m in page["items"]])
    page["items"] = [matter_summary(m, unbilled_hours=hours.get(m.id, 0.0)) for m in page["items"]]
    return page


def search_matters(session: Session, current: CurrentUser, q: str, limit: int = 20) -> list[dict]:
    """Quick search by matter title or client name (used by the global search box)."""
    from app.models import Client

    pattern = f"%{q.strip()}%"
    stmt = (
        MatterRepository(session, current.firm_id)
        .query()
        .join(Client, Client.id == Matter.client_id)
        .where((Matter.title.ilike(pattern)) | (Client.name.ilike(pattern)))
        .order_by(Matter.opened_on.desc(), Matter.id.desc())
        .limit(limit)
    )
    return [
        {"id": m.id, "title": m.title, "client_name": m.client.name, "status": m.status}
        for m in session.scalars(stmt)
    ]


def matter_summary(
    matter: Matter, time_repo: TimeEntryRepository | None = None, unbilled_hours: float | None = None
) -> dict:
    """List-row view of a matter. Pass unbilled_hours when already computed for a page (avoids a query per row)."""
    if unbilled_hours is None:
        if time_repo is None:
            raise ValueError("matter_summary needs time_repo or unbilled_hours")
        unbilled_hours = time_repo.unbilled_hours(matter.id)
    return {
        "id": matter.id,
        "title": matter.title,
        "status": matter.status,
        "practice_area": matter.practice_area,
        "client_id": matter.client_id,
        "client_name": matter.client.name,
        "responsible_lawyer": matter.responsible_lawyer.name if matter.responsible_lawyer else None,
        "unbilled_hours": unbilled_hours,
        "opened_on": matter.opened_on,
    }


def set_access(session: Session, current: CurrentUser, matter_id: int, user_id: int, mode: AccessMode | None):
    require_role(current, Role.OWNER, Role.LAWYER)
    matter = get_matter(session, current, matter_id)
    if UserRepository(session, current.firm_id).get(user_id) is None:
        raise NotFound("user not found")
    MatterRepository(session, current.firm_id).set_access(matter.id, user_id, mode)
    audit_service.record(
        session, current, "matter.access_changed", "matter", matter.id, user_id=user_id, mode=mode and mode.value
    )
    session.commit()


def set_rate(session: Session, current: CurrentUser, matter_id: int, user_id: int, rate: float) -> MatterRate:
    require_role(current, Role.OWNER, Role.LAWYER)
    matter = get_matter(session, current, matter_id)
    if UserRepository(session, current.firm_id).get(user_id) is None:
        raise NotFound("user not found")
    repo = MatterRepository(session, current.firm_id)
    override = repo.rate_override(matter.id, user_id)
    if override is None:
        override = MatterRate(firm_id=current.firm_id, matter_id=matter.id, user_id=user_id, rate=rate)
        session.add(override)
    else:
        override.rate = rate
    audit_service.record(session, current, "matter.rate_set", "matter", matter.id, user_id=user_id, rate=rate)
    session.commit()
    return override
