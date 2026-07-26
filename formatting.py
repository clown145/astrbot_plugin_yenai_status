from __future__ import annotations

from datetime import datetime


def format_bytes(value: float, decimals: int = 2) -> str:
    size = max(0.0, float(value))
    units = ("B", "KB", "MB", "GB", "TB", "PB")
    unit = units[0]
    for unit in units:
        if size < 1024 or unit == units[-1]:
            break
        size /= 1024
    return f"{size:.{decimals}f} {unit}"


def split_bytes(value: float, decimals: int = 2) -> dict[str, str]:
    text = format_bytes(value, decimals)
    size, suffix = text.split(" ", 1)
    return {"size": size, "suffix": f" {suffix}"}


def format_duration(seconds: float | None) -> str | None:
    if seconds is None:
        return None
    total = max(0, int(seconds))
    days, remain = divmod(total, 86400)
    hours, remain = divmod(remain, 3600)
    minutes, secs = divmod(remain, 60)
    if days:
        return f"{days}天 {hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def duration_since(value: str | None) -> str | None:
    if not value:
        return None
    try:
        started = datetime.fromisoformat(value)
        now = datetime.now(tz=started.tzinfo)
        return format_duration((now - started).total_seconds())
    except (TypeError, ValueError):
        return None


def usage_color(percent: float) -> str:
    if percent >= 90:
        return "var(--high-color)"
    if percent >= 80:
        return "var(--medium-color)"
    return "var(--low-color)"
