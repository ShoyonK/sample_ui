"""The Station API contract, tested over a real TCP socket with the shared client (docs/STATION_API.md).

Each test talks to a station through station_client.SyncClient and checks every reply and every event against
station_protocol's types: a result or event that doesn't fit fails the test. Nothing here uses the GUI.

By default each test starts this repository's fake station behind FakeStationServer. Set SIBENCH_STATION=host:port
to run the same tests against another station service instead (the backend's conformance run,
docs/BACKEND_GUIDE.md):

    SIBENCH_STATION=127.0.0.1:47800 uv run pytest tests/contract

Against another station, tests that need the fake's test knobs (forcing a timeout, dropping a DUT, looking inside
the station) skip with the reason. The tests assume the reference fixture the fake carries: a LION chip with
BUFC.LPMODE, instruments siggen1, switch1, chamber1 and eca1, the RF path TX_PATH and the sample tests. A station
under test should run in its simulation mode seeded with that fixture.

Calls block until their reply. Events arrive on the client's own thread; a test waits for them with
`Station.wait_until`. The only code tied to this repository is under "the local station" below; in the station's repository it starts the service's simulation
mode instead, and the knobs call that mode's own.
"""

from __future__ import annotations

import os
import time
from typing import Any, Callable, List, Optional, Tuple

import pytest

from station_client.link import OPEN, LinkChange
from station_client.sync import SyncClient
from station_client.threads import ThreadScheduler
from station_protocol import jsonrpc
from station_protocol.catalog import BY_EVENT, BY_WIRE, TOPICS
from station_protocol.errors import ApiError
from station_protocol.method import read_result
from station_protocol.validate import ValidationFailed, validate

TIMEOUT_MS = 5000


def _external() -> Optional[Tuple[str, int]]:
    value = os.environ.get("SIBENCH_STATION", "").strip()
    if not value:
        return None
    host, _, port = value.rpartition(":")
    return host or "127.0.0.1", int(port)


EXTERNAL = _external()
FAKE_ONLY = "needs the fake station's test knobs; runs only without SIBENCH_STATION"


# ---- the local station (this repository's fake) ---------------------------------------------------------------

class LocalStation:
    """The fake station on its own thread, behind a TCP server on a free port."""

    def __init__(self) -> None:
        from sibench_ui.gateway.fake.fake_station import FakeStationGateway
        from sibench_ui.gateway.fake.server import FakeStationServer
        self.clock = ThreadScheduler("contract-station").start()
        self.fake = self.clock.run(lambda: FakeStationGateway(self.clock))
        self.server = FakeStationServer(self.fake, self.clock).start()

    @property
    def address(self) -> Tuple[str, int]:
        return self.server.address

    def run(self, fn: Callable[[Any], Any]) -> Any:
        """fn(fake) on the fake's thread."""
        return self.clock.run(lambda: fn(self.fake))

    def close(self) -> List[BaseException]:
        try:
            self.server.stop()
        finally:
            self.clock.stop()
        return self.clock.errors


# ---- a client session -----------------------------------------------------------------------------------------

