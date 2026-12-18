from datetime import date

import pytest

from app.rules.business_days import is_business_day, next_business_day, subtract_business_days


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


# Expects a ValueError for a jurisdiction code with no calendar.
# Failing loudly is safer than guessing a deadline with the wrong holidays.
def test_unknown_jurisdiction():
    with pytest.raises(ValueError):
        is_business_day(date(2026, 3, 2), "XX")
