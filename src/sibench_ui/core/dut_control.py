"""DUT control API explorer (req 22): parameter parsing, error hints and the recorded action.

The tree itself comes from advanced.dut_control.describe; this module only turns what the user typed into
values and failures into advice.
"""

from __future__ import annotations

import ast
import math
import re
from typing import Any, Dict, List, Optional, Tuple

FORMAT_HINT = ("Formats: integers (100), hex (0xABCD), floats (3.14), scientific (2440e6), None, True/False. "
               "Leave a field empty to use its default.")

_HINTS = {
    "rpc_timeout": "The DUT didn't answer in time. Raise the timeout with dut.rta.lpw.SetRpcTimeout(seconds), "
                   "or re-initialise the radio with ReInit().",
    "rpc_transport": "The RPC link dropped. Reconnect with dut.rpc_io.Connect() (DUT menu → Reconnect RPC).",
    "rail_assert": "RAIL rejected the call. Check the parameters against the loaded PHY (frequency, channel, "
                   "power range).",
}


def parse_value(text: str, annotation: str = "") -> Any:
    """Turns what was typed into a parameter value (req 22 "Parses parameter values").

    The rules are tried in order: None, then a str parameter keeps the text (quotes optional), booleans, hex,
    floats and scientific notation (whole numbers become int unless the parameter is a float), int, then Python
    literals such as lists. Anything else stays a string.

    Args:
        text: The field's text.
        annotation: The parameter's annotation as text ("str", "float", ...), or "" when it has none.
    """
    s = text.strip()
    lower = s.lower()
    if lower == "none":
        return None
    if annotation == "str":
        if len(s) >= 2 and s[0] == s[-1] and s[0] in "'\"":
            try:
                return ast.literal_eval(s)
            except (ValueError, SyntaxError):   # e.g. 'it's': not a literal, so the text as typed
                pass
        return s
    if lower in ("true", "false"):
        return lower == "true"
    if lower.startswith(("0x", "-0x")):
        try:
            return int(s, 16)
        except ValueError:
            return s
    if re.fullmatch(r"[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?", s) and ("e" in lower or "." in s):
        value = float(s)
        return int(value) if value.is_integer() and annotation != "float" else value
    try:
        return int(s)
    except ValueError:
        pass
    if s[:1] in "[({'\"":
        try:
            return ast.literal_eval(s)
        except (ValueError, SyntaxError):
            pass
    return s


def default_text(default_repr: Optional[str]) -> str:
    """What to pre-fill: '1M' rather than "'1M'"."""
    if default_repr is None:
        return ""
    try:
        value = ast.literal_eval(default_repr)
    except (ValueError, SyntaxError):
        return default_repr
    return value if isinstance(value, str) else default_repr


def build_kwargs(params: List[Dict[str, Any]], texts: Dict[str, str]) -> Tuple[Dict[str, Any], List[str]]:
    """Builds the call's keyword arguments from the parameter form.

    Args:
        params: The method's parameters as dicts with name, required, default_repr and annotation.
        texts: Parameter name -> what the user typed.

    Returns:
        (kwargs, problems). An empty field or one still showing the default is left out so the method uses its
        own default; an empty required field is a problem instead.
    """
    kwargs: Dict[str, Any] = {}
    problems: List[str] = []
    for p in params:
        text = texts.get(p["name"], "").strip()
        if not text:
            if p["required"]:
                problems.append(f"{p['name']} is required")
            continue
        if p.get("default_repr") is not None and text == default_text(p["default_repr"]):
            continue   # unchanged default: let the method use its own
        value = parse_value(text, p.get("annotation", ""))
        if not sendable(value):
            problems.append(f"{p['name']}: {text} can't be sent; use numbers, text, True/False, None, lists or dicts")
            continue
        kwargs[p["name"]] = value
    return kwargs, problems


def sendable(value: Any) -> bool:
    """Whether a parsed value can go to the station as JSON. Python literals such as {1, 2}, 1+2j, b"x" or a
    number too big for a float (inf) parse, but couldn't be sent: the call crashed, leaving the explorer stuck
    running, and one recorded as an action broke saving the actions file from then on."""
    if value is None or isinstance(value, (bool, int, str)):
        return True
    if isinstance(value, float):
        return math.isfinite(value)
    if isinstance(value, (list, tuple)):
        return all(sendable(v) for v in value)
    if isinstance(value, dict):
        return all(isinstance(k, str) and sendable(v) for k, v in value.items())
    return False


def hint_for(cause: str) -> str:
    return _HINTS.get(cause, "")


def call_text(path: str, kwargs: Dict[str, Any]) -> str:
    return f"{path}(" + ", ".join(f"{k}={v!r}" for k, v in kwargs.items()) + ")"


def method_op(path: str, kwargs: Dict[str, Any]) -> Dict[str, Any]:
    """Req 22 "Adding to Actions"."""
    return {"type": "dut_control_method", "method_path": path, "method_name": path.rsplit(".", 1)[-1],
            "params": dict(kwargs)}


def action_name(path: str) -> str:
    """The last two parts of the path: radio_SetPower."""
    return "_".join(path.split(".")[-2:])
