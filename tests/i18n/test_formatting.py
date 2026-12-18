from datetime import date

from app.i18n import t
from app.i18n.formatting import format_date, format_money


# Formats a date for en_US and expects month/day/year.
# Uses 4 March so a day/month swap would show up.
def test_us_date():
    assert format_date(date(2026, 3, 4), "en_US") == "03/04/2026"


# Formats 1234.5 with the default locale and expects $1,234.50.
# Covers the thousands separator and two decimal places.
def test_us_money():
    assert format_money(1234.5) == "$1,234.50"


# Looks up a translated string with a parameter and checks the number is filled in.
# Reminder emails depend on this substitution.
def test_translation_with_params():
    assert t("reminder.subject", number="INV-00007") == "Reminder: invoice INV-00007 is overdue"
