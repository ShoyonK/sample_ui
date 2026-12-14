"""The Diagnostics snapshot (REQUIREMENTS.md H-DIAG-1, H-DIAG-2): a point-in-time view built from what the GUI
and the station service already hold, and its text and JSON forms.

This is the allowlist. Every row is a named field of a known type, picked here one by one; nothing is copied
across wholesale, so a field added to a type later isn't shared until it's added here. The results database's
credential appears by name only, as the configuration holds it. Sections that can't be filled say why instead of
being left out.
"""

from __future__ import annotations

import datetime as dt
import json
from dataclasses import dataclass
from typing import List, Optional, Tuple

from debug_harness.models.config import HarnessConfig
from debug_harness.models.diagnostics import SessionInfo
from debug_harness.models.station import PositionFacts, StationInfo

SCHEMA = "debug-harness-snapshot/1"
NO_SESSION = "Not available: no session is open"

Row = Tuple[str, str]


@dataclass(frozen=True)
class Section:
    title: str
    rows: Tuple[Row, ...] = ()
    note: str = ""                  # why it's empty: shown in its place


@dataclass(frozen=True)
class Snapshot:
    taken: float                    # unix seconds
    sections: Tuple[Section, ...]


@dataclass(frozen=True)
class Sources:
    """What the snapshot is built from."""
    station: Optional[StationInfo]
    position: int
    state: str                      # the window's state label, e.g. Initialized
    facts: Optional[PositionFacts]
    workspace_root: str
    instance_count: int
    workspace_problems: int
    config: Optional[HarnessConfig]  # the session's when one is open, else Setup's when it's valid
    config_in_use: bool             # the session's (True) or Setup's, not in use yet (False)
    sequence: str                   # "" when none is open
    instance: str                   # "" when none is selected
    instance_edited: bool
    info: Optional[SessionInfo]     # None without a session, or when the station couldn't say
    info_note: str = NO_SESSION     # why info is None


def build(sources: Sources, taken: float) -> Snapshot:
    s = sources
    info_rows = s.info is not None
    return Snapshot(taken, (
        _station(s),
        Section("Workspace", (
            ("Folder", s.workspace_root or "Not read yet"),
            ("Instances", str(s.instance_count)),
            ("Problems", str(s.workspace_problems) if s.workspace_problems else "None"),
        )),
        _configuration(s),
        _power(s),
        Section("Current sequence and instance", (
            ("Sequence", s.sequence or "None open"),
            ("Instance", s.instance or "None selected"),
            ("Instance file", ("Edited, not saved" if s.instance_edited else "Saved") if s.instance else "—"),
        )),
        _dut(s.info) if info_rows else Section("DUT", note=s.info_note),
        _session(s),
        _instruments(s.info) if info_rows else Section("Instruments", note=s.info_note),
        _firmware(s.info) if info_rows else Section("Firmware", note=s.info_note),
    ))


def _yes(flag: bool) -> str:
    return "Yes" if flag else "No"


def _station(s: Sources) -> Section:
    if s.station is None:
        return Section("Station", (("Position", str(s.position)), ("State", s.state)))
    return Section("Station", (
        ("Station", s.station.name), ("Release", s.station.release), ("Protocol", str(s.station.protocol)),
        ("Position", str(s.position)), ("State", s.state),
    ))


def _configuration(s: Sources) -> Section:
    c = s.config
    if c is None:
        return Section("Configuration", note="Not available: the configuration on Setup has problems")
    hw, db = c.hardware, c.results_db
    return Section("Configuration", (
        ("Source", "The open session's" if s.config_in_use else "Setup (not in use yet)"),
        ("DUT kind", c.dut_kind),
        ("DUT config", c.dut_config or "Station default"),
        ("Station config", c.station_config or "Station default"),
        ("Real serial number", _yes(c.real_serial_number)),
        ("Instrument roles", ", ".join(c.instrument_roles) or "All the station's"),
        ("Reset instruments", _yes(c.reset_instruments)),
        ("Results database", f"On: queue {db.queue}, credential {db.credential_name}" if db.enabled else "Off"),
        ("Output folder", c.output_dir),
        ("Reload folders", "; ".join(c.reload_dirs) or "None"),
        ("RF port", hw.rf_port),
        ("HFXO", f"{hw.hfxo_mode}, {hw.hfxo_frequency_mhz:g} MHz"),
        ("Temperature compensation", _yes(hw.temperature_compensation)),
        ("DC-DC mode", hw.dcdc_mode),
        ("CTUNE", "From the hardware config" if hw.ctune_from_hwconfig else str(hw.ctune_code)),
    ))


