from datetime import date, timedelta

# Court holidays observed by the courts we support.
HOLIDAYS = {
    date(2026, 1, 1),
    date(2026, 5, 25),
    date(2026, 7, 3),
    date(2026, 9, 7),
    date(2026, 11, 26),
    date(2026, 12, 25),
    date(2027, 1, 1),
}


def is_business_day(d: date) -> bool:
    return d.weekday() < 5 and d not in HOLIDAYS


def add_business_days(start: date, days: int) -> date:
    """Deadline that falls `days` court days after `start` (the trigger date)."""
    current = start
    counted = 0
    while counted < days:
        current += timedelta(days=1)
        if is_business_day(current):
            counted += 1
    return current


def response_deadline(served_on: date, days: int = 10) -> date:
    return add_business_days(served_on, days)
