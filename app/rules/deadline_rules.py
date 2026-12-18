"""Deadline rules.

A rule turns a trigger date (service of papers, a hearing date) into a due
date. Rules are keyed by code and belong to one or more jurisdictions.
"""

from dataclasses import dataclass
from datetime import date, timedelta

from app.rules.business_days import (
    add_business_days,
    next_business_day,
    subtract_business_days,
)


@dataclass(frozen=True)
class DeadlineRule:
    """Static definition of a procedural deadline: how many days, how to count, and which way.

    `applies_to_event_kinds` lets calendar events (hearing, trial) auto-generate the rule's deadlines.
    """

    code: str
    title: str
    days: int
    counting: str  # "court" (business days) or "calendar"
    direction: str  # "after" or "before" the trigger
    jurisdictions: tuple[str, ...]
    applies_to_event_kinds: tuple[str, ...] = ()


RULES: dict[str, DeadlineRule] = {
    r.code: r
    for r in [
        DeadlineRule("RESPONSE", "Response to motion", 10, "court", "after", ("US-FED", "IE", "ES")),
        DeadlineRule("ANSWER", "Answer to complaint", 21, "calendar", "after", ("US-FED",)),
        DeadlineRule("IE-APPEARANCE", "Entry of appearance", 8, "calendar", "after", ("IE",)),
        DeadlineRule("ES-CONTESTACION", "Contestación a la demanda", 20, "court", "after", ("ES",)),
        DeadlineRule(
            "PRETRIAL-BRIEF", "Pre-trial brief", 14, "court", "before", ("US-FED", "IE", "ES"), ("hearing", "trial")
        ),
        DeadlineRule(
            "WITNESS-LIST", "Witness list", 30, "calendar", "before", ("US-FED", "IE", "ES"), ("trial",)
        ),
    ]
}


def get_rule(code: str) -> DeadlineRule:
    """Look up a rule by code; raises ValueError (not KeyError) so callers can map it to a 400."""
    try:
        return RULES[code]
    except KeyError as exc:
        raise ValueError(f"unknown deadline rule: {code}") from exc


def rules_for_event(kind: str, jurisdiction: str) -> list[DeadlineRule]:
    """Return the rules a calendar event of `kind` triggers in `jurisdiction` (e.g. trial -> witness list)."""
    return [r for r in RULES.values() if kind in r.applies_to_event_kinds and jurisdiction in r.jurisdictions]


def compute_due_date(rule: DeadlineRule, trigger: date, jurisdiction: str) -> date:
    """Turn a trigger date into the due date for `rule` in `jurisdiction`.

    Court-day rules delegate to business-day arithmetic (affected by issue 03 for "after"); calendar-day
    rules roll forward (after) or back (before) to a court day. Raises ValueError if the rule does not apply.
    """
    if jurisdiction not in rule.jurisdictions:
        raise ValueError(f"rule {rule.code} does not apply in {jurisdiction}")

    if rule.counting == "court":
        if rule.direction == "after":
            return add_business_days(trigger, rule.days, jurisdiction)
        return subtract_business_days(trigger, rule.days, jurisdiction)

    # Calendar days: if the last day is not a business day, roll forward
    # (after) or back (before) to one that is.
    if rule.direction == "after":
        return next_business_day(trigger + timedelta(days=rule.days), jurisdiction)
    due = trigger - timedelta(days=rule.days)
    while not next_business_day(due, jurisdiction) == due:
        due -= timedelta(days=1)
    return due
