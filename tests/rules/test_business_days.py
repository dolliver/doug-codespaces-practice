from datetime import date

import pytest

from app.rules.business_days import (
    add_business_days,
    is_business_day,
    next_business_day,
    subtract_business_days,
)


# Checks a Saturday is not a business day.
# Court deadlines never count weekends.
def test_weekend_is_not_business_day():
    assert not is_business_day(date(2026, 3, 7))


# Checks Christmas Day (a Friday in 2026) is not a business day.
# Holidays on weekdays must be skipped too.
def test_holiday_is_not_business_day():
    assert not is_business_day(date(2026, 12, 25))


# Checks St Patrick's Day is a working day for US-FED but not for IE.
# Each jurisdiction has its own holiday calendar.
def test_holidays_are_per_jurisdiction():
    st_patricks = date(2026, 3, 17)
    assert is_business_day(st_patricks, "US-FED")
    assert not is_business_day(st_patricks, "IE")


# Checks the next business day from a Saturday is the following Monday.
# Deadlines landing on a non-working day roll forward.
def test_next_business_day_skips_weekend():
    assert next_business_day(date(2026, 3, 7)) == date(2026, 3, 9)


# Counts 2 court days back from Mon 30 Nov 2026 and expects Wed 25 Nov.
# Thanksgiving falls in between, so counting backwards must skip holidays as well as weekends.
def test_subtract_business_days_skips_holiday():
    # 2 court days before Mon 30 Nov 2026: Fri 27, (Thu 26 Thanksgiving), Wed 25
    assert subtract_business_days(date(2026, 11, 30), 2) == date(2026, 11, 25)


# Counts court days forward from a trigger date (issue #3): counting starts the day after the trigger and
# skips weekends and the jurisdiction's holidays, so the due date itself is always a business day.
@pytest.mark.parametrize(
    ("start", "days", "jurisdiction", "expected"),
    [
        # Fri 18 Dec + 10: 21-24 (4), 25 hol, weekend, 28-31 (8), 1 Jan hol, weekend, 4 (9), 5 (10)
        pytest.param(date(2026, 12, 18), 10, "US-FED", date(2027, 1, 5), id="T1-us-christmas-new-year"),
        # Mon 2 Mar + 5, no holidays: Tue 3 .. Fri 6 (4), weekend, Mon 9 (5)
        pytest.param(date(2026, 3, 2), 5, "US-FED", date(2026, 3, 9), id="T2-no-holidays"),
        # Served on Sat 7 Mar + 5: Sun skipped, Mon 9 .. Fri 13
        pytest.param(date(2026, 3, 7), 5, "US-FED", date(2026, 3, 13), id="T3-served-on-saturday"),
        # Thu 24 Dec + 1: 25 hol, weekend, Mon 28
        pytest.param(date(2026, 12, 24), 1, "US-FED", date(2026, 12, 28), id="T4-next-day-holiday"),
        # IE also closes on 28 Dec (St Stephen's Day observed), so 10 court days end on 6 Jan
        pytest.param(date(2026, 12, 18), 10, "IE", date(2027, 1, 6), id="T5-ie-calendar"),
        # ES: 6 Dec is a Sunday, 8 Dec a holiday: Mon 7 (1), Wed 9 .. Fri 11 (4), 14-18 (9), Mon 21 (10)
        pytest.param(date(2026, 12, 4), 10, "ES", date(2026, 12, 21), id="T6-es-calendar"),
    ],
)
def test_add_business_days_counts_court_days_after_trigger(start, days, jurisdiction, expected):
    assert add_business_days(start, days, jurisdiction) == expected


# Expects a ValueError for a jurisdiction code with no calendar.
# Failing loudly is safer than guessing a deadline with the wrong holidays.
def test_unknown_jurisdiction():
    with pytest.raises(ValueError):
        is_business_day(date(2026, 3, 2), "XX")
