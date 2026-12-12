"""SessionService: opens and closes the debug session on the working position, and recovers it after a fault
(H-RUN-2, H-RUN-11). Each is an activity shown on the Run page.

Quitting with a session open (H-RUN-13) winds it down first: a run this window started is cancelled, then the
session is closed, and only then may the window close. If cancelling or closing fails, quitting stops and says
why; the window stays open.
"""

from __future__ import annotations

from typing import Callable, Optional, Tuple

from debug_harness.core.states import RUN_KINDS
from debug_harness.domains.run.service import Activity, RunService
from debug_harness.domains.setup.service import ConfigService
from debug_harness.gateway.port import SessionPort, SystemPort
from debug_harness.models.station import IDLE, OPEN
from debug_harness.state.station import StationState
from debug_harness.state.status import StatusLine
from station_protocol.errors import ApiError


class SessionService:
    def __init__(self, sessions: SessionPort, system: SystemPort, config: ConfigService, runs: RunService,
                 state: StationState, status: StatusLine) -> None:
        self._sessions = sessions
        self._system = system
        self._config = config
        self._runs = runs
        self._state = state
        self._status = status
        self._quit: Optional[Tuple[Callable[[], None], Callable[[str], None]]] = None
        self._quit_abort: Optional[Activity] = None     # the run cancelled for quitting
        self._quit_closing = False                       # the close for quitting was asked for
        state.changed.connect(self._wind_down)
        runs.changed.connect(self._wind_down)

    def open(self) -> None:
        config = self._config.config
        if config is None:
            self._status.set("Fix the configuration on Setup first")
            return
        self._runs.start(Activity("session_open", "Opening the session"),
                         lambda: self._sessions.open_session(config),
                         lambda a: self._state.set_session_config(config.position, config) if a.ok else None)

    def close(self) -> None:
        position = self._state.position
        self._runs.start(Activity("session_close", "Closing the session"),
                         lambda: self._sessions.close_session(position),
                         lambda a: self._state.set_session_config(position, None) if a.ok else None)

    @property
    def must_wind_down(self) -> bool:
        """Closing the window now would leave a session open, or a run of this window going."""
        facts = self._state.facts
        return (facts is not None and facts.session is not None) or self._runs.active

    def wind_down(self, done: Callable[[], None], failed: Callable[[str], None]) -> None:
        """Cancels this window's run, closes the session, then calls done(); failed(why) if that can't happen."""
        self._quit, self._quit_abort, self._quit_closing = (done, failed), None, False
        self._wind_down()

    def stop_winding_down(self) -> None:
        self._quit = None

    def _wind_down(self) -> None:
        if self._quit is None:
            return
        done, failed = self._quit
        current = self._runs.current
        if self._runs.active:
            assert current is not None
            if current.kind in RUN_KINDS:
                if self._quit_abort is not current:
                    self._quit_abort = current
                    self._runs.abort()
                elif not current.abort_requested:      # the abort was refused
                    self._quit = None
                    failed("Couldn't cancel the running test")
            return
        if self._quit_closing and current is not None and current.kind == "session_close" and not current.ok:
            self._quit = None
            failed(f"Couldn't close the session: {current.error or 'it failed'}")
            return
        facts = self._state.facts
        if facts is None or facts.session is None:
            self._quit = None
            done()
        elif facts.session.state == OPEN and facts.activity == IDLE and not self._quit_closing:
            self._quit_closing = True       # set first: the close's own changes come back here at once
            self.close()

    def recover(self) -> None:
        """After the user confirmed (H-RUN-11). Once at a time: a second click while one is on its way does nothing."""
        if self._state.recovering:
            return
        self._state.set_recovering(True)
        self._status.set("Recovering…")

        def done(_: None) -> None:
            self._state.set_recovering(False)
            self._status.set("Recovered: open a session to continue")

        def failed(error: ApiError) -> None:
            self._state.set_recovering(False)
            self._status.set(f"Recovery failed: {error.message}")

        self._system.recover(self._state.position).then(done, failed)