def _power(s: Sources) -> Section:
    c = s.config
    title = "Calibration, power and temperature"
    if c is None:
        return Section(title, note="Not available: the configuration on Setup has problems")
    chamber = c.chamber
    rows: List[Row] = [
        ("Calibration", "On" if c.calibration else "Off"),
        ("Power up the DUT", _yes(c.power_up_dut)),
        ("Power switch", _yes(c.use_power_switch)),
    ]
    rows += [(f"Rail {r.name} ({r.supply_channel})",
              f"{r.voltage_v:.3f} V, limit {r.current_limit_a:.3f} A" if r.enabled else "Off") for r in c.rails]
    rows += [
        ("Chamber", "Simulated" if chamber.simulated else "Real"),
        ("Temperature", f"{chamber.temperature_c:g} °C"),
        ("Soak", "—" if chamber.simulated else f"{chamber.soak_min:g} min"),
        ("Tolerance", f"{chamber.tolerance_c:g} °C"),
        ("Timeout", f"{chamber.timeout_min:g} min"),
        ("Back to room temperature", f"Yes, {chamber.room_c:g} °C" if chamber.return_to_room else "No"),
    ]
    return Section(title, tuple(rows))


def _dut(info: Optional[SessionInfo]) -> Section:
    assert info is not None
    d = info.dut
    return Section("DUT", (
        ("Kind", d.kind),
        ("Part number", d.part_number or "—"),
        ("Serial number", d.serial_number or "Not used by this session"),
        ("Connected", _yes(d.connected)),
    ))


def _session(s: Sources) -> Section:
    session = s.facts.session if s.facts is not None else None
    if session is None:
        return Section("Session", note="No session is open")
    rows: List[Row] = [
        ("State", session.state),
        ("Powered the DUT", _yes(session.powered_by_session)),
        ("Connected the DUT", _yes(session.connected_by_session)),
        ("Framework session", s.info.framework_state if s.info is not None else s.info_note),
    ]
    return Section("Session", tuple(rows))


def _instruments(info: Optional[SessionInfo]) -> Section:
    assert info is not None
    if not info.instruments:
        return Section("Instruments", note="The session uses none")
    return Section("Instruments", tuple(
        (i.role, f"{i.device} at {i.address}" if i.address else i.device) for i in info.instruments))


def _firmware(info: Optional[SessionInfo]) -> Section:
    assert info is not None
    f = info.firmware
    return Section("Firmware", (
        ("Platform", f.platform), ("Version", f.version), ("Fingerprint (SHA-256)", f.sha256),
        ("Changed since loaded", ", ".join(f.changed_files) or "No"),
    ))


def _time(taken: float) -> dt.datetime:
    return dt.datetime.fromtimestamp(taken).astimezone()


def as_text(snapshot: Snapshot) -> str:
    """For Copy All and a .txt export."""
    lines = ["Debug Harness snapshot", f"Taken: {_time(snapshot.taken):%Y-%m-%d %H:%M:%S %z}", f"Schema: {SCHEMA}"]
    for section in snapshot.sections:
        lines += ["", f"--- {section.title} ---"]
        lines += [f"{label}: {value}" for label, value in section.rows] or [section.note]
    return "\n".join(lines) + "\n"


def as_json(snapshot: Snapshot) -> str:
    """For a .json export: the same fields, with the time and the schema version."""
    return json.dumps({
        "schema": SCHEMA,
        "taken": _time(snapshot.taken).isoformat(timespec="seconds"),
        "sections": [{"title": s.title, "available": not s.note, "note": s.note, "fields": dict(s.rows)}
                     for s in snapshot.sections],
    }, indent=2, ensure_ascii=False) + "\n"
