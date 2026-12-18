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
    """Ad-hoc calculator: `days` court days after service."""
    from app.rules.business_days import add_business_days

    try:
        return add_business_days(served_on, days, jurisdiction)
    except ValueError as exc:
        raise ValidationFailed(str(exc)) from exc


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


def recalculate(session: Session, deadline: Deadline, trigger_date: date | None = None) -> bool:
    """Recompute one deadline. Returns True if the due date changed."""
    if trigger_date is not None:
        deadline.trigger_date = trigger_date
    new_due = compute_due_date(get_rule(deadline.rule_code), deadline.trigger_date, deadline.jurisdiction)
    changed = new_due != deadline.due_on
    deadline.due_on = new_due
    return changed


def recalculate_for_event(session: Session, current: CurrentUser, event: CalendarEvent) -> list[Deadline]:
    """Move the open deadlines derived from an event to its current date.

    Completed deadlines are history and stay as they are. The caller commits.
    Returns the deadlines whose trigger date or due date changed.
    """
    changed = []
    for deadline in DeadlineRepository(session, current.firm_id).for_event(event.id):
        if deadline.status != "open":
            continue
        old_due, old_trigger = deadline.due_on, deadline.trigger_date
        recalculate(session, deadline, event.starts_on)
        if deadline.due_on != old_due or deadline.trigger_date != old_trigger:
            audit_service.record(
                session,
                current,
                "deadline.recalculated",
                "deadline",
                deadline.id,
                event_id=event.id,
                old_trigger_date=old_trigger.isoformat(),
                new_trigger_date=deadline.trigger_date.isoformat(),
                old_due_on=old_due.isoformat(),
                new_due_on=deadline.due_on.isoformat(),
            )
            changed.append(deadline)
    return changed


def upcoming(session: Session, current: CurrentUser, days: int = 14) -> list[Deadline]:
    today = date.today()
    return DeadlineRepository(session, current.firm_id).open_between(today, today + timedelta(days=days))


def complete(session: Session, current: CurrentUser, deadline_id: int) -> Deadline:
    deadline = DeadlineRepository(session, current.firm_id).get(deadline_id)
    if deadline is None:
        raise NotFound("deadline not found")
    get_matter(session, current, deadline.matter_id)
    deadline.status = "done"
    audit_service.record(session, current, "deadline.completed", "deadline", deadline.id)
    session.commit()
    return deadline
