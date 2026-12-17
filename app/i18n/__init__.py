"""Message catalogue. Files live in app/i18n/messages/<lang>.json."""

import json
from functools import lru_cache
from pathlib import Path

MESSAGES_DIR = Path(__file__).parent / "messages"


@lru_cache
def _catalogue() -> dict[str, str]:
    return json.loads((MESSAGES_DIR / "en.json").read_text(encoding="utf-8"))


def t(key: str, locale: str = "en_US", **params) -> str:
    text = _catalogue().get(key, key)
    return text.format(**params) if params else text
