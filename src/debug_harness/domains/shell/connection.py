"""ConnectionService: says hello to the station, takes its status, and keeps StationState current from its
status events.

If the station can't be reached, hello is tried again after RETRY_MS, doubling up to RETRY_MAX_MS, so a station
started after the harness is picked up without a restart. `connected` fires each time hello succeeds: what was
fetched from the station (the tests, the DUT config) is fetched again then.
"""

from __future__ import annotations

from typing import Optional, Tuple

from bench_kit.observable import Event
from bench_kit.scheduler import Scheduler
from debug_harness.gateway.port import SystemPort
from debug_harness.models.station import PositionFacts, StationInfo, StatusChanged
from debug_harness.state.station import StationState
from debug_harness.state.status import StatusLine
from station_client.timers import Handle
from station_protocol.errors import ApiError

RETRY_MS = 1_000
RETRY_MAX_MS = 30_000


class ConnectionService:
    def __init__(self, port: SystemPort, state: StationState, status: StatusLine, scheduler: Scheduler) -> None:
        self.connected = Event()
        self._port = port
        self._state = state
        self._status = status
        self._scheduler = scheduler
        self._retry_ms = RETRY_MS
        self._retry: Optional[Handle] = None
        self._stopped = False
        port.events.connect(self._on_event)

    def start(self) -> None:
        self._stopped = False
        if self._retry is not None:
            self._retry.cancel()
        self._say_hello()

    def stop(self) -> None:
        self._stopped = True
        if self._retry is not None:
            self._retry.cancel()
            self._retry = None

    def _say_hello(self) -> None:
        self._retry = None
        self._port.hello().then(self._hello, self._hello_failed)

    def _hello(self, info: StationInfo) -> None:
        if self._stopped:
            return
        self._retry_ms = RETRY_MS
        self._state.set_connected(info)
        self._port.status().then(self._status_got, self._hello_failed)

    def _status_got(self, facts: Tuple[PositionFacts, ...]) -> None:
        if self._stopped:
            return
        self._state.set_facts(facts)
        self.connected.emit()

    def _hello_failed(self, error: ApiError) -> None:
        """Hello or the first status failed: try both again later (without the positions, nothing can start)."""
        if self._stopped:
            return
        if self._retry is not None:
            self._retry.cancel()
        seconds = self._retry_ms // 1000
        self._status.set(f"Can't reach the station: {error.message}. Trying again in {seconds} s")
        self._retry = self._scheduler.later(self._retry_ms, self._say_hello)
        self._retry_ms = min(self._retry_ms * 2, RETRY_MAX_MS)

    def _on_event(self, event: object) -> None:
        if isinstance(event, StatusChanged):
            self._state.set_facts(event.positions)
