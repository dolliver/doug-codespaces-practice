from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import NotFound, ValidationFailed
from app.core.permissions import visible_matters_filter
from app.models import CalendarEvent, Deadline, Matter
from app.repositories.calendar import DeadlineRepository
from app.repositories.firms import get_firm
from app.rules.deadline_rules import compute_due_date, get_rule, rules_for_event
from app.services import audit_service
from app.services.matter_service import get_matter


# Stateless calculator: adds `days` business days to the service date for a jurisdiction.
# Converts the rule layer's ValueError into ValidationFailed so the API reports a client error
# rather than a server error. The import is local to the function.
def response_deadline(served_on: date, days: int, jurisdiction: str) -> date:
    """Ad-hoc calculator: `days` court days after service."""
    from app.rules.business_days import add_business_days

    try:
        return add_business_days(served_on, days, jurisdiction)
    except ValueError as exc:
        raise ValidationFailed(str(exc)) from exc


# Creates a manual deadline on an accessible matter by looking up the rule code and computing the
# due date from the trigger date (jurisdiction falls back to the firm's). Rule errors become
# ValidationFailed; the computed due date is stored in the audit details.
def create_deadline(session: Session, current: CurrentUser, matter_id: int, data) -> Deadline:
    matter = get_matter(session, current, matter_id)
    jurisdiction = data.jurisdiction or get_firm(session, current.firm_id).jurisdiction
    try:
        rule = get_rule(data.rule_code)
        due = compute_due_date(rule, data.trigger_date, jurisdiction)
    except ValueError as exc:
        raise ValidationFailed(str(exc)) from exc
    deadline = DeadlineRepository(session, current.firm_id).add(
        Deadline(
            matter_id=matter.id,
            title=data.title or rule.title,
            rule_code=rule.code,
            jurisdiction=jurisdiction,
            trigger_date=data.trigger_date,
            due_on=due,
        )
    )
    audit_service.record(session, current, "deadline.created", "deadline", deadline.id, due_on=due.isoformat())
    session.commit()
    return deadline


# Adds one Deadline per rule that applies to the event's kind and jurisdiction, triggered by
# the event's start date. Only session.add is used (no commit, no audit) because
# calendar_service.create_event owns the surrounding transaction.
def deadlines_for_new_event(session: Session, event: CalendarEvent) -> list[Deadline]:
    """Create the standard deadlines that hang off an event (e.g. a hearing)."""
    created = []
    for rule in rules_for_event(event.kind, event.jurisdiction):
        d = Deadline(
            firm_id=event.firm_id,
            matter_id=event.matter_id,
            event_id=event.id,
            title=f"{rule.title} ({event.title})",
            rule_code=rule.code,
            jurisdiction=event.jurisdiction,
            trigger_date=event.starts_on,
            due_on=compute_due_date(rule, event.starts_on, event.jurisdiction),
        )
        session.add(d)
        created.append(d)
    return created


# Recomputes a deadline's due date from its rule, optionally replacing the trigger date first.
# Mutates the deadline without committing and reports whether due_on changed, so callers can decide
# what to do about moved dates.
def recalculate(session: Session, deadline: Deadline, trigger_date: date | None = None) -> bool:
    """Recompute one deadline. Returns True if the due date changed."""
    if trigger_date is not None:
        deadline.trigger_date = trigger_date
    new_due = compute_due_date(get_rule(deadline.rule_code), deadline.trigger_date, deadline.jurisdiction)
    changed = new_due != deadline.due_on
    deadline.due_on = new_due
    return changed


# Lists the firm's open deadlines due from today through `days` days ahead (default 14), limited
# to matters the user may see (visible_matters_filter), so ethical walls also hide their deadlines.
# Uses date.today() of the server.
def upcoming(session: Session, current: CurrentUser, days: int = 14) -> list[Deadline]:
    today = date.today()
    visible_ids = visible_matters_filter(select(Matter.id), current)
    return DeadlineRepository(session, current.firm_id).open_between(
        today, today + timedelta(days=days), matter_ids=visible_ids
    )


# Marks a deadline as done. Loads it firm-scoped, then calls get_matter purely for the access check
# so users cannot complete deadlines on matters they cannot see; the change is audited and committed.
def complete(session: Session, current: CurrentUser, deadline_id: int) -> Deadline:
    deadline = DeadlineRepository(session, current.firm_id).get(deadline_id)
    if deadline is None:
        raise NotFound("deadline not found")
    get_matter(session, current, deadline.matter_id)
    deadline.status = "done"
    audit_service.record(session, current, "deadline.completed", "deadline", deadline.id)
    session.commit()
    return deadline
