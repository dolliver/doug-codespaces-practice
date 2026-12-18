"""Business-day arithmetic for court deadlines."""

from datetime import date, timedelta

from app.rules.holidays import holidays_for


def is_business_day(d: date, jurisdiction: str = "US-FED") -> bool:
    """Return True if `d` is a weekday and not a court holiday in `jurisdiction`.

    Raises ValueError for an unsupported jurisdiction (via holidays_for).
    """
    return d.weekday() < 5 and d not in holidays_for(jurisdiction)


def next_business_day(d: date, jurisdiction: str = "US-FED") -> date:
    """`d` itself if it is a business day, otherwise the next one.

    Used to roll a calendar-day deadline that lands on a weekend/holiday forward to the next court day.
    """
    while not is_business_day(d, jurisdiction):
        d += timedelta(days=1)
    return d


def add_business_days(start: date, days: int, jurisdiction: str = "US-FED") -> date:
    """The date `days` court days after `start` (the trigger date).

    Intent: the trigger day is not counted and weekends and court holidays are skipped.
    Note: see issue 03: the count starts on `start` itself (it is counted when it is a weekday) and the day
    after the last counted day is returned; only weekends are skipped while counting, and `jurisdiction` and
    holidays are never consulted. The result can therefore be a Saturday (Fri + 1), a holiday (Fri 18 Dec
    2026 + 10 gives 1 Jan 2027), earlier than the rule intends, or later when `start` is on a weekend
    (Sat + 1 gives Tuesday).
    """
    current = start
    counted = 0
    while counted < days:
        if current.weekday() < 5:
            counted += 1
        current += timedelta(days=1)
    return current


def subtract_business_days(end: date, days: int, jurisdiction: str = "US-FED") -> date:
    """The date `days` court days before `end`.

    Steps back from the day before `end`, counting only business days in `jurisdiction`, so the result
    is itself a court day (used for "before hearing/trial" deadlines).
    """
    current = end
    counted = 0
    while counted < days:
        current -= timedelta(days=1)
        if is_business_day(current, jurisdiction):
            counted += 1
    return current
