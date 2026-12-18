from decimal import ROUND_CEILING, Decimal

from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.models import TimeEntry
from app.repositories.billing import TimeEntryRepository
from app.repositories.firms import UserRepository
from app.repositories.matters import MatterRepository
from app.services.matter_service import get_matter

MAX_HOURS_PER_ENTRY = 24


def resolve_rate(session: Session, firm_id: int, matter_id: int, user_id: int) -> float:
    """Matter-specific override first, then the user's default rate."""
    override = MatterRepository(session, firm_id).rate_override(matter_id, user_id)
    if override is not None:
        return override.rate
    user = UserRepository(session, firm_id).get(user_id)
    if user is None:
        raise NotFound("user not found")
    return user.default_rate


BILLING_INCREMENT_HOURS = Decimal("0.1")  # firms bill in 6-minute units


def normalise_hours(hours: float) -> float:
    """Validate a duration and round it UP to whole billing units.

    Engagement letters bill in 6-minute units, rounded up, minimum one unit,
    so any positive duration bills at least 0.1 h (issue 13). Decimal(str())
    avoids float error such as 0.15 / 0.1 == 1.4999...; round(hours, 6) first
    drops float noise such as 0.1 + 0.2 == 0.30000000000000004, which would
    otherwise bill an extra unit.
    """
    if hours <= 0 or hours > MAX_HOURS_PER_ENTRY:
        raise ValidationFailed(f"hours must be between 0 and {MAX_HOURS_PER_ENTRY}")
    units = Decimal(str(round(hours, 6))).quantize(BILLING_INCREMENT_HOURS, rounding=ROUND_CEILING)
    return float(max(units, BILLING_INCREMENT_HOURS))


def log_time(session: Session, current: CurrentUser, matter_id: int, data) -> TimeEntry:
    matter = get_matter(session, current, matter_id)
    user_id = data.user_id or current.id
    hours = normalise_hours(data.hours)
    entry = TimeEntryRepository(session, current.firm_id).add(
        TimeEntry(
            matter_id=matter.id,
            user_id=user_id,
            worked_on=data.worked_on,
            hours=hours,
            rate=resolve_rate(session, current.firm_id, matter.id, user_id),
            billable=data.billable,
            description=data.description,
        )
    )
    session.commit()
    return entry


def list_time(session: Session, current: CurrentUser, matter_id: int) -> list[TimeEntry]:
    matter = get_matter(session, current, matter_id)
    return TimeEntryRepository(session, current.firm_id).list(matter_id=matter.id)


def update_time(session: Session, current: CurrentUser, entry_id: int, data) -> TimeEntry:
    entry = TimeEntryRepository(session, current.firm_id).get(entry_id)
    if entry is None:
        raise NotFound("time entry not found")
    get_matter(session, current, entry.matter_id)
    if entry.invoice_id is not None:
        raise Conflict("time entry is already billed")
    changes = data.model_dump(exclude_unset=True)
    if "hours" in changes:
        changes["hours"] = normalise_hours(changes["hours"])
    for field, value in changes.items():
        setattr(entry, field, value)
    session.commit()
    return entry


def delete_time(session: Session, current: CurrentUser, entry_id: int) -> None:
    entry = TimeEntryRepository(session, current.firm_id).get(entry_id)
    if entry is None:
        raise NotFound("time entry not found")
    if entry.invoice_id is not None:
        raise Conflict("time entry is already billed")
    session.delete(entry)
    session.commit()
