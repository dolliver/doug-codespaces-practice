from datetime import date

import pytest

from app.rules.business_days import (
    add_business_days,
    is_business_day,
    next_business_day,
    subtract_business_days,
)


def test_weekend_is_not_business_day():
    assert not is_business_day(date(2026, 3, 7))


def test_holiday_is_not_business_day():
    assert not is_business_day(date(2026, 12, 25))


def test_holidays_are_per_jurisdiction():
    st_patricks = date(2026, 3, 17)
    assert is_business_day(st_patricks, "US-FED")
    assert not is_business_day(st_patricks, "IE")


def test_next_business_day_skips_weekend():
    assert next_business_day(date(2026, 3, 7)) == date(2026, 3, 9)


def test_add_business_days_skips_us_fed_holidays():
    assert add_business_days(date(2026, 12, 18), 10) == date(2027, 1, 5)


def test_subtract_business_days_skips_holiday():
    # 2 court days before Mon 30 Nov 2026: Fri 27, (Thu 26 Thanksgiving), Wed 25
    assert subtract_business_days(date(2026, 11, 30), 2) == date(2026, 11, 25)


def test_unknown_jurisdiction():
    with pytest.raises(ValueError):
        is_business_day(date(2026, 3, 2), "XX")
