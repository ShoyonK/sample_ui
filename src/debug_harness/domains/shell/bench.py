"""BenchService: the two actions on the bench outside a run (REQUIREMENTS.md 6.8).

Open in SiBench (H-EXT-1) starts SiBench as a separate program on the session's position, doesn't wait for it, and
says whether it started and its process id. Disconnect DUT (H-EXT-2) closes the DUT connection after the user
confirmed and gave a reason; who, when and why go to the console and the harness's log as it's asked for, and
how it went once the station answers.
It's never used in place of cleanup: closing the session does that.
"""

from __future__ import annotations

import getpass
import logging
from typing import Callable, Set

from debug_harness.core.states import Allowed, can_disconnect_dut, can_open_sibench
from debug_harness.domains.console.service import ConsoleLog
from debug_harness.domains.setup.service import ConfigService
from debug_harness.domains.shell.situation import situation
from debug_harness.gateway.port import DutPort
from debug_harness.state.station import StationState
from debug_harness.state.status import StatusLine
from station_protocol.errors import ApiError

log = logging.getLogger("debug_harness")

Launch = Callable[[int], int]      # starts SiBench on a position; returns its process id, raises OSError


def current_user() -> str:
    try:
        return getpass.getuser()
    except (OSError, KeyError):     # no user name in the environment
        return "unknown user"


class BenchService:
    def __init__(self, dut: DutPort, state: StationState, config: ConfigService, console: ConsoleLog,
                 status: StatusLine, launch: Launch, user: Callable[[], str] = current_user) -> None:
        self._dut = dut
        self._state = state
        self._config = config
        self._console = console
        self._status = status
        self._launch = launch
        self._user = user
        self._disconnecting: Set[int] = set()     # positions whose disconnect hasn't been answered yet

    def bench_text(self) -> str:
        """The station, position and DUT an action acts on."""
        info = self._state.info
        session = self._state.session_config
        kind = session.dut_kind if session is not None else str(self._config.draft.get("dut_kind", ""))
        return f"{info.name if info else 'the station'}, position {self._state.position} ({kind.upper()})"

    @property
    def can_disconnect(self) -> Allowed:
        if self._state.position in self._disconnecting:
            return Allowed(False, "The DUT is being disconnected already")
        return can_disconnect_dut(situation(self._state, self._config))

    def disconnect(self, reason: str) -> str:
        """Disconnects the DUT; returns why it can't be asked for, or ""."""
        reason = " ".join(reason.split())
        if not reason:
            return "Say why the DUT is being disconnected"
        allowed = self.can_disconnect
        if not allowed.ok:
            return allowed.why_not
        position = self._state.position
        record = f"{self._user()} asked to disconnect the DUT on {self.bench_text()}: {reason}"
        self._console.write("warning", record)
        log.warning(record)
        self._disconnecting.add(position)

        def done(_: None) -> None:
            self._disconnecting.discard(position)
            self._status.set("DUT disconnected")
            self._console.write("info", f"The DUT on position {position} is disconnected")
            log.info("The DUT on position %s is disconnected", position)

        def failed(error: ApiError) -> None:
            self._disconnecting.discard(position)
            self._status.set(f"Couldn't disconnect the DUT: {error.message}")
            self._console.write("error", f"Disconnecting the DUT on position {position} failed: {error.message}")
            log.error("Disconnecting the DUT on position %s failed: %s", position, error.message)

        self._status.set("Disconnecting the DUT…")
        self._dut.disconnect_dut(position).then(done, failed)
        return ""

    @property
    def can_open_sibench(self) -> Allowed:
        return can_open_sibench(situation(self._state, self._config))

    def open_sibench(self) -> None:
        allowed = self.can_open_sibench
        if not allowed.ok:
            self._status.set(allowed.why_not)
            return
        position = self._state.position
        try:
            pid = self._launch(position)
        except OSError as exc:
            self._status.set(f"SiBench didn't start: {exc.strerror or exc}")
            return
        message = f"Started SiBench on position {position} (process {pid})"
        self._status.set(message)
        self._console.write("info", message)
        log.info(message)
