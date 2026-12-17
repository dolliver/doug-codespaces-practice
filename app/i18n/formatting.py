"""Display formatting for dates and money."""

from datetime import date

DATE_FORMATS = {
    "en_US": "%m/%d/%Y",
    "en_IE": "%d/%m/%Y",
}

CURRENCY_SYMBOLS = {
    "USD": "$",
    "EUR": "€",
}


def format_date(d: date, locale: str = "en_US") -> str:
    return d.strftime(DATE_FORMATS.get(locale, DATE_FORMATS["en_US"]))


def format_money(amount: float, currency: str = "USD", locale: str = "en_US") -> str:
    symbol = CURRENCY_SYMBOLS.get(currency, currency)
    return f"{symbol}{amount:,.2f}"


def format_hours(hours: float, locale: str = "en_US") -> str:
    return f"{hours:.1f}"
