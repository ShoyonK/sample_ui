"""The configuration form as data: the draft the user edits, and turning it into a HarnessConfig.

The draft keeps every value as the user typed it (H-CFG-3: nothing is coerced), so a malformed number stays on
screen, marked, instead of being replaced. parse() checks every field at once (H-CFG-2) and returns either a
config or the problems, keyed by field.

Field keys: "position", "chamber.temperature_c", "rails.2.voltage_v", ... (the same keys the ViewModel shows
errors under).
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Tuple

from debug_harness.models.config import (DCDC_MODES, DUT_KINDS, HFXO_MODES, POSITIONS, RF_PORTS, Chamber,
                                         DutLayout, Hardware, HarnessConfig, Rail, ResultsDb)

Draft = Dict[str, Any]

# (min, max, unit) for each number field. The ranges are what the hardware and the runner accept.
RANGES: Dict[str, Tuple[float, float, str]] = {
    "chamber.temperature_c": (-60.0, 150.0, "°C"),
    "chamber.soak_min": (0.0, 1440.0, "min"),
    "chamber.tolerance_c": (0.1, 20.0, "°C"),
    "chamber.timeout_min": (1.0, 1440.0, "min"),
    "hw.hfxo_frequency_mhz": (1.0, 100.0, "MHz"),
    "hw.ctune_code": (0.0, 255.0, ""),
}
MAX_CURRENT_A = 5.0
INTEGER_FIELDS = ("hw.ctune_code",)


def default_draft(layout: Optional[DutLayout] = None) -> Draft:
    """What a new configuration starts as: the station's defaults, 25 °C with a simulated chamber."""
    draft: Draft = {
        "position": 1, "dut_kind": "efr32", "dut_config": "", "station_config": "", "real_serial_number": False,
        "power_up_dut": True, "use_power_switch": True,
        "instrument_roles": "", "reset_instruments": True, "calibration": True,
        "chamber.simulated": True, "chamber.temperature_c": "25", "chamber.soak_min": "0",
        "chamber.tolerance_c": "1.0", "chamber.timeout_min": "2", "chamber.return_to_room": True,
        "hw.rf_port": RF_PORTS[0], "hw.hfxo_mode": HFXO_MODES[0], "hw.hfxo_frequency_mhz": "40",
        "hw.temperature_compensation": False, "hw.dcdc_mode": DCDC_MODES[0], "hw.ctune_code": "0",
        "hw.ctune_from_hwconfig": True,
        "db.enabled": False, "db.queue": "", "db.credential_name": "",
        "output_dir": "", "reload_dirs": "",
        "rails": [],
    }
    if layout is not None:
        draft["rails"] = rails_for(layout, [])
    return draft


