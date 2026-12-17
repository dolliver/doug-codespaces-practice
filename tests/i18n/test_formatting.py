from datetime import date

from app.i18n import t
from app.i18n.formatting import format_date, format_money


def test_us_date():
    assert format_date(date(2026, 3, 4), "en_US") == "03/04/2026"


def test_us_money():
    assert format_money(1234.5) == "$1,234.50"


def test_irish_date():
    assert format_date(date(2026, 3, 4), "en_IE") == "04/03/2026"


def test_irish_euro_money():
    assert format_money(1234.5, "EUR", "en_IE") == "€1,234.50"


def test_translation_with_params():
    assert t("reminder.subject", number="INV-00007") == "Reminder: invoice INV-00007 is overdue"
