"""SessionService: opens and closes the debug session on the working position, and recovers it after a fault
(H-RUN-2, H-RUN-11). Each is an activity, shown in the run bar.

An open session's configuration (its condition, its DUT kind) is known for any open session on the working
position: the one this window opened it with, otherwise the station's (session.info), asked for once per session.
That covers a session another window opened, and one whose status arrived only after it finished opening here.

Quitting with a session open (H-RUN-13) winds it down first: a run this window started is cancelled, then the
session is closed, and only then may the window close. If cancelling or closing fails, quitting stops and says
why; the window stays open.
"""

from __future__ import annotations

from typing import Callable, Optional, Set, Tuple

from debug_harness.core.states import RUN_KINDS
from debug_harness.domains.run.service import Activity, RunService
from debug_harness.domains.setup.service import ConfigService
from debug_harness.gateway.port import DiagnosticsPort, SessionPort, SystemPort
from debug_harness.models.diagnostics import SessionInfo
from debug_harness.models.station import IDLE, OPEN
from debug_harness.state.station import StationState
from debug_harness.state.status import StatusLine
from station_protocol.errors import ApiError


class SessionService:
    def __init__(self, sessions: SessionPort, system: SystemPort, config: ConfigService, runs: RunService,
                 state: StationState, status: StatusLine, info: Optional[DiagnosticsPort] = None) -> None:
        self._sessions = sessions
        self._info = info
        self._config_asked: Set[str] = set()             # the sessions whose configuration was asked for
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
        state.changed.connect(self._adopt_config)
        runs.changed.connect(self._adopt_config)

    def open(self) -> None:
        config = self._config.config
        if config is None:
            self._status.set("Fix the configuration on Setup first")
            return
        self._runs.start(Activity("session_open", "Opening the session"),
                         lambda: self._sessions.open_session(config),
                         lambda a: self._state.set_session_config(config.position, config) if a.ok else None)

    def _adopt_config(self) -> None:
        """Asks the station what the working position's open session was opened with, when this window doesn't
        know: never while this window is opening one (it pins its own when that's done)."""
        position, facts = self._state.position, self._state.facts
        if self._info is None or facts is None or facts.session is None or facts.session.state != OPEN:
            return
        session_id = facts.session.session_id
        current = self._runs.current
        if (not session_id or session_id in self._config_asked or self._state.session_config is not None
                or (current is not None and current.kind == "session_open" and not current.done)):
            return
        self._config_asked.add(session_id)

        def answered(info: SessionInfo) -> None:
            self._state.adopt_session_config(position, session_id, info.config)

        # unanswered, the window goes on without it: runs in the session use Setup's configuration, as before
        self._info.session_info(position).then(answered, lambda error: None)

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
