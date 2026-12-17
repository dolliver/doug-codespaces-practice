from datetime import date

from app.deadlines import add_business_days, is_business_day, response_deadline


def test_weekend_is_not_business_day():
    assert not is_business_day(date(2026, 3, 7))


def test_holiday_is_not_business_day():
    assert not is_business_day(date(2026, 12, 25))


def test_response_deadline_counts_business_days_after_trigger():
    assert response_deadline(date(2026, 12, 18), 10) == date(2027, 1, 5)


def test_response_deadline_endpoint(client):
    response = client.get(
        "/deadlines/response",
        params={"served_on": "2026-12-18", "days": 10},
    )

    assert response.status_code == 200
    assert response.json() == {
        "served_on": "2026-12-18",
        "days": 10,
        "due_on": "2027-01-05",
    }
