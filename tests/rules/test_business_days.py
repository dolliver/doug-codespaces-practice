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


def test_subtract_business_days_skips_holiday():
    # 2 court days before Mon 30 Nov 2026: Fri 27, (Thu 26 Thanksgiving), Wed 25
    assert subtract_business_days(date(2026, 11, 30), 2) == date(2026, 11, 25)


def test_unknown_jurisdiction():
    with pytest.raises(ValueError):
        is_business_day(date(2026, 3, 2), "XX")


def test_add_business_days_excludes_service_day_and_skips_holidays_us_fed():
    # Issue 03: served Fri 18 Dec 2026, 10 court days. Count Mon 21..Thu 24 (Fri 25 Christmas),
    # Mon 28..Thu 31 (Fri 1 Jan New Year), Mon 4, Tue 5 Jan.
    assert add_business_days(date(2026, 12, 18), 10, "US-FED") == date(2027, 1, 5)


def test_add_business_days_uses_jurisdiction_holidays_ie():
    # IE also closes Mon 28 Dec 2026 (St Stephen's Day substitute), so one day later than US-FED.
    assert add_business_days(date(2026, 12, 18), 10, "IE") == date(2027, 1, 6)


def test_add_business_days_uses_jurisdiction_holidays_es():
    # ES closes 25 Dec and 1 Jan; Reyes (Wed 6 Jan) falls after the 10th day.
    assert add_business_days(date(2026, 12, 18), 10, "ES") == date(2027, 1, 5)


def test_add_business_days_skips_weekend_and_excludes_start_day():
    # Wed 4 Mar 2026 + 5 court days: Thu 5, Fri 6, Mon 9, Tue 10, Wed 11
    assert add_business_days(date(2026, 3, 4), 5) == date(2026, 3, 11)
    # Served Fri 6 Mar: 1 court day is Mon 9 Mar, not Fri 6 or Sat 7.
    assert add_business_days(date(2026, 3, 6), 1) == date(2026, 3, 9)


def test_add_business_days_served_on_weekend_counts_from_next_day():
    # Served Sat 7 Mar 2026: first court day counted is Mon 9 Mar.
    assert add_business_days(date(2026, 3, 7), 1) == date(2026, 3, 9)


def test_add_business_days_unknown_jurisdiction():
    with pytest.raises(ValueError):
        add_business_days(date(2026, 3, 2), 1, "XX")
