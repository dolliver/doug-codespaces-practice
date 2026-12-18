"""Court holidays per jurisdiction.

Loaded from data in production; a static table is enough for the supported
years here. Keys are jurisdiction codes used on Firm and CalendarEvent.
"""

from datetime import date

COURT_HOLIDAYS: dict[str, set[date]] = {
    "US-FED": {
        date(2026, 1, 1),
        date(2026, 1, 19),
        date(2026, 2, 16),
        date(2026, 5, 25),
        date(2026, 6, 19),
        date(2026, 7, 3),
        date(2026, 9, 7),
        date(2026, 10, 12),
        date(2026, 11, 11),
        date(2026, 11, 26),
        date(2026, 12, 25),
        date(2027, 1, 1),
        date(2027, 1, 18),
        date(2027, 2, 15),
        date(2027, 5, 31),
    },
    "IE": {
        date(2026, 1, 1),
        date(2026, 2, 2),
        date(2026, 3, 17),
        date(2026, 4, 6),
        date(2026, 5, 4),
        date(2026, 6, 1),
        date(2026, 8, 3),
        date(2026, 10, 26),
        date(2026, 12, 25),
        date(2026, 12, 28),
        date(2027, 1, 1),
        date(2027, 2, 1),
        date(2027, 3, 17),
    },
    "ES": {
        date(2026, 1, 1),
        date(2026, 1, 6),
        date(2026, 4, 3),
        date(2026, 5, 1),
        date(2026, 8, 15),
        date(2026, 10, 12),
        date(2026, 11, 1),
        date(2026, 12, 6),
        date(2026, 12, 8),
        date(2026, 12, 25),
        date(2027, 1, 1),
        date(2027, 1, 6),
    },
}


# Returns the set of court holidays for a jurisdiction code from the static COURT_HOLIDAYS table.
# Raises ValueError for unknown codes so an unsupported jurisdiction fails loudly instead of having no holidays.
def holidays_for(jurisdiction: str) -> set[date]:
    try:
        return COURT_HOLIDAYS[jurisdiction]
    except KeyError as exc:
        raise ValueError(f"unsupported jurisdiction: {jurisdiction}") from exc
