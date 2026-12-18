"""Court deadlines: rule-based due dates, completion and the upcoming-deadlines view."""

from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.core.auth import CurrentUser
from app.core.errors import NotFound, ValidationFailed
from app.models import CalendarEvent, Deadline
from app.repositories.calendar import DeadlineRepository
from app.repositories.firms import get_firm
from app.rules.deadline_rules import compute_due_date, get_rule, rules_for_event
from app.services import audit_service
from app.services.matter_service import get_matter


def response_deadline(served_on: date, days: int, jurisdiction: str) -> date:
    """Ad-hoc calculator: `days` court days after service.

    Backs the GET /deadlines/response helper; nothing is stored. Bad jurisdiction -> ValidationFailed.
    """
    from app.rules.business_days import add_business_days

    try:
        return add_business_days(served_on, days, jurisdiction)
    except ValueError as exc:
        raise ValidationFailed(str(exc)) from exc


def create_deadline(session: Session, current: CurrentUser, matter_id: int, data) -> Deadline:
    """Create a manual deadline from a rule code and trigger date on a visible matter; commits.

    Due date comes from the deadline rules for the jurisdiction (defaults to the firm's). Writes a
    `deadline.created` audit event. Raises NotFound (matter) or ValidationFailed (unknown rule/jurisdiction).
    """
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


def deadlines_for_new_event(session: Session, event: CalendarEvent) -> list[Deadline]:
    """Create the standard deadlines that hang off an event (e.g. a hearing).

    Adds them to the session without committing or auditing; create_event owns the transaction.
    """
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


def recalculate(session: Session, deadline: Deadline, trigger_date: date | None = None) -> bool:
    """Recompute one deadline. Returns True if the due date changed.

    Optionally moves the trigger date first. Does not commit or audit; no service caller in this module.
    """
    if trigger_date is not None:
        deadline.trigger_date = trigger_date
    new_due = compute_due_date(get_rule(deadline.rule_code), deadline.trigger_date, deadline.jurisdiction)
    changed = new_due != deadline.due_on
    deadline.due_on = new_due
    return changed


def upcoming(session: Session, current: CurrentUser, days: int = 14) -> list[Deadline]:
    """List the firm's open deadlines due from today up to `days` ahead (dashboard view).

    Uses server-local `date.today()`, not the firm's timezone. No matter-access filter is applied here,
    so restricted matters' deadlines are included (suspected gap).
    """
    today = date.today()
    return DeadlineRepository(session, current.firm_id).open_between(today, today + timedelta(days=days))


def complete(session: Session, current: CurrentUser, deadline_id: int) -> Deadline:
    """Mark a deadline done after firm and matter-access checks; writes `deadline.completed`; commits.

    Raises NotFound if the deadline is missing, in another firm, or on a matter the caller can't see.
    """
    deadline = DeadlineRepository(session, current.firm_id).get(deadline_id)
    if deadline is None:
        raise NotFound("deadline not found")
    get_matter(session, current, deadline.matter_id)
    deadline.status = "done"
    audit_service.record(session, current, "deadline.completed", "deadline", deadline.id)
    session.commit()
    return deadline
