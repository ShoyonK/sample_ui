"""StationState: what the station says about the bench, for the DUT position the GUI is looking at.

Facts per position, chips, instruments, the connecting flag and the requires checks built on them. Pure Python
(no Qt) so services can use it; StateViewModel mirrors it for QML. Selection, preferences and the status line
are separate stores (state/selection.py, state/preferences.py, state/status.py) with their own events.

Each connection of a DUT is a DutSession with its own epoch. Comparing positions can't tell an old connection from
a new one: if DUT 1 drops and reconnects (maybe with another board) while a confirmation or a call is out, the
position still matches. Whatever belongs to one connection holds its session and checks `session.active` before
acting; every way a connection ends (a disconnect you asked for, one the station detected, or a status saying the
DUT is gone) ends the session in one place, here.
"""

from __future__ import annotations

from typing import Callable, Dict, List, Optional

from sibench_ui.core.observable import Event
from sibench_ui.core.requires import check_requires
from sibench_ui.models.facts import InstrumentFacts, PositionFacts
from sibench_ui.models.registers import ChipInfo
from sibench_ui.models.station import StationStatus


class DutSession:
    """One connection of the DUT at `position`, from connect until it ends. `epoch` counts the position's
    connections, so two sessions of one position never compare equal."""

    def __init__(self, position: int, epoch: int) -> None:
        self.position = position
        self.epoch = epoch
        self.active = True
        self.end_reason = ""
        self._on_end: List[Callable[[str], None]] = []

    def on_end(self, fn: Callable[[str], None]) -> None:
        """Runs fn(reason) once when the session ends; at once if it already has."""
        if self.active:
            self._on_end.append(fn)
        else:
            fn(self.end_reason)

    def end(self, reason: str) -> None:
        if not self.active:
            return
        self.active, self.end_reason = False, reason
        callbacks, self._on_end = self._on_end, []
        for fn in callbacks:
            fn(reason)

    def __repr__(self) -> str:
        return f"DutSession(DUT {self.position}, epoch {self.epoch}{'' if self.active else ', ended'})"


