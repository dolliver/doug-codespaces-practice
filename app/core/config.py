"""Application settings.

Values come from environment variables with sensible defaults for local
development. Import `settings` rather than reading the environment directly.
"""

import os
from dataclasses import dataclass, field


def _env(name: str, default: str) -> str:
    """Read `LEDGERLY_<name>` from the environment, falling back to a local-dev default.

    Evaluated once at import time (class attribute defaults), so changing the env later has no effect.
    """
    return os.environ.get(f"LEDGERLY_{name}", default)


@dataclass(frozen=True)
class Settings:
    """Process-wide, immutable configuration (DB, billing, paging, jobs, jurisdictions).

    Single source of truth so business constants (tax rate, payment terms, reminder schedule,
    supported jurisdictions) are not scattered across services.
    """

    database_url: str = _env("DATABASE_URL", "sqlite:///./ledgerly.db")
    log_level: str = _env("LOG_LEVEL", "INFO")
    sql_echo: bool = _env("SQL_ECHO", "0") == "1"

    # Billing
    sales_tax_rate: float = float(_env("SALES_TAX_RATE", "0.0825"))
    default_currency: str = _env("DEFAULT_CURRENCY", "USD")
    invoice_number_prefix: str = "INV-"
    default_payment_terms_days: int = 30
    reminder_days_after_due: tuple[int, ...] = (7, 14, 30)

    # API
    default_page_size: int = 20
    max_page_size: int = 100

    # Jobs
    job_max_attempts: int = 3
    job_batch_size: int = 50

    # Deadlines
    default_jurisdiction: str = "US-FED"
    supported_jurisdictions: tuple[str, ...] = field(default=("US-FED", "IE", "ES"))


settings = Settings()
