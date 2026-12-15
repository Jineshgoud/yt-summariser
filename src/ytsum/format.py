"""Small shared helpers for the command line and the web page."""

from __future__ import annotations


def format_duration(seconds: float) -> str:
    """Render seconds as 12m34s, or 1h02m for long videos."""
    total = int(round(float(seconds or 0)))
    if total <= 0:
        return "0s"
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return "%dh%02dm" % (hours, minutes)
    if minutes:
        return "%dm%02ds" % (minutes, secs)
    return "%ds" % secs
