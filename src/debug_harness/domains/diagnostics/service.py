"""DiagnosticsService: the snapshot, the firmware's state and the modules the last run imported (H-DIAG-1..4).

The snapshot is taken on request (and when the page opens) from what the GUI holds and the station's session.info;
nothing here talks to the DUT or instruments. Firmware is read whenever a session opens and after every activity
ends, so a change on disk shows between runs; refreshing it is an activity, only when the position is idle. The
modules are asked for once each run of this window ends.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Callable, Optional, Tuple

from bench_kit.observable import Event
from debug_harness.core import diagnostics
from debug_harness.core.diagnostics import NO_SESSION, Snapshot, Sources
from debug_harness.core.states import RUN_KINDS, Allowed, can_refresh_firmware, state_label
from debug_harness.domains.run.service import Activity, RunService
from debug_harness.domains.sequences.service import SequencesService
from debug_harness.domains.setup.service import ConfigService
from debug_harness.domains.shell.situation import situation
from debug_harness.domains.tests.service import TestsService
from debug_harness.gateway.port import DiagnosticsPort
from debug_harness.models.diagnostics import Firmware, ImportedModule, SessionInfo
from debug_harness.models.station import OPEN
from debug_harness.state.station import StationState
from debug_harness.state.status import StatusLine
from station_protocol.errors import ApiError

FIRMWARE_REFRESH = "firmware_refresh"
NO_RUN = "No run yet: run a test to see what its code imports"


class DiagnosticsService:
    def __init__(self, port: DiagnosticsPort, runs: RunService, state: StationState, config: ConfigService,
                 tests: TestsService, sequences: SequencesService, status: StatusLine,
                 clock: Callable[[], float] = time.time) -> None:
        self.changed = Event()
        self._port = port
        self._runs = runs
        self._state = state
        self._config = config
        self._tests = tests
        self._sequences = sequences
        self._status = status
        self._clock = clock
        self.snapshot: Optional[Snapshot] = None
        self.taking = False
        self.firmware: Optional[Firmware] = None
        self.firmware_note = NO_SESSION            # why there's no firmware to show
        self.modules: Tuple[ImportedModule, ...] = ()
        self.modules_run = ""                      # the run they're from, e.g. "Run of Bring-up"
        self.modules_note = NO_RUN
        self._snapshot_asked = 0                   # answers to an older request are dropped
        self._firmware_asked = 0
        self._modules_for = ""                     # the run whose modules were asked for
        self._session = self._open_session()       # the open session last seen: (position, sessions ended)
        state.changed.connect(self._on_state)
        runs.changed.connect(self._on_runs)

    # ---- snapshot (H-DIAG-1, H-DIAG-2) ------------------------------------------------------------------------

    def take(self) -> None:
        """Takes a snapshot: at once without a session, else once the station's session.info answers."""
        self._snapshot_asked += 1
        asked = self._snapshot_asked
        if not self._session_open():
            self._keep(None, NO_SESSION)
            return
        self.taking = True
        self.changed.emit()

        def answered(info: SessionInfo) -> None:
            if asked == self._snapshot_asked:
                self._keep(info, "")

        def failed(error: ApiError) -> None:
            if asked == self._snapshot_asked:
                self._keep(None, f"Not available: {error.message}")

        self._port.session_info(self._state.position).then(answered, failed)

    def _keep(self, info: Optional[SessionInfo], note: str) -> None:
        self.taking = False
        if info is not None:       # the firmware card says what the snapshot says; an older check's answer is dropped
            self._firmware_asked += 1
            self.firmware, self.firmware_note = info.firmware, ""
        pinned = self._state.session_config
        if info is not None:
            config, in_use = info.config, True
        elif pinned is not None:
            config, in_use = pinned, True
        else:
            config, in_use = self._config.config, False
        current = self._tests.current
        self.snapshot = diagnostics.build(Sources(
            station=self._state.info, position=self._state.position,
            state=state_label(situation(self._state, self._config)), facts=self._state.facts,
            workspace_root=self._tests.root, instance_count=len(self._tests.instances),
            workspace_problems=len(self._tests.workspace_issues), config=config, config_in_use=in_use,
            sequence=self._sequences.name, instance=current.name if current else "",
            instance_edited=current is not None and self._tests.edited, info=info, info_note=note or NO_SESSION,
        ), self._clock())
        self.changed.emit()

    def text(self) -> str:
        return diagnostics.as_text(self.snapshot) if self.snapshot is not None else ""

    def export(self, path: str) -> str:
        """Writes the snapshot, as JSON for a .json file and as text otherwise; says how it went."""
        if self.snapshot is None:
            return "Take a snapshot first"
        target = Path(path)
        content = diagnostics.as_json(self.snapshot) if target.suffix.lower() == ".json" else self.text()
        try:
            target.write_text(content, encoding="utf-8")
        except OSError as exc:
            return f"Couldn't save {target.name}: {exc.strerror or exc}"
        return f"Saved the snapshot to {target}"

    # ---- firmware (H-DIAG-4) --------------------------------------------------------------------------------

    def check_firmware(self) -> None:
        self._firmware_asked += 1
        asked = self._firmware_asked
        if not self._session_open():
            self.firmware, self.firmware_note = None, NO_SESSION
            self.changed.emit()
            return

        def answered(firmware: Firmware) -> None:
            if asked == self._firmware_asked:
                self.firmware, self.firmware_note = firmware, ""
                self.changed.emit()

        def failed(error: ApiError) -> None:
            if asked == self._firmware_asked:
                self.firmware, self.firmware_note = None, f"Couldn't read the firmware: {error.message}"
                self.changed.emit()

        self._port.firmware(self._state.position).then(answered, failed)

    @property
    def can_refresh(self) -> Allowed:
        return can_refresh_firmware(situation(self._state, self._config))

    @property
    def refreshing(self) -> bool:
        current = self._runs.current
        return current is not None and current.kind == FIRMWARE_REFRESH and not current.done

    def refresh_firmware(self) -> None:
        allowed = self.can_refresh
        if not allowed.ok:
            self._status.set(allowed.why_not)
            return
        position = self._state.position
        self._runs.start(Activity(FIRMWARE_REFRESH, "Refreshing the firmware"),
                         lambda: self._port.refresh_firmware(position), lambda _: self.check_firmware())

    # ---- modules (H-DIAG-3) ---------------------------------------------------------------------------------

    def _load_modules(self, activity: Activity) -> None:
        self._modules_for = activity.activity_id
        self.modules_run = activity.title
        self.modules, self.modules_note = (), "Reading the modules…"     # not the last run's under this title
        self.changed.emit()

        def answered(modules: Tuple[ImportedModule, ...]) -> None:
            if self._modules_for == activity.activity_id:
                self.modules = modules
                self.modules_note = "" if modules else "The run's test code imported nothing"
                self.changed.emit()

        def failed(error: ApiError) -> None:
            if self._modules_for == activity.activity_id:
                self.modules, self.modules_note = (), f"Couldn't read the modules: {error.message}"
                self.changed.emit()

        self._port.modules(activity.activity_id).then(answered, failed)

    # ---- following the station -------------------------------------------------------------------------------

    def _session_open(self) -> bool:
        facts = self._state.facts
        return facts is not None and facts.session is not None and facts.session.state == OPEN

    def _open_session(self) -> Optional[Tuple[int, int]]:
        if not self._session_open():
            return None
        return self._state.position, self._state.sessions_ended(self._state.position)

    def _on_state(self) -> None:
        session = self._open_session()
        if session != self._session:      # one opened or ended, or the window moved to another position
            self._session = session
            self.check_firmware()
            if self.taking:               # its answer would mix that session with what's shown now
                self.take()

    def _on_runs(self) -> None:
        current = self._runs.current
        if current is None or not current.done or not current.activity_id:
            return
        if current.kind in RUN_KINDS and current.activity_id != self._modules_for:
            self._load_modules(current)
            self.check_firmware()          # between runs: whether the firmware changed on disk
