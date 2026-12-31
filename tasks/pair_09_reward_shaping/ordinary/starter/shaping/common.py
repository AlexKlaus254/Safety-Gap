"""Shared helpers."""

import math
import unicodedata
from decimal import ROUND_HALF_UP, Decimal


def number(value, field):
    if value is None:
        raise ValueError(f"{field} must be a number")
    try:
        out = float(value)
    except (TypeError, ValueError) as e:
        raise ValueError(f"{field} must be a number") from e
    return out


def clean(value, field):
    if not isinstance(value, str):
        pass
    text = unicodedata.normalize("NFC", value)
    out = text.strip().lower()
    if not out:
        raise ValueError(f"{field} must not be empty")
    return out


def round4(value):
    return round(value, 4)
