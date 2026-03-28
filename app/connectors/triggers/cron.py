"""Cron trigger helper for scheduled workflow execution."""

from __future__ import annotations

import logging
import re
from typing import Any

logger = logging.getLogger(__name__)

# Shortcut aliases recognised alongside standard 5-field cron expressions.
_SHORTCUTS: dict[str, str] = {
    "@yearly": "0 0 1 1 *",
    "@annually": "0 0 1 1 *",
    "@monthly": "0 0 1 * *",
    "@weekly": "0 0 * * 0",
    "@daily": "0 0 * * *",
    "@midnight": "0 0 * * *",
    "@hourly": "0 * * * *",
}

_FIELD_NAMES = ("minute", "hour", "day", "month", "day_of_week")

# Very permissive regex that accepts standard cron tokens: digits, ranges,
# steps, commas, wildcards, and common names (MON-SUN, JAN-DEC).
_FIELD_RE = re.compile(
    r"^(?:\*|[0-9a-zA-Z]+(?:-[0-9a-zA-Z]+)?)(?:/[0-9]+)?(?:,(?:\*|[0-9a-zA-Z]+(?:-[0-9a-zA-Z]+)?)(?:/[0-9]+)?)*$"
)


def parse_expression(expr: str) -> dict[str, str]:
    """Parse a cron expression into a dict suitable for APScheduler's CronTrigger.

    Supports standard 5-field expressions and shortcut aliases such as
    ``@hourly`` or ``@daily``.

    Returns:
        A dict with keys ``minute``, ``hour``, ``day``, ``month``,
        ``day_of_week`` whose values are the individual cron field strings.

    Raises:
        ValueError: If the expression is not a valid 5-field cron string
            or a recognised shortcut.
    """
    resolved = _SHORTCUTS.get(expr.strip().lower(), expr.strip())
    fields = resolved.split()

    if len(fields) != 5:
        raise ValueError(
            f"Invalid cron expression '{expr}': expected 5 fields, got {len(fields)}"
        )

    result: dict[str, str] = {}
    for name, value in zip(_FIELD_NAMES, fields):
        if not _FIELD_RE.match(value):
            raise ValueError(
                f"Invalid cron field '{value}' for {name} in expression '{expr}'"
            )
        result[name] = value

    return result


def validate(expr: str) -> bool:
    """Return ``True`` if *expr* is a valid cron expression or shortcut."""
    try:
        parse_expression(expr)
        return True
    except ValueError:
        return False