def rails_for(layout: DutLayout, current: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The draft's rail rows for this layout: the layout's rails, in its order, keeping the values already typed
    for a rail of the same name. A rail the layout no longer has is dropped."""
    typed = {row["name"]: row for row in current}
    rows = []
    for rail in layout.rails:
        old = typed.get(rail.name)
        rows.append({
            "name": rail.name, "supply_channel": rail.supply_channel, "max_voltage_v": rail.max_voltage_v,
            "voltage_v": old["voltage_v"] if old else "0.000",
            "current_limit_a": old["current_limit_a"] if old else "0.150",
            "enabled": old["enabled"] if old else True,
        })
    return rows


@dataclass(frozen=True)
class FormResult:
    config: Optional[HarnessConfig]
    errors: Mapping[str, str]

    @property
    def valid(self) -> bool:
        return self.config is not None


def parse(draft: Draft) -> FormResult:
    """Checks every field of the draft; a config only when none has a problem."""
    errors: Dict[str, str] = {}
    numbers = {key: _number(draft.get(key), key, errors) for key in RANGES if key not in _not_used(draft)}
    for key in _not_used(draft):   # greyed out on Setup and not sent: their text is kept, never checked
        numbers[key] = 0.0

    position = draft.get("position")
    if isinstance(position, bool) or position not in POSITIONS:
        errors["position"] = f"Choose a position from {POSITIONS[0]} to {POSITIONS[-1]}"
    _choice(draft, "dut_kind", DUT_KINDS, errors)
    _choice(draft, "hw.rf_port", RF_PORTS, errors)
    _choice(draft, "hw.hfxo_mode", HFXO_MODES, errors)
    _choice(draft, "hw.dcdc_mode", DCDC_MODES, errors)

    roles = tuple(r.strip() for r in str(draft.get("instrument_roles", "")).split(",") if r.strip())
    duplicates = sorted({r for r in roles if roles.count(r) > 1})
    if duplicates:
        errors["instrument_roles"] = "Each role once: " + ", ".join(duplicates) + " is listed twice"

    db_on = bool(draft.get("db.enabled"))
    if db_on and not str(draft.get("db.queue", "")).strip():
        errors["db.queue"] = "Needed when results go to the database"
    if db_on and not str(draft.get("db.credential_name", "")).strip():
        errors["db.credential_name"] = "Needed when results go to the database"
    if not str(draft.get("output_dir", "")).strip():
        errors["output_dir"] = "Choose an output folder"
    reload_dirs = reload_folders(str(draft.get("reload_dirs", "")))
    repeated = sorted({d for d in reload_dirs if [x.lower() for x in reload_dirs].count(d.lower()) > 1})
    if repeated:
        errors["reload_dirs"] = "Each folder once: " + ", ".join(repeated) + " is listed twice"

    rails = _rails(draft.get("rails") or [], errors)
    if errors:
        return FormResult(None, errors)
    config = HarnessConfig(
        position=int(position),  # type: ignore[arg-type]  # checked above: one of POSITIONS
        dut_kind=str(draft["dut_kind"]), dut_config=str(draft.get("dut_config", "")).strip(),
        real_serial_number=bool(draft.get("real_serial_number")), power_up_dut=bool(draft.get("power_up_dut")),
        use_power_switch=bool(draft.get("use_power_switch")), rails=rails, instrument_roles=roles,
        reset_instruments=bool(draft.get("reset_instruments")), calibration=bool(draft.get("calibration")),
        chamber=Chamber(
            simulated=bool(draft.get("chamber.simulated")), temperature_c=numbers["chamber.temperature_c"],
            soak_min=numbers["chamber.soak_min"], tolerance_c=numbers["chamber.tolerance_c"],
            timeout_min=numbers["chamber.timeout_min"], return_to_room=bool(draft.get("chamber.return_to_room"))),
        hardware=Hardware(
            rf_port=str(draft["hw.rf_port"]), hfxo_mode=str(draft["hw.hfxo_mode"]),
            hfxo_frequency_mhz=numbers["hw.hfxo_frequency_mhz"],
            temperature_compensation=bool(draft.get("hw.temperature_compensation")),
            dcdc_mode=str(draft["hw.dcdc_mode"]), ctune_code=int(numbers["hw.ctune_code"]),
            ctune_from_hwconfig=bool(draft.get("hw.ctune_from_hwconfig"))),
        results_db=ResultsDb(enabled=db_on, queue=str(draft.get("db.queue", "")).strip(),
                             credential_name=str(draft.get("db.credential_name", "")).strip()),
        output_dir=str(draft["output_dir"]).strip(), reload_dirs=reload_dirs,
        station_config=str(draft.get("station_config", "")).strip(),
    )
    return FormResult(config, {})


def reload_folders(text: str) -> Tuple[str, ...]:
    """The reload folders as typed: separated by semicolons (a folder name may have a comma), blanks dropped."""
    return tuple(d.strip() for d in text.split(";") if d.strip())


def _not_used(draft: Draft) -> Tuple[str, ...]:
    """Number fields that don't apply: the soak of a simulated chamber, and the CTUNE code when the hardware
    config sets CTUNE."""
    unused = []
    if draft.get("chamber.simulated"):
        unused.append("chamber.soak_min")
    if draft.get("hw.ctune_from_hwconfig"):
        unused.append("hw.ctune_code")
    return tuple(unused)


def _number(raw: Any, key: str, errors: Dict[str, str]) -> float:
    low, high, unit = RANGES[key]
    text = str(raw if raw is not None else "").strip()
    try:
        value = float(text)
    except ValueError:
        errors[key] = "Enter a number" if text else "Required"
        return math.nan
    if not math.isfinite(value):
        errors[key] = "Enter a finite number"
    elif key in INTEGER_FIELDS and value != int(value):
        errors[key] = "Enter a whole number"
    elif not low <= value <= high:
        errors[key] = f"From {_fmt(low)} to {_fmt(high)}{(' ' + unit) if unit else ''}"
    return value


def _choice(draft: Draft, key: str, allowed: Tuple[str, ...], errors: Dict[str, str]) -> None:
    if draft.get(key) not in allowed:
        errors[key] = "Choose one of " + ", ".join(allowed)


def _rails(rows: List[Dict[str, Any]], errors: Dict[str, str]) -> Tuple[Rail, ...]:
    rails = []
    for index, row in enumerate(rows):
        prefix = f"rails.{index}."
        limit = row.get("max_voltage_v", 0.0)
        if isinstance(limit, bool) or not isinstance(limit, (int, float)) or not math.isfinite(limit) or limit < 0:
            limit = 0.0     # a limit that isn't a real one allows nothing above 0 V
        voltage = _bounded(row.get("voltage_v"), 0.0, float(limit), "V",
                           prefix + "voltage_v", errors, "Above this rail's limit")
        current = _bounded(row.get("current_limit_a"), 0.0, MAX_CURRENT_A, "A", prefix + "current_limit_a", errors,
                           "Above the supply's limit")
        rails.append(Rail(str(row["name"]), str(row["supply_channel"]), voltage, current, bool(row.get("enabled"))))
    return tuple(rails)


def _bounded(raw: Any, low: float, high: float, unit: str, key: str, errors: Dict[str, str], above: str) -> float:
    text = str(raw if raw is not None else "").strip()
    try:
        value = float(text)
    except ValueError:
        errors[key] = "Enter a number" if text else "Required"
        return math.nan
    if not math.isfinite(value):
        errors[key] = "Enter a finite number"
    elif value < low:
        errors[key] = f"At least {_fmt(low)} {unit}"
    elif value > high:
        errors[key] = f"{above} ({_fmt(high)} {unit})"
    return value


def _fmt(value: float) -> str:
    return f"{value:g}"


RAIL_FIELDS = {"name": str, "supply_channel": str, "max_voltage_v": (int, float), "voltage_v": str,
               "current_limit_a": str, "enabled": bool}


CHOICES = {"dut_kind": DUT_KINDS, "hw.rf_port": RF_PORTS, "hw.hfxo_mode": HFXO_MODES, "hw.dcdc_mode": DCDC_MODES}


def read_draft(raw: Any) -> Tuple[Optional[Draft], str]:
    """A draft from a file (the saved draft, a profile), checked before use: (draft, "") or (None, the problem).

    Each value must have the type the form keeps (text as text, flags as booleans, the position as a whole
    number, rails as rows); unknown keys are dropped and missing ones take the defaults. Values are not
    converted: a file that doesn't fit is refused as a whole, so a hand edit can't crash the harness.
    """
    if not isinstance(raw, dict):
        return None, "it isn't a configuration"
    defaults = default_draft()
    draft: Draft = dict(defaults)
    for key, value in raw.items():
        if key not in defaults:
            continue
        expected = defaults[key]
        if key == "position":
            if isinstance(value, bool) or not isinstance(value, int) or value not in POSITIONS:
                return None, f"position isn't one of {POSITIONS[0]} to {POSITIONS[-1]}"
        elif key == "rails":
            problem = _rails_problem(value)
            if problem:
                return None, problem
        elif key in CHOICES and value not in CHOICES[key]:
            # Setup picks these from a list, which has no place to say a value isn't one of them
            return None, f"{key} isn't one of {', '.join(CHOICES[key])}"
        elif not isinstance(value, type(expected)):
            return None, f"{key} should be {'true or false' if isinstance(expected, bool) else 'text'}"
        draft[key] = copy.deepcopy(value)
    return draft, ""


def _rails_problem(rows: Any) -> str:
    if not isinstance(rows, list):
        return "rails isn't a list"
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            return f"rail {i + 1} isn't a row"
        for name, kind in RAIL_FIELDS.items():
            value = row.get(name)
            if value is None or isinstance(value, bool) != (kind is bool) or not isinstance(value, kind):
                return f"rail {i + 1} has no valid {name}"
            if name == "max_voltage_v" and not (math.isfinite(float(value)) and float(value) >= 0):
                return f"rail {i + 1} has no valid {name}"
    return ""
