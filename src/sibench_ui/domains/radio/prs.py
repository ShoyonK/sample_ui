"""PrsService (req 24): the chip family's PRS signals, active routes, apply and remove.

Routes aren't persisted (req 24 "No Persistence"); they're cleared when the DUT disconnects. Removing a
route records the register writes it stands for in History, like the original's prs_operation_performed.

Each DUT keeps its own signals and routes, like a tab: switching to DUT 2 and back shows DUT 1's routes again
(they're still routed on the hardware). They belong to one connection of the DUT (its DutSession), and go when it
ends; a reply that comes after that is dropped.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from sibench_ui.core.observable import Event
from sibench_ui.core.prs import channel_problem, DISABLE, FALLBACK_SIGNALS, fallback_signals, removal_ops
from sibench_ui.domains.automation.recorder import ActionRecorder
from sibench_ui.domains.history.service import WRITE, HistoryLog
from sibench_ui.domains.logs.service import LogService
from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError
from sibench_ui.gateway.port import RfPort
from sibench_ui.models.actions import Action
from sibench_ui.models.radio import Signal
from sibench_ui.models.station import PrsRoute, PrsSignalCatalog
from sibench_ui.shared.error_presenter import ErrorPresenter
from sibench_ui.state.station import DutSession, StationState

_CATEGORY: Dict[str, str] = {name: cat for cat, names in FALLBACK_SIGNALS.items() for name in names}


def prs_op(route: PrsRoute) -> Dict[str, Any]:
    """Req 24 "Action Format"."""
    return {"type": "prs_route", "signal": route.signal, "pin": route.pin, "channel": route.channel}


@dataclass
class _DutPrs:
    """One DUT's PRS state, for one connection of it."""
    session: Optional[DutSession] = None
    catalog: Optional[PrsSignalCatalog] = None
    signals: List[Signal] = field(default_factory=fallback_signals)
    routes: List[PrsRoute] = field(default_factory=list)
    loading: bool = False
    # asked once per connection: a failed load (the built-in list is used then) isn't asked again on every state
    # change, which sent rf.prs_signals and logged a warning on each status event
    attempted: bool = False


class PrsService:
    """PRS routing: the family's signals, the active routes, apply and remove. The properties are the selected
    DUT's; the built-in signal list and no routes while it isn't connected."""

    def __init__(self, gateway: RfPort, state: StationState, history: HistoryLog, actions: ActionRecorder,
                 errors: ErrorPresenter, log: LogService) -> None:
        self._gateway = gateway
        self._state = state
        self._history = history
        self._actions = actions
        self._errors = errors
        self._log = log
        self._duts: Dict[int, _DutPrs] = {}
        self.changed = Event()
        state.changed.connect(self._on_state)
        state.session_ended.connect(self._on_session_ended)
        self._on_state()

    def _shown(self) -> _DutPrs:
        session = self._state.session
        if session is None:
            return _DutPrs()   # not connected: the built-in list, no routes
        dut = self._duts.get(session.position)
        if dut is None or dut.session is not session:   # first look at this connection
            dut = self._duts[session.position] = _DutPrs(session)
        return dut

    @property
    def signals(self) -> List[Signal]:
        return self._shown().signals

    @property
    def catalog(self) -> Optional[PrsSignalCatalog]:
        return self._shown().catalog

    @property
    def routes(self) -> List[PrsRoute]:
        return self._shown().routes

    @property
    def source_text(self) -> str:
        """Req 24 "Family Indicator"."""
        catalog = self.catalog
        if catalog is None:
            return "Built-in signal list (connect a DUT to load its family's signals)"
        return f"{catalog.family.title()} · {catalog.module}"

    def _on_state(self, *_: object) -> None:
        """A DUT connecting, or a switch to another one: its family's signals, loaded once per connection."""
        dut = self._shown()
        if dut.session is not None and dut.catalog is None and not dut.loading and not dut.attempted:
            self.load_signals()
        self.changed.emit()

    def _on_session_ended(self, session: DutSession) -> None:
        """That DUT disconnected: its routes are gone from the hardware's point of view too (req 24)."""
        if self._duts.pop(session.position, None) is not None:
            self.changed.emit()

    def load_signals(self) -> Call[PrsSignalCatalog]:
        """The family's signals, categorized where the name is known; the built-in list if that fails."""
        dut = self._shown()
        position = self._state.position
        dut.loading = dut.attempted = True

        def loaded(catalog: PrsSignalCatalog) -> None:
            dut.loading = False
            if dut.session is None or not dut.session.active:   # that connection has ended since
                return
            names = [n for n in catalog.signals if n != DISABLE]
            dut.catalog = catalog
            dut.signals = [Signal(DISABLE)] + [Signal(n, _CATEGORY.get(n, "")) for n in names]
            self.changed.emit()   # lands on its own DUT, even if another one is shown now

        def failed(error: ApiError) -> None:
            dut.loading = False
            self._log.warning(f"Couldn't load PRS signals ({error.message}); using the built-in list")

        return self._gateway.prs_signals(position).then(loaded, failed)

    def problem(self, route: PrsRoute) -> Optional[str]:
        return channel_problem(route.pin, route.channel)

    def apply(self, route: PrsRoute) -> Call[None]:
        """A channel drives one pin and a pin shows one channel, so an older route using either is replaced."""
        position, dut = self._state.position, self._shown()

        def done(_: None) -> None:
            self._log.success(f"Routed {route.signal} to {route.pin} via PRS channel {route.channel} on DUT {position}")
            # into the list of the DUT (and connection) it was routed on, even if another DUT is shown now
            if dut.session is not None and dut.session.active:
                dut.routes = [r for r in dut.routes if r.channel != route.channel and r.pin != route.pin] + [route]
                self.changed.emit()

        return self._gateway.prs_route(position, route).then(
            done, lambda e: self._errors.present(e, "PRS route"))

    def remove(self, route: PrsRoute) -> Call[None]:
        """Disables the route; the register writes that stands for are recorded in History (req 24)."""
        position, dut = self._state.position, self._shown()

        def done(_: None) -> None:
            for register, field_name, value in removal_ops(route.pin, route.channel):
                self._history.record(WRITE, register, value, field_name=field_name)
            self._log.info(f"Removed PRS route {route.signal} from {route.pin} (channel {route.channel}) on DUT "
                           f"{position}")
            if dut.session is not None and dut.session.active:   # as in apply()
                dut.routes = [r for r in dut.routes if r != route]
                self.changed.emit()

        disable = PrsRoute(DISABLE, route.pin, route.channel)
        return self._gateway.prs_route(position, disable).then(
            done, lambda e: self._errors.present(e, "Remove PRS route"))

    def add_action(self, route: PrsRoute) -> Action:
        name = f"prs_{route.signal.lower()}_{route.pin.lower()}"
        return self._actions.add(name, [prs_op(route)])
