"""Data logger (req 17): samples tracked fields over time.

Sample rates from 0.01 to 3600 s are allowed. registers.watch only accepts 0.1 to 60 s, so rates
inside that range ride on a watch subscription (one batched event per interval, as the API doc
intends) and rates outside it fall back to polling registers.read_many on a client timer.

Each DUT position has its own logger, like a browser tab: its fields, recorded samples, clock and recording.
The panel shows the selected DUT's; switching DUT shows the other one's and leaves this one's samples as they were
(recording pauses: see ServiceContainer._position_changed). Each DUT's field names are saved (stores/formats.py
OTHER_DUTS). One sample rate serves every DUT.
"""

from __future__ import annotations

import csv
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

from sibench_ui.core.observable import Event
from sibench_ui.domains.annotations.service import AnnotationService
from sibench_ui.domains.monitoring.saved_list import SavedList
from sibench_ui.domains.monitoring.subscription import WATCH_MAX_S, WATCH_MIN_S, WatchSubscription
from sibench_ui.domains.registers.catalog import RegisterCatalog
from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError
from sibench_ui.gateway.port import RegistersPort
from sibench_ui.gateway.scheduler import Handle, Scheduler
from sibench_ui.models.registers import FieldDef, RegisterDef
from sibench_ui.models.station import ReadManyItem, WatchValues
from sibench_ui.shared.error_presenter import ErrorPresenter
from sibench_ui.state.station import DutSession, StationState
from sibench_ui.stores.formats import read_data_logger, read_other_duts, write_data_logger
from sibench_ui.stores.json_store import JsonStore

RATE_MIN_S = 0.01
RATE_MAX_S = 3600.0
MAX_POINTS = 5000  # per series, so long runs don't grow without bound


@dataclass
class Series:
    """One logged field: its samples, times since the start and values (calculated when it has a formula)."""
    name: str
    register: RegisterDef
    field: Optional[FieldDef]
    unit: str = ""
    samples: List[int] = field(default_factory=list)   # sample number of each value
    times: List[float] = field(default_factory=list)   # seconds since recording started
    values: List[float] = field(default_factory=list)  # calculated value when a formula exists, else raw


def _keep_samples(old: Series, new: Series) -> None:
    new.samples, new.times, new.values = old.samples, old.times, old.values


def clamp_rate(rate_s: float) -> float:
    return max(RATE_MIN_S, min(RATE_MAX_S, rate_s))


def uses_watch(rate_s: float) -> bool:
    return WATCH_MIN_S <= rate_s <= WATCH_MAX_S


@dataclass
class _LoggerDesk:
    """One DUT's logger: its fields and samples, and what records them (a watch, or a polling timer)."""
    position: int
    list: SavedList[Series]
    sub: WatchSubscription
    poll: Optional[Handle] = None
    poll_out: bool = False   # a poll's read_many is still out: the next tick skips rather than piling up
    sample_count: int = 0
    t0: Optional[float] = None
    last_ts: Optional[float] = None

    @property
    def recording(self) -> bool:
        return self.sub.active or self.poll is not None