class StationState:
    """See the module docstring. `position` is the DUT position the GUI shows."""

    def __init__(self, position: int = 1, backend_label: str = "") -> None:
        self.position = position or 1
        self.backend_label = backend_label
        self.release_id = ""
        self.protocol: Optional[int] = None
        self.connecting = False
        self._facts: Dict[int, PositionFacts] = {}
        self.instruments: List[InstrumentFacts] = []
        self._chips: Dict[int, ChipInfo] = {}
        self._sessions: Dict[int, DutSession] = {}   # the live connection of each connected position
        self._epochs: Dict[int, int] = {}

        self.changed = Event()              # facts, chips, instruments, connecting, position
        self.disconnected = Event()         # (position, cause, detected_by): a detected loss (recovery dialog)
        self.position_changed = Event()     # (position)
        self.session_started = Event()      # (DutSession)
        self.session_ended = Event()        # (DutSession)

    # ---- facts -------------------------------------------------------------

    @property
    def facts(self) -> PositionFacts:
        return self.facts_for(self.position)

    @property
    def connected(self) -> bool:
        return self.facts.dut_connected

    @property
    def chip(self) -> Optional[ChipInfo]:
        return self._chips.get(self.position)

    def chip_for(self, position: int) -> Optional[ChipInfo]:
        return self._chips.get(position)

    # ---- connections -------------------------------------------------------

    @property
    def session(self) -> Optional[DutSession]:
        """The selected DUT's live connection, or None while it isn't connected."""
        return self._sessions.get(self.position)

    def session_for(self, position: int) -> Optional[DutSession]:
        return self._sessions.get(position)

    def _begin(self, position: int) -> None:
        if position in self._sessions:
            return
        epoch = self._epochs.get(position, 0) + 1
        self._epochs[position] = epoch
        session = DutSession(position, epoch)
        self._sessions[position] = session
        self.session_started.emit(session)

    def _end(self, position: int, reason: str) -> None:
        session = self._sessions.pop(position, None)
        if session is not None:
            session.end(reason)
            self.session_ended.emit(session)

    def apply_status(self, status: StationStatus) -> None:
        """Takes a sys.status snapshot (or status event): replaces the facts it lists and every instrument."""
        self.release_id = status.release_id
        for facts in status.positions:
            self._facts[facts.position] = facts
            if facts.dut_connected:
                self._begin(facts.position)   # e.g. connected before SiBench started, or by another client
            else:
                self._end(facts.position, f"DUT {facts.position} isn't connected any more")
        self.instruments = list(status.instruments)
        self.changed.emit()

    def set_chip(self, position: int, chip: Optional[ChipInfo], over: Optional[DutSession] = None) -> None:
        """A connect answered with the chip, or a disconnect cleared it.

        Args:
            over: The DUT's session when the connect was sent (`session_for` then), or None if it wasn't connected.
        """
        if chip is None:
            self._chips.pop(position, None)
        else:
            self._chips[position] = chip
            # Connect stays enabled while a DUT is connected, and the station allows it (dut.connect only
            # requires no_fault): connecting again, e.g. after swapping the board, is a new connection, so the
            # old one's confirmations, reads and routes must not carry over to it. Only the session from before
            # the connect ends: the station's status event can arrive before this reply and begin the new
            # connection's session, and ending that one too gave every connect two sessions, the first cut short.
            if over is not None and self._sessions.get(position) is over:
                self._end(position, f"DUT {position} was connected again")
            # the connect succeeded, so the DUT is connected even if the status saying so hasn't come yet
            self._facts.setdefault(position, PositionFacts(position)).dut_connected = True
            self._begin(position)
        self.changed.emit()

    def learn_chip(self, position: int, chip: ChipInfo, session: DutSession) -> None:
        """The chip of a DUT connected without our connect (dut.info), if that connection is still the one. It
        replaces a chip already known: that one is from an earlier connection, maybe of another board."""
        if self._sessions.get(position) is session and self._chips.get(position) != chip:
            self._chips[position] = chip
            self.changed.emit()

    def set_connecting(self, connecting: bool) -> None:
        self.connecting = connecting
        self.changed.emit()

    def set_position(self, position: int) -> None:
        if position != self.position:
            self.position = position
            self.position_changed.emit(position)
            self.changed.emit()

    def mark_disconnected(self, position: int, cause: str, detected_by: str) -> None:
        """A dut.disconnected event: clears what a disconnect resets and tells `disconnected` listeners."""
        self._reset_dut(position, f"DUT {position} disconnected ({cause})")
        self.disconnected.emit(position, cause, detected_by)
        self.changed.emit()

    def mark_released(self, position: int) -> None:
        """The user's dut.disconnect succeeded: clears what a disconnect resets (its session ends too)."""
        self._reset_dut(position, f"DUT {position} was disconnected")
        self.changed.emit()

    def _reset_dut(self, position: int, reason: str) -> None:
        """What the station resets on any disconnect (docs/STATION_API.md); the next sys.status confirms it."""
        facts = self._facts.setdefault(position, PositionFacts(position))
        facts.dut_connected = False
        facts.phy = None
        facts.watching = False
        self._end(position, reason)   # after the facts: what listens sees the DUT already gone

    def facts_for(self, position: int) -> PositionFacts:
        return self._facts.get(position) or PositionFacts(position)

    def missing(self, method: str, instrument_id: Optional[str] = None) -> List[str]:
        """The requires tags `method` lacks right now on the selected position; empty means it may be called."""
        return check_requires(method, self.facts, self.instruments, instrument_id)

    def can(self, method: str, instrument_id: Optional[str] = None) -> bool:
        return not self.missing(method, instrument_id)

    def instrument(self, kind: str) -> Optional[InstrumentFacts]:
        """The bench's instrument of that kind: the first connected one, else the first one listed."""
        of_kind = [i for i in self.instruments if i.kind == kind]
        return next((i for i in of_kind if i.connected), of_kind[0] if of_kind else None)
