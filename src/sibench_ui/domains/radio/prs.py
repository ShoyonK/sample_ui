"""PrsService (req 24): the chip family's PRS signals, active routes, apply and remove.

Routes aren't persisted (req 24 "No Persistence"); they're cleared when the DUT disconnects. Removing a
route records the register writes it stands for in History, like the original's prs_operation_performed.
"""

from __future__ import annotations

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
from sibench_ui.state.station import StationState

_CATEGORY: Dict[str, str] = {name: cat for cat, names in FALLBACK_SIGNALS.items() for name in names}


def prs_op(route: PrsRoute) -> Dict[str, Any]:
    """Req 24 "Action Format"."""
    return {"type": "prs_route", "signal": route.signal, "pin": route.pin, "channel": route.channel}


class PrsService:
    """PRS routing on the selected DUT: the family's signals, the active routes, apply and remove."""

    def __init__(self, gateway: RfPort, state: StationState, history: HistoryLog, actions: ActionRecorder,
                 errors: ErrorPresenter, log: LogService) -> None:
        self._gateway = gateway
        self._state = state
        self._history = history
        self._actions = actions
        self._errors = errors
        self._log = log
        self.signals: List[Signal] = fallback_signals()
        self.catalog: Optional[PrsSignalCatalog] = None
        self.routes: List[PrsRoute] = []
        self.changed = Event()
        self._shown = state.position if state.connected else 0   # the connected DUT these signals are for
        state.changed.connect(self._on_state)

    @property
    def source_text(self) -> str:
        """Req 24 "Family Indicator"."""
        if self.catalog is None:
            return "Built-in signal list (connect a DUT to load its family's signals)"
        return f"{self.catalog.family.title()} · {self.catalog.module}"

    def _on_state(self, *_: object) -> None:
        """A DUT connecting, disconnecting or a switch to another one: its family's signals, not the last one's."""
        shown = self._state.position if self._state.connected else 0
        if shown == self._shown:
            return
        if self._shown:
            self.routes, self.catalog, self.signals = [], None, fallback_signals()
            self.changed.emit()
        self._shown = shown
        if shown:
            self.load_signals()

    def load_signals(self) -> Call[PrsSignalCatalog]:
        """The family's signals, categorized where the name is known; the built-in list if that fails."""
        position = self._state.position

        def loaded(catalog: PrsSignalCatalog) -> None:
            if position != self._shown:   # for a DUT the user has since left
                return
            names = [n for n in catalog.signals if n != DISABLE]
            self.catalog = catalog
            self.signals = [Signal(DISABLE)] + [Signal(n, _CATEGORY.get(n, "")) for n in names]
            self.changed.emit()

        def failed(error: ApiError) -> None:
            self._log.warning(f"Couldn't load PRS signals ({error.message}); using the built-in list")

        return self._gateway.prs_signals(position).then(loaded, failed)

    def problem(self, route: PrsRoute) -> Optional[str]:
        return channel_problem(route.pin, route.channel)

    def apply(self, route: PrsRoute) -> Call[None]:
        """A channel drives one pin and a pin shows one channel, so an older route using either is replaced."""
        position = self._state.position

        def done(_: None) -> None:
            self._log.success(f"Routed {route.signal} to {route.pin} via PRS channel {route.channel} on DUT {position}")
            # The reply can come after a switch to another DUT: its route then isn't added to that DUT's list
            if position == self._shown:
                self.routes = [r for r in self.routes if r.channel != route.channel and r.pin != route.pin] + [route]
                self.changed.emit()

        return self._gateway.prs_route(position, route).then(
            done, lambda e: self._errors.present(e, "PRS route"))

    def remove(self, route: PrsRoute) -> Call[None]:
        """Disables the route; the register writes that stands for are recorded in History (req 24)."""
        position = self._state.position

        def done(_: None) -> None:
            for register, field_name, value in removal_ops(route.pin, route.channel):
                self._history.record(WRITE, register, value, field_name=field_name)
            self._log.info(f"Removed PRS route {route.signal} from {route.pin} (channel {route.channel}) on DUT "
                           f"{position}")
            if position == self._shown:   # as in apply(): another DUT's list isn't touched
                self.routes = [r for r in self.routes if r != route]
                self.changed.emit()

        disable = PrsRoute(DISABLE, route.pin, route.channel)
        return self._gateway.prs_route(position, disable).then(
            done, lambda e: self._errors.present(e, "Remove PRS route"))

    def add_action(self, route: PrsRoute) -> Action:
        name = f"prs_{route.signal.lower()}_{route.pin.lower()}"
        return self._actions.add(name, [prs_op(route)])
