"""Watch list (req 18): live values over a registers.watch subscription, persisted in the original format.

Each DUT position has its own watch list, like a browser tab: its rows, values, trends and subscription. The page
shows the selected DUT's; switching DUT shows the other one's and leaves this one's as it was (paused: see
ServiceContainer._position_changed). Each DUT's names are saved (stores/formats.py OTHER_DUTS), so a DUT with a
smaller chip never touches another DUT's list.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from sibench_ui.core.observable import Event
from sibench_ui.domains.monitoring.saved_list import SavedList
from sibench_ui.domains.monitoring.subscription import WATCH_MAX_S, WATCH_MIN_S, WatchSubscription
from sibench_ui.domains.registers.catalog import RegisterCatalog
from sibench_ui.domains.registers.service import RegisterService
from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError, ErrorCode
from sibench_ui.gateway.port import RegistersPort
from sibench_ui.models.registers import FieldDef, RegisterDef
from sibench_ui.models.station import ReadManyItem, WatchValues
from sibench_ui.shared.error_presenter import ErrorPresenter
from sibench_ui.state.station import DutSession, StationState
from sibench_ui.stores.formats import read_other_duts, read_watch_list, write_watch_list
from sibench_ui.stores.json_store import JsonStore

TREND_POINTS = 20


def clamp_interval(interval_s: float) -> float:
    """An interval registers.watch accepts."""
    return max(WATCH_MIN_S, min(WATCH_MAX_S, interval_s))


@dataclass
class WatchItem:
    """One watched register or field: its latest value, whether the last update changed it, and a short trend."""
    name: str
    register: RegisterDef
    field: Optional[FieldDef]
    value: Optional[int] = None
    changed: bool = False
    changed_at: Optional[float] = None
    trend: List[int] = field(default_factory=list)

    def raw(self, register_value: int) -> int:
        return self.field.extract(register_value) if self.field else register_value


@dataclass
class _WatchDesk:
    """One DUT's watch list: its rows and its registers.watch subscription."""
    position: int
    list: SavedList[WatchItem]
    sub: WatchSubscription