class Station:
    """One client connection. `subscribe=False` leaves it unsubscribed."""

    def __init__(self, subscribe: bool = True) -> None:
        self.local = None if EXTERNAL else LocalStation()
        self.address: Tuple[str, int] = EXTERNAL or self.local.address   # type: ignore[union-attr]
        self.events: List[Tuple[str, Any]] = []        # (event name, validated data), in arrival order
        self.bad: List[str] = []                       # events that didn't fit the protocol
        self.changes: List[LinkChange] = []
        self.client = SyncClient(*self.address, "conformance", timeout_ms=TIMEOUT_MS, on_event=self._note,
                                 on_change=self.changes.append, retry_first_s=0.05, retry_max_s=0.2)
        try:
            self.client.open()
            if subscribe:
                self.subscribe(list(TOPICS))
        except BaseException:
            self.release()   # nothing else will: the fixture never got this station
            raise

    def _note(self, note: jsonrpc.Notification, gap: bool) -> None:
        """On the client's thread: a list append is atomic, so the test thread can read `events` meanwhile."""
        event = BY_EVENT.get(note.method)
        if event is None:
            self.bad.append(f"unknown event {note.method}")
            return
        try:
            self.events.append((note.method, validate(event.data, note.data, note.method)))
        except ValidationFailed as exc:
            self.bad.append(str(exc))

    def wait_until(self, condition: Callable[[], Any], timeout: float = 5.0) -> None:
        """Waits until `condition()` is true (an event arrived, the station changed...)."""
        end = time.monotonic() + timeout
        while not condition():
            if time.monotonic() > end:
                raise AssertionError("timed out waiting")
            time.sleep(0.01)

    @staticmethod
    def _checked(method: str, raw: Any) -> Any:
        try:
            return read_result(BY_WIRE[method], raw)
        except ValidationFailed as exc:
            raise AssertionError(f"{method}'s result doesn't fit the protocol: {exc}") from None

    def call(self, method: str, timeout_ms: int = TIMEOUT_MS, **params: Any) -> Any:
        """The method's result, validated as its protocol type (a dataclass, a TypedDict...); raises its
        ApiError."""
        return self._checked(method, self.client.call(method, timeout_ms=timeout_ms, **params))

    def error(self, method: str, timeout_ms: int = TIMEOUT_MS, **params: Any) -> ApiError:
        try:
            raw = self.client.call(method, timeout_ms=timeout_ms, **params)
        except ApiError as error:
            return error
        raise AssertionError(f"expected an error from {method}, got {raw!r}")

    def subscribe(self, topics: List[str]) -> None:
        self.client.subscribe(topics)

    def of(self, name: str) -> List[Any]:
        """The data of every `name` event so far."""
        return [data for event, data in self.events if event == name]

    def on_fake(self, fn: Callable[[Any], Any]) -> Any:
        """Runs fn(fake) on the fake's thread: a test knob, or a look inside. Skips against another station."""
        if self.local is None:
            pytest.skip(FAKE_ONLY)
        return self.local.run(fn)

    def drop_link(self) -> None:
        """The station closes every connection (fake only)."""
        if self.local is None:
            pytest.skip(FAKE_ONLY)
        self.local.server.drop_connections()

    def release(self) -> List[str]:
        """Stops the client and the local station, whatever fails on the way; returns what went wrong (task
        errors, events that don't fit the protocol) for the caller to assert on."""
        problems: List[str] = []
        try:
            self.client.close()
        finally:
            if self.local is not None:
                problems += [repr(e) for e in self.local.close()]
        problems += [repr(e) for e in self.client.errors]
        problems += [f"event that doesn't fit the protocol: {bad}" for bad in self.bad]
        return problems

    def close(self) -> None:
        problems = self.release()
        assert problems == [], problems


@pytest.fixture
def make_station():
    """Builds Stations; closes them all afterwards (every one, before asserting on any)."""
    made: List[Station] = []

    def make(**options: Any) -> Station:
        made.append(Station(**options))
        return made[-1]
    yield make
    problems = [problem for station in made for problem in station.release()]
    assert problems == [], problems


def _clean(station: Station) -> None:
    """Another station lives on between tests, so each test starts with DUT 1 disconnected."""
    if EXTERNAL and station.client.state == OPEN:
        try:
            station.call("dut.disconnect", pos=1)
        except ApiError:
            pass


@pytest.fixture
def station(make_station):
    s = make_station()
    _clean(s)
    return s


@pytest.fixture
def connected(station):
    """A station with DUT 1 connected (disconnected again afterwards, so another station is left clean)."""
    station.call("dut.connect", pos=1, config_type="EFR32", config_file="")
    yield station
    _clean(station)
