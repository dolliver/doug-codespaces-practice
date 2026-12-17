from datetime import date

from app.deadlines import add_business_days, is_business_day


def test_weekend_is_not_business_day():
    assert not is_business_day(date(2026, 3, 7))


def test_holiday_is_not_business_day():
    assert not is_business_day(date(2026, 12, 25))
