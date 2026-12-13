"""`Include` / `Exclude`: JSON lists of condition rows, e.g. `[{"Temperature": 32, "VDD_IO": 3.3}]`.

How a row selects conditions isn't in what we've seen of the runner (Q-23). This module takes the reading the
schema's own example suggests: a row matches a condition when every key in it equals that condition's value for
the `env-preset` column of the same name. `Include` lets an instance run only at conditions some row matches;
`Exclude` stops it at conditions any row matches. An empty or absent list restricts nothing.
"""

from __future__ import annotations

import json
import math

from test_sequence.env_preset import SPLIT_ENABLE, Condition
from test_sequence.issues import Issue

FilterRow = tuple[tuple[str, float | str], ...]


def parse_filter(text: str | None, path: str) -> tuple[tuple[FilterRow, ...], tuple[Issue, ...]]:
    """The rows of an Include / Exclude text, and its problems. Absent or blank text has no rows."""
    if text is None or not text.strip():
        return (), ()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        return (), (Issue("error", path, f"Isn't valid JSON: {e.msg} (character {e.pos + 1})"),)
    if not isinstance(data, list):
        return (), (Issue("error", path, 'Must be a JSON list of rows, e.g. [{"Temperature": 25}]'),)
    rows: list[FilterRow] = []
    issues: list[Issue] = []
    for index, item in enumerate(data):
        if not isinstance(item, dict) or not item:
            issues.append(Issue("error", path, f'Row {index + 1} must be an object such as {{"Temperature": 25}}'))
            continue
        row: list[tuple[str, float | str]] = []
        for key, value in item.items():
            if isinstance(value, bool) or not isinstance(value, (int, float, str)):
                issues.append(Issue("error", path, f"Row {index + 1}: {key} must be a number or text"))
            elif isinstance(value, float) and not math.isfinite(value):
                issues.append(Issue("error", path, f"Row {index + 1}: {key} must be a finite number"))
            else:
                row.append((key, float(value) if not isinstance(value, str) else value))
        rows.append(tuple(row))
    return tuple(rows), tuple(issues)


def matches(row: FilterRow, condition: Condition, columns: tuple[str, ...]) -> bool:
    return all(_value(key, condition, columns) == _wanted(value) for key, value in row)


def runs_at(include: tuple[FilterRow, ...], exclude: tuple[FilterRow, ...], condition: Condition,
            columns: tuple[str, ...]) -> bool:
    if include and not any(matches(r, condition, columns) for r in include):
        return False
    return not any(matches(r, condition, columns) for r in exclude)


def _wanted(value: float | str) -> float | str:
    if isinstance(value, str):
        stripped = value.strip()
        try:
            return float(stripped)
        except ValueError:
            return stripped
    return value


def _value(key: str, condition: Condition, columns: tuple[str, ...]) -> float | str | None:
    if columns and key == columns[0]:
        return condition.temperature_c
    if len(columns) > 1 and key == columns[1]:
        return condition.soak_s / 60.0
    if key == SPLIT_ENABLE:
        return _wanted(condition.split_enable) if condition.split_enable is not None else None
    channel = condition.channel(key)
    return channel.voltage_v if channel is not None else None