class WatchService:
    """The watch lists (see the module docstring). Everything without a position acts on the selected DUT's."""

    def __init__(self, gateway: RegistersPort, state: StationState, catalog: RegisterCatalog,
                 registers: RegisterService, store: JsonStore, errors: ErrorPresenter,
                 clock: Callable[[], float] = time.time) -> None:
        self._gateway = gateway
        self._state = state
        self._catalog = catalog
        self._registers = registers
        self._store = store
        self._clock = clock
        self._errors = errors
        self._desks: Dict[int, _WatchDesk] = {}
        self._saved: Dict[int, List[str]] = {}   # names from the file, for DUTs without a desk yet
        self.interval_s = 1.0
        self._read_file()
        self.updated = Event()
        gateway.events.connect(self._on_event)
        catalog.loaded.connect(self._resolve_saved)
        registers.value_changed.connect(self._on_register_value)
        # Every way a DUT's connection ends (a disconnect you asked for, one the station detected, a status
        # showing it gone, connecting it again) ends its session; listening to the events one by one missed some.
        state.session_ended.connect(self._on_session_ended)
        state.position_changed.connect(lambda *_: self.updated.emit())   # the page shows the other DUT's list

    def _read_file(self) -> None:
        raw = self._store.load()
        names, interval = read_watch_list(raw)
        self.interval_s = clamp_interval(interval)   # one refresh rate for every DUT's list
        self._saved = {1: names, **read_other_duts(raw)}

    def _desk(self, position: int) -> _WatchDesk:
        desk = self._desks.get(position)
        if desk is None:
            items: SavedList[WatchItem] = SavedList(self._catalog, self._saved.get(position, []), self._make_item,
                                                    position=position)
            desk = _WatchDesk(position, items, WatchSubscription(self._gateway, position, self._errors))
            self._desks[position] = desk
            items.resolve()   # its tree may be loaded already
        return desk

    @property
    def _shown(self) -> _WatchDesk:
        return self._desk(self._state.position)

    def reload(self) -> None:
        self.stop_all()
        self._read_file()
        for position, desk in self._desks.items():
            desk.list.reset(self._saved.get(position, []))
            desk.list.resolve()
        self.updated.emit()

    @property
    def items(self) -> List[WatchItem]:
        return self._shown.list.items

    @property
    def missing(self) -> List[str]:
        """The selected DUT's saved names its chip doesn't have (kept, shown as unavailable)."""
        return self._shown.list.missing

    @property
    def saved_names(self) -> List[str]:
        return self._shown.list.names

    @property
    def live(self) -> bool:
        return self._shown.sub.active

    def _resolve_saved(self) -> None:
        # only the list of the DUT whose tree just loaded resolves (SavedList checks the position)
        desk = self._desks.get(self._catalog.position) if self._catalog.position else None
        if desk is not None and desk.list.resolve():
            self.updated.emit()

    def _make_item(self, full_name: str, reg: RegisterDef, fdef: Optional[FieldDef]) -> WatchItem:
        """A new row, showing the register's last read value when there is one."""
        cached = self._registers.cached(reg.full_name)
        seed = None if cached is None else (fdef.extract(cached) if fdef else cached)
        return WatchItem(full_name, reg, fdef, seed)

    def add(self, full_name: str) -> bool:
        added = self._shown.list.add(full_name)
        if added:
            self._save()
            if self.live:
                self.start(self.interval_s)
        return added

    def remove(self, full_name: str) -> None:
        self._shown.list.remove(full_name)
        self._save()
        if self.live:
            self.start(self.interval_s) if self.items else self.stop()

    def clear(self) -> None:
        self._shown.list.clear()
        self.stop()
        self._save()

    def set_interval(self, interval_s: float) -> None:
        self.interval_s = clamp_interval(interval_s)
        self._save()
        if self.live:
            self.start()

    def start(self, interval_s: Optional[float] = None) -> Call[str]:
        if interval_s is not None:
            self.interval_s = clamp_interval(interval_s)
        desk = self._shown
        names = sorted({i.register.full_name for i in desk.list.items})
        if not names:   # nothing on this chip to watch (every saved name may be another board's)
            return Call.succeeded("")
        call = desk.sub.start(names, self.interval_s, f"Watch list (DUT {desk.position})")
        self.updated.emit()   # live from now, while the start is out
        call.then(lambda _: self.updated.emit(), lambda _: self.updated.emit())
        return call

    def stop(self) -> None:
        self._shown.sub.stop()
        self.updated.emit()

    def stop_except(self, position: int) -> bool:
        """Stops every DUT's watch but `position`'s (a DUT switch). Returns whether one was running."""
        running = [d for p, d in self._desks.items() if p != position and d.sub.active]
        for desk in running:
            desk.sub.stop()
        if running:
            self.updated.emit()
        return bool(running)

    def stop_all(self) -> None:
        """Stops every DUT's watch (on exit, or before rereading the file)."""
        for desk in self._desks.values():
            desk.sub.stop()
        self.updated.emit()

    def subscription_ids(self) -> List[str]:
        """The station watches held, every DUT's (the chaos checks compare them with the station's)."""
        return [d.sub.sub_id for d in self._desks.values() if d.sub.sub_id]

    def _on_session_ended(self, session: DutSession) -> None:
        """Only that DUT's watch ends; another DUT's keeps running on the station."""
        desk = self._desks.get(session.position)
        still_connected = self._state.facts_for(session.position).dut_connected
        if desk is not None and desk.sub.connection_ended(still_connected):
            self.updated.emit()

    def refresh_once(self) -> Call:
        desk, session = self._shown, self._state.session
        names = sorted({i.register.full_name for i in desk.list.items})
        if not names:
            return Call.succeeded([])

        def apply(items: List[ReadManyItem]) -> None:
            if session is not None and not session.active:   # the old connection's values (maybe another board)
                return
            now = self._clock()
            for item in items:
                if item.value is not None:
                    self._apply(desk, item.name, item.value, now)
            self.updated.emit()

        return self._gateway.read_many(desk.position, names).then(
            apply, lambda e: self._errors.present(e, "Refresh watch list"))

    def write(self, full_name: str, value: int) -> Call:
        """Writes a watched register or field (through RegisterService, so it's confirmed and recorded)."""
        item = self._shown.list.get(full_name)
        if item is None:
            return Call.failed(ApiError(ErrorCode.NOT_FOUND, f"{full_name} isn't in the watch list"))
        if item.field:
            return self._registers.write_field(item.register, item.field, value)
        return self._registers.write(item.register, value)

    def _on_event(self, event: object) -> None:
        if not isinstance(event, WatchValues):
            return
        desk = next((d for d in self._desks.values() if d.sub.sub_id and d.sub.sub_id == event.sub_id), None)
        if desk is None:
            return
        for item in desk.list.items:
            item.changed = False
        for name, value in event.values.items():
            self._apply(desk, name, value, event.ts)
        self.updated.emit()

    def _on_register_value(self, full_name: str, value: Optional[int]) -> None:
        """A read or write of the selected DUT (RegisterService works on it) shows in its list."""
        desk = self._shown
        if value is not None and any(i.register.full_name == full_name for i in desk.list.items):
            self._apply(desk, full_name, value, self._clock())
            self.updated.emit()

    @staticmethod
    def _apply(desk: _WatchDesk, register_name: str, register_value: int, ts: float) -> None:
        for item in desk.list.items:
            if item.register.full_name != register_name:
                continue
            raw = item.raw(register_value)
            item.changed = item.value is not None and raw != item.value
            if item.changed:
                item.changed_at = ts
            item.value = raw
            item.trend = (item.trend + [raw])[-TREND_POINTS:]

    def _names(self, position: int) -> List[str]:
        desk = self._desks.get(position)
        return desk.list.names if desk is not None else list(self._saved.get(position, []))

    def _save(self) -> None:
        positions = set(self._desks) | set(self._saved)
        others = {p: self._names(p) for p in positions if p != 1}
        self._store.save(write_watch_list(self._names(1), self.interval_s, others))
        self.updated.emit()
