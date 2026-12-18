"""Display formatting for dates and money."""

from datetime import date


def format_date(d: date, locale: str = "en_US") -> str:
    """Format a date for display on invoices and notifications.

    Note: see issue 06: `locale` is ignored and US `MM/DD/YYYY` is always used, which misleads en_IE readers.
    """
    return d.strftime("%m/%d/%Y")


def format_money(amount: float, currency: str = "USD", locale: str = "en_US") -> str:
    """Format an amount for display with thousands separators and 2 decimals.

    Note: see issue 06: `currency` and `locale` are ignored and a `$` sign is always used, even for EUR.
    """
    return f"${amount:,.2f}"


def format_hours(hours: float, locale: str = "en_US") -> str:
    """Format billed hours with one decimal (e.g. time-entry lines); `locale` is currently ignored."""
    return f"{hours:.1f}"
