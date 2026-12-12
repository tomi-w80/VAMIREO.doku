"""Rufnummern einheitlich im internationalen Format (E.164) speichern, z. B. +491701234567.

Rufnummern sind Text, niemals Zahlen – führende Nullen und das Pluszeichen bleiben erhalten.
"""

import re

from app.core.config import get_settings

_E164 = re.compile(r"^\+[1-9]\d{6,14}$")
_SEPARATORS = re.compile(r"[\s\-/().]")


class PhoneError(ValueError):
    pass


def normalize(raw: str) -> str:
    """„0170 1234567“, „+49 (170) 123-4567“ oder „0049170…“ → „+491701234567“."""
    value = _SEPARATORS.sub("", raw.strip())
    if value.startswith("00"):
        value = "+" + value[2:]
    elif value.startswith("0"):
        value = "+" + get_settings().default_country_code + value[1:]
    if not _E164.match(value):
        raise PhoneError(
            "Die Rufnummer ist ungültig. Bitte mit Vorwahl angeben, z. B. 0170 1234567 "
            "oder +49 170 1234567."
        )
    return value


def is_valid(raw: str | None) -> bool:
    if not raw:
        return False
    try:
        normalize(raw)
    except PhoneError:
        return False
    return True
