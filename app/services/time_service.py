"""Time entries: duration rounding to billing units, rate resolution, and edits before billing."""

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
    """Matter-specific override first, then the user's default rate.

    The rate is snapshotted on the entry at log time so later rate changes don't alter past work.
    """
    override = MatterRepository(session, firm_id).rate_override(matter_id, user_id)
    if override is not None:
        return override.rate
    user = UserRepository(session, firm_id).get(user_id)
    if user is None:
        raise NotFound("user not found")
    return user.default_rate


BILLING_INCREMENT_HOURS = 0.1  # firms bill in 6-minute units


def normalise_hours(hours: float) -> float:
    """Validate a duration and convert it to billing units.

    Rejects <= 0 or > 24 h, then rounds to the NEAREST 0.1 h. Short durations (< 0.05 h) become 0.0 and
    .x5 values round half-to-even; engagement letters require rounding up with a one-unit minimum.
    Note: see issue 13.
    """
    if hours <= 0 or hours > MAX_HOURS_PER_ENTRY:
        raise ValidationFailed(f"hours must be between 0 and {MAX_HOURS_PER_ENTRY}")
    units = round(hours / BILLING_INCREMENT_HOURS)
    return round(units * BILLING_INCREMENT_HOURS, 4)


def log_time(session: Session, current: CurrentUser, matter_id: int, data) -> TimeEntry:
    """Log time on a visible matter, for the caller or `data.user_id`; commits.

    Hours are normalised and the rate resolved at log time. No role check on logging for another user
    and no audit event (suspected gaps).
    """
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
    """List the time entries of a matter the caller may access (raises NotFound otherwise)."""
    matter = get_matter(session, current, matter_id)
    return TimeEntryRepository(session, current.firm_id).list(matter_id=matter.id)


def update_time(session: Session, current: CurrentUser, entry_id: int, data) -> TimeEntry:
    """Apply a partial update to an unbilled time entry after firm and matter-access checks; commits.

    Billed entries are immutable (Conflict) so invoices stay consistent. Hours are re-normalised; the rate
    is not re-resolved. No audit event.
    """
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
    """Delete an unbilled time entry in the caller's firm; commits.

    Billed entries -> Conflict. Unlike update_time it does not check matter access (suspected gap) and writes
    no audit event.
    """
    entry = TimeEntryRepository(session, current.firm_id).get(entry_id)
    if entry is None:
        raise NotFound("time entry not found")
    if entry.invoice_id is not None:
        raise Conflict("time entry is already billed")
    session.delete(entry)
    session.commit()
