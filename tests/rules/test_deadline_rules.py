from datetime import date

import pytest

from app.rules.deadline_rules import compute_due_date, get_rule, rules_for_event


def test_calendar_rule_rolls_forward_past_weekend():
    # 21 days after Sat 7 Mar 2026 is Sat 28 Mar -> Mon 30 Mar
    assert compute_due_date(get_rule("ANSWER"), date(2026, 3, 7), "US-FED") == date(2026, 3, 30)


def test_rule_not_valid_in_jurisdiction():
    with pytest.raises(ValueError):
        compute_due_date(get_rule("ANSWER"), date(2026, 3, 2), "IE")


def test_rules_for_trial():
    codes = {r.code for r in rules_for_event("trial", "IE")}
    assert codes == {"PRETRIAL-BRIEF", "WITNESS-LIST"}
