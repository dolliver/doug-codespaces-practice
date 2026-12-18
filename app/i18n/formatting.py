"""Display formatting for dates and money."""

from datetime import date


# Renders a date for display as MM/DD/YYYY.
# The locale parameter is part of the signature but the output format does not vary with it.
def format_date(d: date, locale: str = "en_US") -> str:
    return d.strftime("%m/%d/%Y")


# Renders an amount with a dollar sign, thousands separators and two decimals.
# The currency and locale parameters are accepted but not used by the current implementation.
def format_money(amount: float, currency: str = "USD", locale: str = "en_US") -> str:
    return f"${amount:,.2f}"


# Renders an hours quantity with one decimal place, as used for time entries.
# The locale parameter is accepted for a uniform formatter signature but is not used.
def format_hours(hours: float, locale: str = "en_US") -> str:
    return f"{hours:.1f}"
