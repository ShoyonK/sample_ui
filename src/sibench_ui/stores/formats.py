"""On-disk formats of the original SiRAT settings files (sirat_requirements.txt, DATA REQUIREMENTS).

Readers accept the original format and the plain-list format earlier builds of this frontend wrote,
so nothing already saved is lost. The app's stores already normalise legacy shapes in their schema cleaners
(stores/schemas); the readers stay tolerant anyway, for stores built without a cleaner. Writers always produce
the original format, so the old and new GUIs can share one home folder.
"""

from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple


def _names(value: Any) -> List[str]:
    return [n for n in value if isinstance(n, str)] if isinstance(value, list) else []


def _rate(value: Any, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


# ---- ~/.sibench/favorites.json (req 8): {"favorites": [...]} -----------------------------------

def read_favorites(raw: Any) -> List[str]:
    return _names(raw.get("favorites") if isinstance(raw, dict) else raw)


def write_favorites(names: List[str]) -> Dict[str, Any]:
    return {"favorites": list(names)}


# ---- ~/.sibench/watch_list.json (req 18): {"watched_fields": [...], "refresh_rate": 1.0} --------

# ---- per-DUT lists in the watch list and data logger files ------------------------------------------
# Each DUT position has its own watch list and logger list. DUT 1's stays in the original keys, so the file keeps
# the original format (and an older SiBench still reads it); the other DUTs' lists go under one extra key, written
# only when there are any: {"other_duts": {"2": [...], "3": [...]}}.

OTHER_DUTS = "other_duts"


def read_other_duts(raw: Any) -> Dict[int, List[str]]:
    """The lists of DUT positions 2 and up, by position."""
    table = raw.get(OTHER_DUTS) if isinstance(raw, dict) else None
    out: Dict[int, List[str]] = {}
    if isinstance(table, dict):
        for key, names in table.items():
            if str(key).isascii() and str(key).isdigit() and int(key) >= 2:   # not "²", which int() refuses
                out[int(key)] = _names(names)
    return out


def _with_other_duts(data: Dict[str, Any], other_duts: Optional[Dict[int, List[str]]]) -> Dict[str, Any]:
    table = {str(pos): list(names) for pos, names in sorted((other_duts or {}).items()) if pos >= 2 and names}
    if table:
        data[OTHER_DUTS] = table
    return data


def read_watch_list(raw: Any) -> Tuple[List[str], float]:
    """(watched field names, refresh rate in s)."""
    if isinstance(raw, dict):
        return _names(raw.get("watched_fields")), _rate(raw.get("refresh_rate"), 1.0)
    return _names(raw), 1.0


def write_watch_list(names: List[str], refresh_rate: float,
                     other_duts: Optional[Dict[int, List[str]]] = None) -> Dict[str, Any]:
    """names: DUT 1's list; other_duts: the other positions' (see OTHER_DUTS)."""
    return _with_other_duts({"watched_fields": list(names), "refresh_rate": refresh_rate}, other_duts)


# ---- ~/.sibench/data_logger.json (req 17): {"tracked_fields": [...], "sample_rate": 1.0} --------

def read_data_logger(raw: Any) -> Tuple[List[str], float]:
    """(tracked field names, sample rate in s)."""
    if not isinstance(raw, dict):
        return [], 1.0
    names = raw.get("tracked_fields", raw.get("fields"))
    return _names(names), _rate(raw.get("sample_rate", raw.get("rate_s")), 1.0)


def write_data_logger(names: List[str], sample_rate: float,
                      other_duts: Optional[Dict[int, List[str]]] = None) -> Dict[str, Any]:
    """names: DUT 1's list; other_duts: the other positions' (see OTHER_DUTS)."""
    return _with_other_duts({"tracked_fields": list(names), "sample_rate": sample_rate}, other_duts)


# ---- ~/.sibench/sequences.json (req 14): {name: {"action_names": [...], "description": ""}} -----

@dataclass
class SequenceRecord:
    action_names: List[str] = field(default_factory=list)
    description: str = ""


def read_sequences(raw: Any) -> OrderedDict[str, SequenceRecord]:
    sequences: OrderedDict[str, SequenceRecord] = OrderedDict()
    if not isinstance(raw, dict):
        return sequences
    for name, value in raw.items():
        if isinstance(value, dict):
            sequences[name] = SequenceRecord(_names(value.get("action_names")), str(value.get("description") or ""))
        elif isinstance(value, list):
            sequences[name] = SequenceRecord(_names(value))
    return sequences


def write_sequences(sequences: OrderedDict[str, SequenceRecord]) -> Dict[str, Any]:
    return {name: {"action_names": list(r.action_names), "description": r.description}
            for name, r in sequences.items()}


# ---- ~/.sibench/field_formulas.json (req 11): {name: {"formula": "...", "unit": "Hz"}} -----------

def read_formulas(raw: Any) -> Dict[str, Tuple[str, str]]:
    formulas: Dict[str, Tuple[str, str]] = {}
    if not isinstance(raw, dict):
        return formulas
    for name, value in raw.items():
        if isinstance(value, dict) and value.get("formula"):
            formulas[name] = (str(value["formula"]), str(value.get("unit") or ""))
        elif isinstance(value, (list, tuple)) and value:  # earlier builds wrote [formula, unit]
            formulas[name] = (str(value[0]), str(value[1]) if len(value) > 1 else "")
    return formulas


def write_formulas(formulas: Dict[str, Tuple[str, str]]) -> Dict[str, Any]:
    return {name: {"formula": expr, "unit": unit} for name, (expr, unit) in formulas.items()}


# ---- ~/.sibench/custom_functions.json (req 15): [{"name": "...", "code": "..."}] -------------------

def read_custom_functions(raw: Any) -> Dict[str, str]:
    if not isinstance(raw, list):
        return {}
    return {str(item["name"]): str(item.get("code") or "") for item in raw
            if isinstance(item, dict) and item.get("name")}
