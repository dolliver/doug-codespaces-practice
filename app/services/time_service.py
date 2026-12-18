from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import Conflict, NotFound, ValidationFailed
from app.models import TimeEntry
from app.repositories.billing import TimeEntryRepository
from app.repositories.firms import UserRepository
from app.repositories.matters import MatterRepository
from app.services.matter_service import get_matter

MAX_HOURS_PER_ENTRY = 24


# Picks the hourly rate for a user on a matter: the matter-specific override wins, otherwise the
# user's default rate. Raises NotFound if the user is not in the firm.
def resolve_rate(session: Session, firm_id: int, matter_id: int, user_id: int) -> float:
    """Matter-specific override first, then the user's default rate."""
    override = MatterRepository(session, firm_id).rate_override(matter_id, user_id)
    if override is not None:
        return override.rate
    user = UserRepository(session, firm_id).get(user_id)
    if user is None:
        raise NotFound("user not found")
    return user.default_rate


BILLING_INCREMENT_HOURS = 0.1  # firms bill in 6-minute units


# Rejects durations that are not in (0, MAX_HOURS_PER_ENTRY] and rounds the rest to the nearest
# 0.1h billing unit using round(). The final round(..., 4) removes float noise from multiplying
# units back into hours.
def normalise_hours(hours: float) -> float:
    """Validate a duration and convert it to billing units."""
    if hours <= 0 or hours > MAX_HOURS_PER_ENTRY:
        raise ValidationFailed(f"hours must be between 0 and {MAX_HOURS_PER_ENTRY}")
    units = round(hours / BILLING_INCREMENT_HOURS)
    return round(units * BILLING_INCREMENT_HOURS, 4)


# Logs a time entry on an accessible matter, for data.user_id or else the current user.
# Hours are normalised to billing units and the rate is resolved and stored on the entry now, so
# later rate changes do not alter already logged time.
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


# Lists a matter's time entries; get_matter runs first to enforce the matter access check.
# Returns every entry for the matter, billed or not, scoped to the current firm.
def list_time(session: Session, current: CurrentUser, matter_id: int) -> list[TimeEntry]:
    matter = get_matter(session, current, matter_id)
    return TimeEntryRepository(session, current.firm_id).list(matter_id=matter.id)


# Partially updates a time entry after the matter access check. Entries already attached to an
# invoice are locked (Conflict); changed hours are re-normalised, but the stored rate is not
# re-resolved.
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


# Hard-deletes a firm-scoped time entry unless it is already billed (Conflict).
# Note there is no get_matter access check on this path, unlike update_time.
def delete_time(session: Session, current: CurrentUser, entry_id: int) -> None:
    entry = TimeEntryRepository(session, current.firm_id).get(entry_id)
    if entry is None:
        raise NotFound("time entry not found")
    if entry.invoice_id is not None:
        raise Conflict("time entry is already billed")
    session.delete(entry)
    session.commit()
