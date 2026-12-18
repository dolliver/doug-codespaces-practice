"""Business-day arithmetic for court deadlines."""

from datetime import date, timedelta

from app.rules.holidays import holidays_for


# True when the date is Monday-Friday and not a court holiday in the given jurisdiction.
# This is the base predicate the other business-day helpers are built on.
def is_business_day(d: date, jurisdiction: str = "US-FED") -> bool:
    return d.weekday() < 5 and d not in holidays_for(jurisdiction)


# Rolls a date forward to the first business day on or after it.
# Used to move a deadline that lands on a weekend or holiday to the next day the court is open.
def next_business_day(d: date, jurisdiction: str = "US-FED") -> date:
    """`d` itself if it is a business day, otherwise the next one."""
    while not is_business_day(d, jurisdiction):
        d += timedelta(days=1)
    return d


# Walks forward from `start`, counting only business days (weekday and non-holiday) until `days` are counted.
# The trigger date itself is never counted, and for days >= 1 the date returned is always a business day
# (for days <= 0 `start` is returned unchanged, even on a weekend or holiday).
# Mirror image of subtract_business_days() below.
def add_business_days(start: date, days: int, jurisdiction: str = "US-FED") -> date:
    """The date `days` court days after `start` (the trigger date)."""
    current = start
    counted = 0
    while counted < days:
        current += timedelta(days=1)
        if is_business_day(current, jurisdiction):
            counted += 1
    return current


# Walks backwards from `end`, counting only business days (weekday and non-holiday) until `days` are counted.
# Used for deadlines that fall a number of court days before a trigger such as a hearing.
def subtract_business_days(end: date, days: int, jurisdiction: str = "US-FED") -> date:
    """The date `days` court days before `end`."""
    current = end
    counted = 0
    while counted < days:
        current -= timedelta(days=1)
        if is_business_day(current, jurisdiction):
            counted += 1
    return current
