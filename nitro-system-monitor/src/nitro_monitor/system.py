from __future__ import annotations

import ctypes
import os
from datetime import datetime, timezone


def is_windows() -> bool:
    return os.name == "nt"


def is_admin() -> bool:
    if not is_windows():
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def format_bytes(value: int | float | None) -> str:
    if value is None or value < 0:
        return "Non disponible"
    amount = float(value)
    units = ("o", "Ko", "Mo", "Go", "To")
    unit = units[0]
    for candidate in units:
        unit = candidate
        if amount < 1024 or candidate == units[-1]:
            break
        amount /= 1024
    if unit == "o":
        return f"{amount:.0f} {unit}"
    return f"{amount:.2f} {unit}"


def format_percent(value: float | None) -> str:
    if value is None:
        return "Non disponible"
    return f"{value:.1f} %"


def format_datetime(value: datetime | None) -> str:
    if value is None:
        return "—"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone().strftime("%d/%m/%Y %H:%M:%S")
