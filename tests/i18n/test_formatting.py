from datetime import date

from app.i18n import t
from app.i18n.formatting import format_date, format_money


def test_us_date():
    assert format_date(date(2026, 3, 4), "en_US") == "03/04/2026"


def test_us_money():
    assert format_money(1234.5) == "$1,234.50"


def test_translation_with_params():
    assert t("reminder.subject", number="INV-00007") == "Reminder: invoice INV-00007 is overdue"


def test_ie_date_is_day_first():
    assert format_date(date(2026, 3, 4), "en_IE") == "04/03/2026"


def test_es_date_is_day_first():
    assert format_date(date(2026, 3, 4), "es_ES") == "04/03/2026"


def test_ie_money_uses_euro_symbol():
    assert format_money(1234.5, "EUR", "en_IE") == "€1,234.50"


def test_es_money_uses_spanish_separators():
    assert format_money(1234.5, "EUR", "es_ES") == "1.234,50 €"


def test_symbol_follows_currency_not_locale():
    assert format_money(1234.5, "USD", "en_IE") == "$1,234.50"
    assert format_money(1234.5, "EUR", "en_US") == "€1,234.50"


def test_us_output_unchanged():
    assert format_money(1234.5, "USD", "en_US") == "$1,234.50"
    assert format_money(-0.5, "USD", "en_US") == "$-0.50"


def test_unknown_locale_and_currency_fall_back():
    assert format_date(date(2026, 3, 4), "fr_FR") == "03/04/2026"
    assert format_date(date(2026, 3, 4), None) == "03/04/2026"
    assert format_money(1234.5, "GBP", "en_IE") == "GBP 1,234.50"
