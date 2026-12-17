"""Display formatting for dates and money."""

from datetime import date


def format_date(d: date, locale: str = "en_US") -> str:
    return d.strftime("%m/%d/%Y")


def format_money(amount: float, currency: str = "USD", locale: str = "en_US") -> str:
    return f"${amount:,.2f}"


def format_hours(hours: float, locale: str = "en_US") -> str:
    return f"{hours:.1f}"
