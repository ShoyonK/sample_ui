"""The configuration a session (or a one-shot run) is set up with (REQUIREMENTS.md H-CFG-1; HARNESS_API.md
SessionConfig). Only a valid draft becomes a HarnessConfig: core/config_form.py does that."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Tuple

POSITIONS = (1, 2, 3, 4)
DUT_KINDS = ("efr32", "efx")
RF_PORTS = ("RF_AUTO_DETECT", "RF_PORT_0", "RF_PORT_1")
HFXO_MODES = ("HFXO_XO", "HFXO_EXTCLK")
DCDC_MODES = ("DCDC_DISABLE", "DCDC_ENABLE", "DCDC_BYPASS")


@dataclass(frozen=True)
class RailLayout:
    """A rail the DUT config's environment map gives for the position: its name and the supply channel it's on,
    and the most it may be set to. The user sets values for it, never its name (H-CFG-1)."""
    name: str
    supply_channel: str
    max_voltage_v: float


@dataclass(frozen=True)
class DutLayout:
    """What the station's DUT config says about a position."""
    dut_config: str               # the file it came from, for display
    rails: Tuple[RailLayout, ...]


@dataclass(frozen=True)
class Rail:
    name: str
    supply_channel: str
    voltage_v: float
    current_limit_a: float
    enabled: bool


@dataclass(frozen=True)
class Chamber:
    simulated: bool
    temperature_c: float      # the one condition every run uses (H-CFG-1)
    soak_min: float
    tolerance_c: float
    timeout_min: float
    return_to_room: bool
    room_c: float = 25.0


@dataclass(frozen=True)
class Hardware:
    rf_port: str
    hfxo_mode: str
    hfxo_frequency_mhz: float
    temperature_compensation: bool
    dcdc_mode: str
    ctune_code: int
    ctune_from_hwconfig: bool


@dataclass(frozen=True)
class ResultsDb:
    enabled: bool
    queue: str
    credential_name: str     # the name in the credential store, never the secret (H-CFG-5)


@dataclass(frozen=True)
class HarnessConfig:
    position: int
    dut_kind: str
    dut_config: str           # "" = the station's default
    real_serial_number: bool
    power_up_dut: bool
    use_power_switch: bool
    rails: Tuple[Rail, ...]
    instrument_roles: Tuple[str, ...]
    reset_instruments: bool
    calibration: bool
    chamber: Chamber
    hardware: Hardware
    results_db: ResultsDb
    output_dir: str
    reload_dirs: Tuple[str, ...] = field(default_factory=tuple)
    station_config: str = ""  # "" = the station's default (H-CFG-1)
