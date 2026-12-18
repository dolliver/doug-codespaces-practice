from datetime import date

import pytest

from app.rules.deadline_rules import compute_due_date, get_rule, rules_for_event


# Computes ANSWER from Sat 7 Mar 2026: 21 days later is a Saturday, so Mon 30 Mar is expected.
# A calendar-day deadline that lands on a weekend moves to the next business day.
def test_calendar_rule_rolls_forward_past_weekend():
    # 21 days after Sat 7 Mar 2026 is Sat 28 Mar -> Mon 30 Mar
    assert compute_due_date(get_rule("ANSWER"), date(2026, 3, 7), "US-FED") == date(2026, 3, 30)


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
