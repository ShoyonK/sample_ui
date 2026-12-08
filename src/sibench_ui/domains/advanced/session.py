"""PythonSession: the one station-side Python namespace the console and custom functions share (req 15, 20).

It opens lazily on the first run, follows the selected DUT position, and ends when that DUT disconnects
(the station drops it then too). `ended` says why, so the console can tell the user their variables are gone.
"""

from __future__ import annotations

from typing import Callable, Optional, TypeVar

from sibench_ui.core.observable import Event
from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError, ErrorCode
from sibench_ui.gateway.port import AdvancedPort
from sibench_ui.state.station import DutSession, StationState

T = TypeVar("T")


class PythonSession:
    """The shared station-side Python session (see the module docstring)."""
    def __init__(self, gateway: AdvancedPort, state: StationState) -> None:
        self._gateway = gateway
        self._state = state
        self.session_id = ""
        self.position = 0
        self._opening: Optional[Call[str]] = None
        self._opening_position = 0
        self.ended = Event()    # (reason)
        state.changed.connect(self._on_state)
        # A connect over a connected DUT (another board) keeps it connected, so _on_state doesn't see it: the
        # session's variables belong to the old connection
        state.session_ended.connect(self._on_session_ended)

    @property
    def open(self) -> bool:
        return bool(self.session_id)

    def ensure(self) -> Call[str]:
        """The session id: the open session on the selected DUT, the open already in flight, or a new one."""
        if self.session_id and self.position == self._state.position:
            return Call.succeeded(self.session_id)
        position = self._state.position
        if self._opening is not None and self._opening.pending and self._opening_position == position:
            return self._opening
        opening: Call[str] = Call()
        connection = self._state.session_for(position)

        def opened(session_id: str) -> None:
            # dropped, replaced, or the DUT switched, disconnected or was connected again while it was opening
            if (self._opening is not opening or position != self._state.position
                    or not self._state.facts_for(position).dut_connected
                    or self._state.session_for(position) is not connection):
                if self._opening is opening:
                    self._opening = None
                self._gateway.console_close(session_id)
                opening.reject(ApiError(ErrorCode.WRONG_STATE, f"Switched away from DUT {position}"))
                return
            self.session_id, self.position = session_id, position
            opening.resolve(session_id)

        self._opening, self._opening_position = opening, position
        self._gateway.console_open(position).then(opened, opening.reject)
        return opening

    def with_session(self, run: Callable[[str], Call[T]]) -> Call[T]:
        """Runs `run(session_id)`, reopening once if the station says the session has ended."""
        out: Call[T] = Call()
        position = self._state.position
        connection = self._state.session_for(position)   # the board the code was meant for

        def attempt(retry: bool) -> None:
            def ran(sid: str) -> None:
                def failed(error: ApiError) -> None:
                    if retry and error.code == ErrorCode.NOT_FOUND and "session_id" in error.data:
                        # Only the session this call used ended. By now it may have been replaced, e.g. by the
                        # other DUT's after a switch: dropping that one lost its variables and leaked it.
                        if self.session_id == sid:
                            self._drop("The session ended on the station; started a new one "
                                       "(earlier variables are gone)")
                        attempt(False)
                    else:
                        out.reject(error)
                run(sid).then(out.resolve, failed)
            # The retry opens a session on the selected DUT: after a switch that's another DUT's, and a caller
            # that names its DUT (a custom function) would send that session's id with its own position
            if self._state.position != position:
                out.reject(ApiError(ErrorCode.WRONG_STATE, f"Switched away from DUT {position}"))
                return
            # ...nor on another board in the same position: connected again meanwhile, the retry ran it there
            if connection is not None and not connection.active:
                out.reject(ApiError(ErrorCode.WRONG_STATE, f"DUT {position} was connected again"))
                return
            self.ensure().then(ran, out.reject)

        attempt(True)
        return out

    def restart(self) -> None:
        """Closes the session; the next run opens a fresh one with no variables."""
        if self.session_id:
            self._gateway.console_close(self.session_id)
        self._drop("Session restarted; variables cleared")

    def _drop(self, reason: str) -> None:
        had = bool(self.session_id)
        self.session_id, self.position, self._opening = "", 0, None
        if had:
            self.ended.emit(reason)

    def _on_session_ended(self, session: DutSession) -> None:
        if not self.session_id or session.position != self.position:
            return
        if not self._state.facts_for(self.position).dut_connected:   # a disconnect: the station dropped it
            self._drop(f"DUT {self.position} disconnected; the session ended and its variables are gone")
            return
        self._gateway.console_close(self.session_id)
        self._drop(f"DUT {self.position} was connected again; a new session starts on the next run")

    def _on_state(self) -> None:
        if not self.session_id:
            return
        if not self._state.facts_for(self.position).dut_connected:
            self._drop(f"DUT {self.position} disconnected; the session ended and its variables are gone")
        elif self._state.position != self.position:
            self._gateway.console_close(self.session_id)
            self._drop(f"Switched to DUT {self._state.position}; a new session starts on the next run")
