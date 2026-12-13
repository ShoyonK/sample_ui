"""`Include` / `Exclude`: lists of condition rows, e.g. `[{"Temperature": 32, "VDD_IO": 3.3}]`.

What the runner does with them (sequence_utils.py, `TestOrder.__should_exclude_test_via_temperature`), and so what
this module does:

- `Exclude` stops an instance at a condition when one of its rows has a `Temperature` equal to the condition's
  temperature. Other keys in a row are ignored, so `{"Temperature": 32, "VDD_IO": 3.3}` excludes every condition
  at 32 °C, whatever VDD_IO is. A row without `Temperature` excludes nothing.
- `Include` isn't applied: the instance runs at every condition.

The runner reads the text as a Python expression; the schema documents it as JSON. This module reads JSON, and
accepts a Python literal with a warning. check.py warns about what the runner ignores.
"""

from __future__ import annotations

import ast
import json
import math

from test_sequence.issues import Issue

TEMPERATURE = "Temperature"

FilterRow = dict[str, object]


def parse_filter(text: str | None, path: str) -> tuple[tuple[FilterRow, ...], tuple[Issue, ...]]:
    """The rows of an Include / Exclude text, and its problems. Absent or blank text has no rows."""
    if text is None or not text.strip():
        return (), ()
    issues: list[Issue] = []
    try:
        data = json.loads(text, parse_constant=_no_constant)
    except _NotFinite as e:
        return (), (Issue("error", path, f"{e} isn't a number the runner can read; write a finite number"),)
    except RecursionError:
        return (), (Issue("error", path, "Is nested too deeply to read"),)
    except json.JSONDecodeError as e:
        try:
            data = ast.literal_eval(text.strip())
        except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError):
            return (), (Issue("error", path, f"Isn't valid JSON: {e.msg} (character {e.pos + 1})"),)
        issues.append(Issue("warning", path, "Isn't JSON, but the runner reads it as Python; write it as JSON"))
    if not isinstance(data, (list, tuple)):
        return (), (*issues, Issue("error", path, 'Must be a list of rows, e.g. [{"Temperature": 25}]'))
    rows: list[FilterRow] = []
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            issues.append(Issue("error", path, f'Row {index + 1} must be an object such as {{"Temperature": 25}}'))
            continue
        rows.append({str(k): v for k, v in item.items()})
    return tuple(rows), tuple(issues)


class _NotFinite(ValueError):
    pass


def _no_constant(name: str) -> object:
    """JSON's NaN and Infinity: the runner reads the text as Python, where they aren't names."""
    raise _NotFinite(name)


def excluded_temperatures(rows: tuple[FilterRow, ...]) -> tuple[object, ...]:
    return tuple(row[TEMPERATURE] for row in rows if TEMPERATURE in row)


def excludes(rows: tuple[FilterRow, ...], temperature_c: float) -> bool:
    """Whether Exclude rows stop an instance at this temperature, as the runner decides it."""
    return any(as_temperature(value) == temperature_c for value in excluded_temperatures(rows))


def as_temperature(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None   # the runner compares a float with it, which a string never equals
    try:
        number = float(value)
    except OverflowError:
        return None   # an integer too large for a float matches no temperature
    return number if math.isfinite(number) else None
