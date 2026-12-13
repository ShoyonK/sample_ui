"""A `prop` value parsed into the type its .NET type name gives.

Instance files name each prop's type as .NET does (`System.Double`, ``System.Collections.Generic.List`1[System.Double]``).
This is the one place that turns their text into values. A type name not listed here is kept as text and
reported as a warning, never guessed.
"""

from __future__ import annotations

from dataclasses import dataclass

from test_sequence.env_preset import number

DOUBLE = "System.Double"
INT32 = "System.Int32"
BOOLEAN = "System.Boolean"
STRING = "System.String"
LIST_OF_DOUBLE = "System.Collections.Generic.List`1[System.Double]"
KNOWN_TYPES = (DOUBLE, INT32, BOOLEAN, STRING, LIST_OF_DOUBLE)

_INT32 = (-2**31, 2**31 - 1)

Value = float | int | bool | str | list[float]


@dataclass(frozen=True)
class Parsed:
    value: Value
    error: str | None = None   # why the text isn't a value of its type
    known: bool = True         # False: the type name isn't one the library knows; value is the text


def parse_value(type_name: str, text: str) -> Parsed:
    if type_name == STRING:
        return Parsed(text)
    if type_name == DOUBLE:
        value = number(text)
        return Parsed(text, f"{text!r} isn't a number") if value is None else Parsed(value)
    if type_name == INT32:
        stripped = text.strip()
        digits = stripped[1:] if stripped[:1] in "+-" else stripped
        if not (digits.isascii() and digits.isdigit()):   # 0-9 only: "²" is a digit to Python but not to int()
            return Parsed(text, f"{text!r} isn't a whole number")
        value = int(stripped)
        if not _INT32[0] <= value <= _INT32[1]:
            return Parsed(text, f"{text!r} is out of range for {INT32}")
        return Parsed(value)
    if type_name == BOOLEAN:
        lowered = text.strip().lower()
        if lowered in ("true", "false"):
            return Parsed(lowered == "true")
        return Parsed(text, f"{text!r} isn't True or False")
    if type_name == LIST_OF_DOUBLE:
        stripped = text.strip()
        if stripped == "":
            return Parsed([])
        if not (stripped.startswith("[") and stripped.endswith("]")):
            return Parsed(text, f"{text!r} isn't a list of numbers like [1.5, 2e6]")
        inner = stripped[1:-1].strip()
        if inner == "":
            return Parsed([])
        items = [number(part) for part in inner.split(",")]
        if any(item is None for item in items):
            return Parsed(text, f"{text!r} isn't a list of numbers like [1.5, 2e6]")
        return Parsed([item for item in items if item is not None])
    return Parsed(text, known=False)
