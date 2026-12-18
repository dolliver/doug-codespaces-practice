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


# Looks up a rule by its code in RULES.
# Translates the KeyError into a ValueError with a clear message so callers can report an unknown rule code.
def get_rule(code: str) -> DeadlineRule:
    try:
        return RULES[code]
    except KeyError as exc:
        raise ValueError(f"unknown deadline rule: {code}") from exc


# Lists the rules that auto-apply to a calendar event of the given kind in the given jurisdiction.
# Rules with no applies_to_event_kinds never match here; they are only applied explicitly.
def rules_for_event(kind: str, jurisdiction: str) -> list[DeadlineRule]:
    return [r for r in RULES.values() if kind in r.applies_to_event_kinds and jurisdiction in r.jurisdictions]


# Turns a trigger date into a due date for a rule, rejecting jurisdictions the rule does not cover.
# Court-day rules delegate to the business-day add/subtract helpers; calendar-day rules shift by plain days
# and then roll forward (after) or backward (before) until the result is a business day.
def compute_due_date(rule: DeadlineRule, trigger: date, jurisdiction: str) -> date:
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
