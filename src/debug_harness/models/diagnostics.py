"""What the station says for the Diagnostics page (HARNESS_API.md sections 6 and 8; REQUIREMENTS.md 6.7).

Only these fields cross from the station (H-DIAG-2): the station sends nothing else, and the snapshot is built from
them by name (core/diagnostics.py). The configuration in use is a HarnessConfig, whose credential is a name only.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple

from debug_harness.models.config import HarnessConfig


@dataclass(frozen=True)
class Firmware:
    """The configured firmware and generated bindings, as the station fingerprinted them (H-DIAG-4)."""
    platform: str                       # e.g. EFR32xG24
    version: str
    sha256: str                         # of the firmware and bindings together
    changed_files: Tuple[str, ...] = () # changed on disk since they were loaded: refresh to use them


@dataclass(frozen=True)
class DutInfo:
    """Allowlisted DUT values the station already holds; never read from the DUT for this."""
    kind: str                           # efr32 | efx
    part_number: str
    serial_number: str                  # "" when the session doesn't use the real one
    connected: bool


@dataclass(frozen=True)
class Instrument:
    role: str                           # e.g. power_supply
    device: str                         # the model, e.g. Keysight E36313A
    address: str                        # how the station reaches it, e.g. TCPIP0::10.0.0.21::INSTR


@dataclass(frozen=True)
class SessionInfo:
    """session.info: what the service holds about an open session. Taking it never touches hardware."""
    config: HarnessConfig               # the configuration the session was opened with
    framework_state: str                # the framework session's state, e.g. open
    dut: DutInfo
    instruments: Tuple[Instrument, ...]
    firmware: Firmware


@dataclass(frozen=True)
class ImportedModule:
    """A module a run's test code imported (H-DIAG-3)."""
    name: str                           # e.g. gp_test_suite.gp_pmon_test
    source: str                         # its file on the station
    in_reload_dirs: bool                # inside the configuration's reload folders
