"""Message catalogue. Files live in app/i18n/messages/<lang>.json."""

import json
from functools import lru_cache
from pathlib import Path

MESSAGES_DIR = Path(__file__).parent / "messages"


@lru_cache
def _catalogue() -> dict[str, str]:
    """Load and cache the message catalogue; only `en.json` exists, so every locale gets English."""
    return json.loads((MESSAGES_DIR / "en.json").read_text(encoding="utf-8"))


def t(key: str, locale: str = "en_US", **params) -> str:
    """Translate `key` and fill `{placeholders}` from `params`; unknown keys fall back to the key itself.

    `locale` is accepted for the future but currently ignored (see issue 06 / 08).
    """
    text = _catalogue().get(key, key)
    return text.format(**params) if params else text
