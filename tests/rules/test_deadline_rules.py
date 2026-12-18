from datetime import date

import pytest

from app.rules.deadline_rules import compute_due_date, get_rule, rules_for_event


# Computes ANSWER from Sat 7 Mar 2026: 21 days later is a Saturday, so Mon 30 Mar is expected.
# A calendar-day deadline that lands on a weekend moves to the next business day.
def test_calendar_rule_rolls_forward_past_weekend():
    # 21 days after Sat 7 Mar 2026 is Sat 28 Mar -> Mon 30 Mar
    assert compute_due_date(get_rule("ANSWER"), date(2026, 3, 7), "US-FED") == date(2026, 3, 30)


# Computes the court-day RESPONSE rule (10 court days after) from Fri 18 Dec 2026 (issue #3).
# This is the date stored on a Deadline row; it must skip Christmas, New Year and weekends.
@pytest.mark.parametrize(
    ("jurisdiction", "expected"),
    [("US-FED", date(2027, 1, 5)), ("IE", date(2027, 1, 6))],
)
def test_court_rule_after_trigger_skips_holidays(jurisdiction, expected):
    assert compute_due_date(get_rule("RESPONSE"), date(2026, 12, 18), jurisdiction) == expected


# Computes the Spanish ES-CONTESTACION rule (20 court days after) from Fri 4 Dec 2026 (issue #3).
# Skips 8 Dec, 25 Dec, 1 Jan and 6 Jan as well as weekends, so the stored date is Thu 7 Jan 2027.
def test_es_contestacion_counts_court_days_after_trigger():
    assert compute_due_date(get_rule("ES-CONTESTACION"), date(2026, 12, 4), "ES") == date(2027, 1, 7)


# Expects a ValueError when the ANSWER rule is applied in IE.
# Rules are tied to jurisdictions; a US rule must not be used for an Irish matter.
def test_rule_not_valid_in_jurisdiction():
    with pytest.raises(ValueError):
        compute_due_date(get_rule("ANSWER"), date(2026, 3, 2), "IE")


# Checks a trial in IE triggers exactly the pre-trial brief and witness list rules.
# Guards the mapping from event kind and jurisdiction to rules.
def test_rules_for_trial():
    codes = {r.code for r in rules_for_event("trial", "IE")}
    assert codes == {"PRETRIAL-BRIEF", "WITNESS-LIST"}
