"""StartupService: when the app starts, the window asks which DUT position to work on, then opens a session there
with the configuration on Setup, so the DUT is connected and the instruments are checked while the rest of the
window loads (H-RUN-14).

Connect sets Setup's position, then waits until the station has answered and the DUT config for that position has
arrived: only then is it known whether a session can open. If one can, it opens as Open session does (the Run page
shows its progress). If not, nothing is opened and the status line says why; a configuration with errors takes
the user to Setup. Nothing is tried again by itself (H-RUN-12): Open session is the way to try again. Not now
leaves the window as it was, with no session.
"""

from __future__ import annotations

from bench_kit.observable import Event
from debug_harness.core import states
from debug_harness.domains.setup.service import ConfigService
from debug_harness.domains.shell.connection import ConnectionService
from debug_harness.domains.shell.session import SessionService
from debug_harness.domains.shell.situation import situation
from debug_harness.models.config import POSITIONS
from debug_harness.models.station import IDLE
from debug_harness.state.station import StationState
from debug_harness.state.status import StatusLine

ASKING, WAITING = "asking", "waiting"


class StartupService:
    def __init__(self, config: ConfigService, sessions: SessionService, state: StationState,
                 status: StatusLine) -> None:
        self.changed = Event()
        self.needs_setup = Event()      # the configuration has errors: the window shows Setup
        self._config = config
        self._sessions = sessions
        self._state = state
        self._status = status
        self.step = ""                  # "", ASKING or WAITING
        self.position = state.position
        self.error = ""
        self._answered = False          # the station has answered since the app started
        config.changed.connect(self._advance)
        state.changed.connect(self._on_state)

    def watch(self, connection: ConnectionService) -> None:
        """Hears the station answer. Connected after ConfigService.start, so the DUT config is being fetched again
        by the time this hears it."""
        connection.connected.connect(self._on_connected)

    def ask(self) -> None:
        """Shows the question, with the position used last time chosen."""
        self.step, self.position, self.error = ASKING, self._state.position, ""
        self.changed.emit()

    def choose(self, position: int) -> None:
        if self.step == ASKING and position in POSITIONS and position != self.position:
            self.position, self.error = position, ""
            self.changed.emit()

    def connect(self) -> None:
        if self.step != ASKING:
            return
        if self.position != self._state.position:
            self._config.set_field("position", self.position)
            if self._state.position != self.position:        # it can't change now: the question stays
                self.error = self._config.position_locked or f"Position {self.position} can't be used now"
                self.changed.emit()
                return
        self.step, self.error = WAITING, ""
        self.changed.emit()
        self._advance()

    def not_now(self) -> None:
        if self.step:
            self.step, self.error = "", ""
            self.changed.emit()

    def describe(self, position: int) -> str:
        """What the station says about a position, so the user can tell a free one from one in use."""
        if not self._state.connected:
            return "The station hasn't answered yet"
        facts = self._state.facts_for(position)
        if facts is None:
            return "The station hasn't said how it is yet"
        if facts.fault:
            return f"Has a fault ({facts.fault}): it has to be recovered before a session can open"
        if facts.session is not None:
            return "A session is already open on it"
        if facts.activity != IDLE:
            return "Busy"
        return "Free, with the DUT connected" if facts.dut_connected else "Free"

    def _on_connected(self) -> None:
        self._answered = True
        self._advance()

    def _on_state(self) -> None:
        if self.step == ASKING:
            self.changed.emit()         # the positions' descriptions follow the station
        self._advance()

    def _advance(self) -> None:
        if self.step != WAITING or not self._ready():
            return
        self.step = ""
        self.changed.emit()
        allowed = states.can_open_session(situation(self._state, self._config))
        position = self._state.position
        if allowed.ok:
            self._sessions.open()       # the Run page shows its progress
        elif self._config.config is None:
            self._status.set(f"No session opened on position {position}: fix the configuration on Setup, then "
                             "use Open session")
            self.needs_setup.emit()
        else:
            self._status.set(f"No session opened on position {position}: {_lower(allowed.why_not)}")

    def _ready(self) -> bool:
        """The station has answered, and the DUT config for the position has arrived (or failed)."""
        return self._answered and self._state.facts is not None and not self._config.layout_pending


def _lower(text: str) -> str:
    return text[:1].lower() + text[1:]
