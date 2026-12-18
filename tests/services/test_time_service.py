import pytest

from app.core.errors import ValidationFailed
from app.services.time_service import normalise_hours
from tests.conftest import SAM_LAWYER, US_FIRM, headers


@pytest.mark.parametrize(
    "hours,expected",
    [
        (0.01, 0.1),  # any positive duration bills at least one 6-minute unit
        (0.04, 0.1),  # 2-minute call (issue 13)
        (0.1, 0.1),  # exact unit stays put
        (0.11, 0.2),  # partial unit rounds up
        (0.15, 0.2),  # 9-minute call (issue 13); float 0.15/0.1 is 1.4999...
        (0.25, 0.3),
        (0.3, 0.3),  # float 0.3/0.1 is 3.0000000000000004: must not become 0.4
        (0.7, 0.7),
        (1.0, 1.0),
        (1.5, 1.5),
        (2.5, 2.5),
        (24, 24.0),
    ],
)
def test_normalise_hours_rounds_up_to_6_minute_units(hours, expected):
    assert normalise_hours(hours) == expected


@pytest.mark.parametrize("hours", [0, -0.5, 24.01])
def test_normalise_hours_rejects_out_of_range(hours):
    with pytest.raises(ValidationFailed):
        normalise_hours(hours)


def test_short_call_logged_via_api_is_not_zero(client):
    body = {"user_id": SAM_LAWYER, "worked_on": "2026-03-02", "hours": 0.04}
    r = client.post("/matters/1/time-entries", json=body, headers=headers(US_FIRM))
    assert r.status_code == 201, r.text
    assert r.json()["hours"] == 0.1
