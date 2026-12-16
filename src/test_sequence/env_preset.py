"""The `env-preset` table: a CSV text of conditions, read by exactly the runner's rules.

The runner (labate/utils/env_preset.py, `EnvPresetEntry.construct_presets_from_string`) reads it like this, and so
does this module:

- the text is stripped and read as CSV with a header row; each row is one condition, duplicates stay separate;
- the first column is the temperature and the second the soak time in minutes, whatever their headers say;
- a column headed exactly `Split_Enable` sets the row's split enable, kept as text;
- every other column is a channel named by its header (stripped); a cell is `voltage` or `voltage@current`, and an
  empty cell means the row has no value for that channel;
- a row with no channel is an error.

Where the runner keeps voltages and currents as text, this module parses them as numbers and reports a cell that
isn't one. It also reports what the runner passes over silently: cells beyond the header, repeated column names
and `@` given more than once.
"""

from __future__ import annotations

import csv
import math
import re
from dataclasses import dataclass
from io import StringIO

from test_sequence.issues import Issue, Severity

VOLT_CURRENT_DELIM = "@"
SPLIT_ENABLE = "Split_Enable"
_NUMBER = re.compile(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?", re.ASCII)   # 0-9 only, not "²" or "٣"


@dataclass(frozen=True)
class Channel:
    name: str
    voltage_v: float
    current_limit_a: float | None = None   # the runner also uses it as the current range


@dataclass(frozen=True)
class Condition:
    row: int   # 0-based data row of the table
    temperature_c: float
    soak_s: float
    channels: tuple[Channel, ...]
    split_enable: str | None = None

    def channel(self, name: str) -> Channel | None:
        return next((c for c in self.channels if c.name == name), None)


@dataclass(frozen=True)
class EnvTable:
    columns: tuple[str, ...]   # header names, stripped; [0] is the temperature and [1] the soak
    conditions: tuple[Condition, ...]


def number(text: str) -> float | None:
    """A finite decimal number, as the files write them (`3`, `1.8`, `2440e6`), or None."""
    text = text.strip()
    if not _NUMBER.fullmatch(text):
        return None
    value = float(text)
    return value if math.isfinite(value) else None


def parse_env_preset(text: str, path: str = "env-preset", *,
                     require_channel: bool = True) -> tuple[EnvTable, tuple[Issue, ...]]:
    """The table's conditions, and every problem found. Rows with errors are left out of the conditions."""
    issues: list[Issue] = []

    def err(message: str, severity: Severity = "error") -> None:
        issues.append(Issue(severity, path, message))

    rows = list(csv.reader(StringIO(text.strip())))
    rows = [r for r in rows if r]   # the runner's csv.DictReader skips empty lines
    if not rows:
        err("The table is empty: it needs a header line and at least one condition")
        return EnvTable((), ()), tuple(issues)
    header = rows[0]
    columns = tuple(h.strip() for h in header)
    if len(header) < 2:
        err("The header needs a temperature column and a soak time column first")
        return EnvTable(columns, ()), tuple(issues)
    for name in sorted({c for c in columns if columns.count(c) > 1}):
        err(f"Column {name or '(no name)'} appears more than once; the runner uses only the last", "warning")
    for number_, name in enumerate(columns[2:], 3):
        if not name:
            err(f"Column {number_} has no name; a value under it sets a channel with no name", "warning")
    if len(rows) == 1:
        err("The table has no conditions, so nothing runs", "warning")

    conditions: list[Condition] = []
    for index, cells in enumerate(rows[1:]):
        label = f"Row {index + 1} ({','.join(cells)})"
        if len(cells) > len(header):
            err(f"{label} has more cells than the header has columns; the runner ignores the extra ones",
                "warning")
        cell = {header[i]: cells[i] if i < len(cells) else None for i in range(len(header))}   # last one wins
        temperature = _cell_number(cell[header[0]])
        soak = _cell_number(cell[header[1]])
        bad = False
        if temperature is None:
            err(f"{label}: the temperature ({columns[0]}) isn't a number")
            bad = True
        if soak is None:
            err(f"{label}: the soak time ({columns[1]}) isn't a number of minutes")
            bad = True
        channels: dict[str, Channel] = {}
        split: str | None = None
        for field in dict.fromkeys(header[2:]):   # a repeated column once: its last cell, as the runner reads it
            value = cell[field]
            if field == SPLIT_ENABLE:
                split = value
                continue
            if not value:
                continue
            parts = value.split(VOLT_CURRENT_DELIM)
            name = field.strip()
            if len(parts) > 2:
                err(f"{label}: {name} has more than one {VOLT_CURRENT_DELIM}; write voltage or voltage@current")
                bad = True
                continue
            voltage = number(parts[0])
            current = number(parts[1]) if len(parts) > 1 else None
            if voltage is None:
                err(f"{label}: the voltage of {name} isn't a number")
                bad = True
                continue
            if len(parts) > 1 and current is None:
                err(f"{label}: the current limit of {name} isn't a number")
                bad = True
                continue
            channels[name] = Channel(name, voltage, current)
        if not channels and require_channel and not bad:
            err(f"{label} sets no channel; a condition needs at least one voltage")
            bad = True
        if soak is not None and not math.isfinite(soak * 60.0):
            err(f"{label}: the soak time ({columns[1]}) is too large")
            bad = True
        if bad or temperature is None or soak is None:
            continue
        conditions.append(Condition(index, temperature, soak * 60.0, tuple(channels.values()), split))
    return EnvTable(columns, tuple(conditions)), tuple(issues)


def format_env_preset(columns: tuple[str, ...], conditions: tuple[Condition, ...]) -> str:
    """The table text for these conditions, as parse_env_preset reads it back.

    `columns` is the header: the temperature and soak headers, then one name per channel, and `Split_Enable` if the
    conditions carry one. Soak is written in minutes; a channel the condition has no value for is an empty cell, a
    current limit is written as `voltage@current`. Numbers keep every digit, so they read back exactly.
    """
    lines = [",".join(columns)]
    for condition in conditions:
        cells = [format_number(condition.temperature_c), format_number(condition.soak_s / 60.0)]
        for name in columns[2:]:
            if name == SPLIT_ENABLE:
                cells.append(condition.split_enable or "")
                continue
            channel = condition.channel(name)
            if channel is None:
                cells.append("")
            elif channel.current_limit_a is None:
                cells.append(format_number(channel.voltage_v))
            else:
                cells.append(f"{format_number(channel.voltage_v)}{VOLT_CURRENT_DELIM}"
                             f"{format_number(channel.current_limit_a)}")
        lines.append(",".join(cells))
    return "\n".join(lines)


def format_number(value: float) -> str:
    """`25` for a whole number, else every digit Python keeps (`1.6666666666666667`), so it reads back exactly."""
    return str(int(value)) if float(value).is_integer() else repr(float(value))


def _cell_number(text: str | None) -> float | None:
    return None if text is None else number(text)
