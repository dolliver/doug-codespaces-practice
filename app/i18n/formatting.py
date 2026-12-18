"""Display formatting for dates and money."""

from datetime import date

# Per-locale display rules. Unknown or missing locales fall back to en_US so
# existing US output stays exactly as it was.
_DATE_FORMATS = {
    "en_US": "%m/%d/%Y",
    "en_IE": "%d/%m/%Y",
    "es_ES": "%d/%m/%Y",
}

# (thousands separator, decimal separator, symbol after the amount?)
_NUMBER_STYLES = {
    "en_US": (",", ".", False),
    "en_IE": (",", ".", False),
    "es_ES": (".", ",", True),
}

_CURRENCY_SYMBOLS = {"USD": "$", "EUR": "€"}


def _rule(table: dict, locale: str | None):
    return table.get(locale or "en_US", table["en_US"])


def format_date(d: date, locale: str = "en_US") -> str:
    # Day-first locales (IE, ES) must not get US month-first dates: 03/04 is ambiguous.
    return d.strftime(_rule(_DATE_FORMATS, locale))


def format_money(amount: float, currency: str = "USD", locale: str = "en_US") -> str:
    # The symbol comes from the currency; separators and symbol position from the locale.
    thousands, decimal, symbol_after = _rule(_NUMBER_STYLES, locale)
    number = f"{amount:,.2f}".replace(",", "\0").replace(".", decimal).replace("\0", thousands)
    symbol = _CURRENCY_SYMBOLS.get(currency or "USD")
    if symbol is None:
        return f"{currency} {number}"
    return f"{number} {symbol}" if symbol_after else f"{symbol}{number}"


def format_hours(hours: float, locale: str = "en_US") -> str:
    return f"{hours:.1f}"
