"""Message catalogue. Files live in app/i18n/messages/<lang>.json."""

import json
from functools import lru_cache
from pathlib import Path

MESSAGES_DIR = Path(__file__).parent / "messages"


# Loads and parses the message catalogue from messages/en.json.
# Cached with lru_cache so the file is read from disk only once per process.
@lru_cache
def _catalogue() -> dict[str, str]:
    return json.loads((MESSAGES_DIR / "en.json").read_text(encoding="utf-8"))


# Looks up a message by key and interpolates the given params with str.format.
# Unknown keys fall back to the key itself; the locale argument is accepted but the English catalogue is used.
def t(key: str, locale: str = "en_US", **params) -> str:
    text = _catalogue().get(key, key)
    return text.format(**params) if params else text
