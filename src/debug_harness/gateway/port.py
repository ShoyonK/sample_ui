"""The station, as the Debug Harness sees it: one interface per area of the harness API (HARNESS_API.md).

Services declare the area they use; HarnessGateway combines them for the composition root and the backends.
Every call returns a bench_kit Call; events (StatusChanged, ActivityProgress, ActivityFinished, LogLine) arrive on
`events`. The fake (gateway/fake) implements it today; a client over station_client comes with protocol 3.
"""

from __future__ import annotations

from typing import Optional, Sequence, Tuple

from typing_extensions import Protocol

from bench_kit.call import Call
from bench_kit.observable import Event
from debug_harness.models.config import DutLayout, HarnessConfig
from debug_harness.models.diagnostics import Firmware, ImportedModule, SessionInfo
from debug_harness.models.station import PositionFacts, StationInfo
from debug_harness.models.tests import AS_LISTED, InstanceFile, InstanceHash, Issue, Plan, Workspace
from test_sequence import ArrayOfTestSequence


class EventSource(Protocol):
    events: Event


class SystemPort(EventSource, Protocol):
    def hello(self) -> Call[StationInfo]: ...
    def status(self) -> Call[Tuple[PositionFacts, ...]]: ...
    def recover(self, position: int) -> Call[None]: ...


class WorkspacePort(Protocol):
    """The test workspace: instance files, read and written through the station, which checks them with the test_sequence library (section 4)."""
    def list_tests(self) -> Call[Workspace]: ...
    def read_instance(self, name: str) -> Call[InstanceFile]: ...
    # Writes the text if the file on disk still has `base_sha256` (H-XML-4); returns the file as saved, with its
    # problems. Refused with wrong_state, missing UNCHANGED_FILE and the disk's sha256, when it changed.
    def save_instance(self, name: str, text: str, base_sha256: str) -> Call[InstanceFile]: ...


class SessionPort(EventSource, Protocol):
    def dut_layout(self, position: int, dut_kind: str, dut_config: str) -> Call[DutLayout]: ...
    def check(self, config: HarnessConfig) -> Call[Tuple[Issue, ...]]: ...
    def open_session(self, config: HarnessConfig) -> Call[str]: ...      # the activity id
    def close_session(self, position: int) -> Call[str]: ...


class TestsPort(EventSource, Protocol):
    # The station expands the sequence into the plan's steps (which instances run, in what order, with which
    # overrides); `instance_hashes` are the files the GUI read, refused as hash_mismatch if they changed since.
    def resolve(self, sequence: ArrayOfTestSequence, instance_hashes: Sequence[InstanceHash], position: int,
                config: Optional[HarnessConfig], order: str = AS_LISTED,
                stop_on_failure: bool = True) -> Call[Plan]: ...
    def run(self, plan_id: str) -> Call[str]: ...
    def run_once(self, plan_id: str) -> Call[str]: ...
    def abort(self, activity_id: str) -> Call[None]: ...


class DiagnosticsPort(EventSource, Protocol):
    """What the Diagnostics page reads (H-DIAG-1..4). None of it touches the DUT or instruments, except refreshing
    the firmware, an activity."""
    def session_info(self, position: int) -> Call[SessionInfo]: ...
    def firmware(self, position: int) -> Call[Firmware]: ...
    def refresh_firmware(self, position: int) -> Call[str]: ...          # the activity id
    def modules(self, activity_id: str) -> Call[Tuple[ImportedModule, ...]]: ...


class DutPort(Protocol):
    """The Station API's dut group, as far as the harness uses it: the explicit disconnect (H-EXT-2)."""
    def disconnect_dut(self, position: int) -> Call[None]: ...


class HarnessGateway(SystemPort, WorkspacePort, SessionPort, TestsPort, DiagnosticsPort, DutPort, Protocol):
    """All areas: only app/ and gateway/ name it."""