class DataLoggerService:
    """The data loggers (see the module docstring). Tracked names persist; samples don't. Everything without a
    position acts on the selected DUT's logger."""

    def __init__(self, gateway: RegistersPort, state: StationState, catalog: RegisterCatalog,
                 annotations: AnnotationService, store: JsonStore, errors: ErrorPresenter,
                 scheduler: Scheduler, clock: Callable[[], float] = time.time) -> None:
        self._gateway = gateway
        self._state = state
        self._catalog = catalog
        self._annotations = annotations
        self._store = store
        self._errors = errors
        self._scheduler = scheduler
        self._clock = clock
        self._desks: Dict[int, _LoggerDesk] = {}
        self._saved: Dict[int, List[str]] = {}   # names from the file, for DUTs without a desk yet
        self.rate_s = 1.0
        self._read_file()
        self.updated = Event()
        gateway.events.connect(self._on_event)
        catalog.loaded.connect(self._resolve_saved)
        # Every way a DUT's connection ends (a disconnect you asked for, one the station detected, a status
        # showing it gone, connecting it again) ends its session; listening to the events one by one missed some.
        state.session_ended.connect(self._on_session_ended)
        state.position_changed.connect(lambda *_: self.updated.emit())   # the panel shows the other DUT's logger

    def _read_file(self) -> None:
        raw = self._store.load()
        names, rate = read_data_logger(raw)
        self.rate_s = clamp_rate(rate)
        self._saved = {1: names, **read_other_duts(raw)}

    def _desk(self, position: int) -> _LoggerDesk:
        desk = self._desks.get(position)
        if desk is None:
            # The register tree loads again on a reconnect; the samples recorded so far stay ("Your data is
            # kept"): only Clear data empties them.
            series: SavedList[Series] = SavedList(self._catalog, self._saved.get(position, []), self._make_series,
                                                  carry=_keep_samples, position=position)
            desk = _LoggerDesk(position, series, WatchSubscription(self._gateway, position, self._errors))
            self._desks[position] = desk
            series.resolve()   # its tree may be loaded already
        return desk

    @property
    def _shown(self) -> _LoggerDesk:
        return self._desk(self._state.position)

    def reload(self) -> None:
        self.stop_all()
        self._read_file()
        for position, desk in self._desks.items():
            desk.list.reset(self._saved.get(position, []))
            # the rebuilt series start empty, so the count and the clock start over with them
            desk.sample_count, desk.t0, desk.last_ts = 0, None, None
            desk.list.resolve()
        self.updated.emit()

    # ---- state ---------------------------------------------------------------------------------

    @property
    def series(self) -> List[Series]:
        return self._shown.list.items

    @property
    def shown_position(self) -> int:
        """The DUT whose list the properties give (the selected one)."""
        return self._state.position

    @property
    def missing(self) -> List[str]:
        """The selected DUT's logged names its chip doesn't have (kept, shown as unavailable)."""
        return self._shown.list.missing

    @property
    def saved_names(self) -> List[str]:
        return self._shown.list.names

    @property
    def recording(self) -> bool:
        return self._shown.recording

    @property
    def sample_count(self) -> int:
        return self._shown.sample_count

    @property
    def t0(self) -> Optional[float]:
        return self._shown.t0

    @property
    def last_ts(self) -> Optional[float]:
        return self._shown.last_ts

    @property
    def mode(self) -> str:
        return "watch" if uses_watch(self.rate_s) else "polling"

    @property
    def elapsed_s(self) -> float:
        desk = self._shown
        return (desk.last_ts - desk.t0) if desk.t0 is not None and desk.last_ts is not None else 0.0

    # ---- fields ----------------------------------------------------------------------------------

    def _resolve_saved(self) -> None:
        # only the logger of the DUT whose tree just loaded resolves (SavedList checks the position)
        desk = self._desks.get(self._catalog.position) if self._catalog.position else None
        if desk is not None and desk.list.resolve():
            self.updated.emit()

    def _make_series(self, full_name: str, reg: RegisterDef, fdef: Optional[FieldDef]) -> Series:
        """A new series, with the unit of the field's formula when it has one."""
        entry = self._annotations.formula(full_name)
        return Series(full_name, reg, fdef, unit=entry[1] if entry else "")

    def track(self, full_name: str) -> bool:
        """Starts logging a field or register. Returns False when it's already logged or unknown."""
        added = self._shown.list.add(full_name)
        if added:
            self._save()
            if self.recording:
                self.start()
        return added

    def untrack(self, full_name: str) -> None:
        self._shown.list.remove(full_name)
        self._save()
        if self.recording:
            self.start() if self.series else self.stop()

    # ---- recording -------------------------------------------------------------------------------

    def set_rate(self, rate_s: float) -> None:
        self.rate_s = clamp_rate(rate_s)
        self._save()
        if self.recording:
            self.start()

    def start(self, rate_s: Optional[float] = None) -> Call:
        """Starts (or restarts) the selected DUT's recording, over a watch or by polling depending on the rate."""
        if rate_s is not None:
            self.rate_s = clamp_rate(rate_s)
            self._save()
        desk = self._shown
        self._stop_sources(desk)
        names = self._register_names(desk)
        if not names:   # nothing on this chip to record (every saved name may be another board's)
            self.updated.emit()
            return Call.succeeded(None)
        if uses_watch(self.rate_s):
            call = desk.sub.start(names, self.rate_s, f"Data logger (DUT {desk.position})")
        else:
            desk.poll = self._scheduler.every(max(1, round(self.rate_s * 1000)), lambda: self._poll_once(desk))
            call = Call.succeeded(None)
        self.updated.emit()   # recording from now, while a watch start is out
        call.then(lambda _: self.updated.emit(), lambda _: self.updated.emit())
        return call

    def stop(self) -> None:
        self._stop_sources(self._shown)
        self.updated.emit()

    def stop_except(self, position: int) -> bool:
        """Stops every DUT's recording but `position`'s (a DUT switch). Returns whether one was recording."""
        recording = [d for p, d in self._desks.items() if p != position and d.recording]
        for desk in recording:
            self._stop_sources(desk)
        if recording:
            self.updated.emit()
        return bool(recording)

    def stop_all(self) -> None:
        """Stops every DUT's recording (on exit, or before rereading the file)."""
        for desk in self._desks.values():
            self._stop_sources(desk)
        self.updated.emit()

    def subscription_ids(self) -> List[str]:
        """The station watches held, every DUT's (the chaos checks compare them with the station's)."""
        return [d.sub.sub_id for d in self._desks.values() if d.sub.sub_id]

    def clear(self) -> None:
        desk = self._shown
        for s in desk.list.items + desk.list.parked():
            s.samples.clear()
            s.times.clear()
            s.values.clear()
        desk.sample_count, desk.t0, desk.last_ts = 0, None, None
        self.updated.emit()

    @staticmethod
    def _stop_sources(desk: _LoggerDesk) -> None:
        desk.sub.stop()
        if desk.poll is not None:
            desk.poll.cancel()
            desk.poll = None

    def _on_session_ended(self, session: DutSession) -> None:
        """Only that DUT's recording stops; another DUT's keeps going (and its station watch with it)."""
        desk = self._desks.get(session.position)
        if desk is None:
            return
        polled = desk.poll is not None
        if desk.poll is not None:
            desk.poll.cancel()
            desk.poll = None
        still_connected = self._state.facts_for(session.position).dut_connected
        if desk.sub.connection_ended(still_connected) or polled:
            self.updated.emit()

    @staticmethod
    def _register_names(desk: _LoggerDesk) -> List[str]:
        return sorted({s.register.full_name for s in desk.list.items})

    def _poll_once(self, desk: _LoggerDesk) -> None:
        if desk.poll_out:
            return
        poll = desk.poll

        def apply(items: List[ReadManyItem]) -> None:
            desk.poll_out = False
            if desk.poll is poll:   # not stopped or restarted meanwhile
                self._record(desk, {i.name: i.value for i in items if i.value is not None}, self._clock())

        def failed(error: ApiError) -> None:
            desk.poll_out = False
            if desk.poll is poll:
                self._stop_sources(desk)   # one message, not one per tick
                self.updated.emit()
                self._errors.present(error, f"Data logger (DUT {desk.position})")

        desk.poll_out = True
        self._gateway.read_many(desk.position, self._register_names(desk)).then(apply, failed)

    def _on_event(self, event: object) -> None:
        if not isinstance(event, WatchValues):
            return
        desk = next((d for d in self._desks.values() if d.sub.sub_id and d.sub.sub_id == event.sub_id), None)
        if desk is not None:
            self._record(desk, event.values, event.ts)

    def _record(self, desk: _LoggerDesk, values: Dict[str, int], ts: float) -> None:
        if not values:
            return
        if desk.t0 is None:
            desk.t0 = ts
        desk.last_ts = ts
        sample = desk.sample_count
        for s in desk.list.items:
            if s.register.full_name not in values:
                continue
            raw = s.field.extract(values[s.register.full_name]) if s.field else values[s.register.full_name]
            calc = self._annotations.calculate(s.name, raw)
            s.samples.append(sample)
            s.times.append(ts - desk.t0)
            s.values.append(calc if calc is not None else float(raw))
            if len(s.values) > MAX_POINTS:
                del s.samples[0], s.times[0], s.values[0]
        desk.sample_count += 1
        self.updated.emit()

    # ---- files -----------------------------------------------------------------------------------

    def export_csv(self, path: Path) -> Path:
        """Writes the selected DUT's samples as field, sample, t_s, value, unit, those of fields its chip lacks
        now included. Raises OSError when it can't be written."""
        desk = self._shown
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["field", "sample", "t_s", "value", "unit"])
            for s in desk.list.items + desk.list.parked():
                for n, t, v in zip(s.samples, s.times, s.values):
                    writer.writerow([s.name, n, f"{t:.3f}", v, s.unit])
        return path

    def _names(self, position: int) -> List[str]:
        desk = self._desks.get(position)
        return desk.list.names if desk is not None else list(self._saved.get(position, []))

    def _save(self) -> None:
        positions = set(self._desks) | set(self._saved)
        others = {p: self._names(p) for p in positions if p != 1}
        self._store.save(write_data_logger(self._names(1), self.rate_s, others))
        self.updated.emit()
