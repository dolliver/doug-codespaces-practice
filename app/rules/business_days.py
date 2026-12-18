"""Business-day arithmetic for court deadlines."""

from datetime import date, timedelta

from app.rules.holidays import holidays_for


def is_business_day(d: date, jurisdiction: str = "US-FED") -> bool:
    return d.weekday() < 5 and d not in holidays_for(jurisdiction)


def next_business_day(d: date, jurisdiction: str = "US-FED") -> date:
    """`d` itself if it is a business day, otherwise the next one."""
    while not is_business_day(d, jurisdiction):
        d += timedelta(days=1)
    return d


def add_business_days(start: date, days: int, jurisdiction: str = "US-FED") -> date:
    """The date `days` court days after `start` (the trigger date).

    The trigger day itself is not counted; counting starts the next day and
    skips weekends and the jurisdiction's court holidays (mirrors
    `subtract_business_days`).
    """
    current = start
    counted = 0
    while counted < days:
        current += timedelta(days=1)
        if is_business_day(current, jurisdiction):
            counted += 1
    return current


def subtract_business_days(end: date, days: int, jurisdiction: str = "US-FED") -> date:
    """The date `days` court days before `end`."""
    current = end
    counted = 0
    while counted < days:
        current -= timedelta(days=1)
        if is_business_day(current, jurisdiction):
            counted += 1
    return current
