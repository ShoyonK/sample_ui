"""station_client.SyncClient: blocking calls on top of the Link, for tools with no event loop. The peer is this
repository's fake station over TCP (gateway/fake/server.py)."""

from __future__ import annotations

import socket
import threading
import time
from typing import Any, Callable, Dict, Iterator, List

import pytest

from station_client.link import CLOSED, LOST, OPEN, OPENED
from station_client.sync import SyncClient
from station_client.threads import ThreadScheduler
from station_client.trace import RX, TX, TraceRecorder, read_trace
from station_protocol import PROTOCOL_VERSION
from station_protocol.errors import ApiError, ErrorCode
from sibench_ui.gateway.fake.fake_station import FakeStationGateway
from sibench_ui.gateway.fake.server import FakeStationServer

FAST = {"retry_first_s": 0.05, "retry_max_s": 0.2}


class Station:
    """The fake station on its own thread, behind a TCP server on a free port."""

    def __init__(self) -> None:
        self.clock = ThreadScheduler("sync-station").start()
        self.fake = self.clock.run(lambda: FakeStationGateway(self.clock))
        self.server = FakeStationServer(self.fake, self.clock).start()
        self.port = self.server.address[1]

    def close(self) -> List[BaseException]:
        try:
            self.server.stop()
        finally:
            self.clock.stop()
        return self.clock.errors


@pytest.fixture
def station() -> Iterator[Station]:
    s = Station()
    yield s
    assert s.close() == []


@pytest.fixture
def make(station: Station) -> Iterator[Callable[..., SyncClient]]:
    made: List[SyncClient] = []

    def build(**options: Any) -> SyncClient:
        made.append(SyncClient("127.0.0.1", station.port, "sync-test", **{**FAST, **options}))
        return made[-1].open()
    yield build
    for client in made:
        client.close()
    errors = [error for client in made for error in client.errors]
    assert errors == [], errors


def _until(condition: Callable[[], Any], timeout: float = 5.0) -> None:
    end = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < end, "timed out waiting"
        time.sleep(0.01)


def test_opening_says_hello_and_calls_return_the_raw_result(make):
    client = make()
    assert client.state == OPEN
    assert client.hello["protocol"] == PROTOCOL_VERSION and client.hello["release_id"]
    status = client.call("sys.status")
    assert isinstance(status, dict) and "positions" in status


def test_a_failed_call_raises_the_stations_error(make):
    client = make()
    with pytest.raises(ApiError) as caught:
        client.call("registers.read", pos=1, name="BUFC.LPMODE")   # DUT 1 isn't connected
    assert caught.value.code == ErrorCode.WRONG_STATE
    with pytest.raises(ApiError) as caught:
        client.call("sys.status", bogus=1)
    assert caught.value.code == ErrorCode.INVALID_PARAMS


def test_a_station_that_cant_be_reached_raises_and_the_client_is_closed():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]   # nothing listens on it
    client = SyncClient("127.0.0.1", port, "sync-test", **FAST)
    with pytest.raises(ApiError) as caught:
        client.open()
    assert caught.value.code == ErrorCode.INTERNAL
    assert client.state == CLOSED


def test_a_station_speaking_another_protocol_is_refused(station: Station):
    client = SyncClient("127.0.0.1", station.port, "sync-test", protocol=PROTOCOL_VERSION + 1, **FAST)
    with pytest.raises(ApiError, match="protocol"):
        client.open()
    assert client.state == CLOSED


def test_events_reach_on_event_after_subscribing(make):
    events: List[str] = []
    client = make(on_event=lambda note, gap: events.append(note.method))
    client.subscribe(["status"])
    client.call("dut.connect", pos=1, config_type="EFR32", config_file="")
    _until(lambda: "status.changed" in events)


def test_calling_from_an_event_callback_raises_instead_of_hanging(make):
    raised: List[BaseException] = []

    def on_event(note: Any, gap: bool) -> None:
        try:
            client.call("sys.status")
        except BaseException as exc:
            raised.append(exc)

    client = make(on_event=on_event)
    client.subscribe(["status"])
    client.call("dut.connect", pos=1, config_type="EFR32", config_file="")
    _until(lambda: raised)
    assert isinstance(raised[0], RuntimeError)


def test_after_a_drop_it_reconnects_says_hello_again_and_calls_work(station: Station, make):
    changes: List[str] = []
    client = make(on_change=lambda change: changes.append(change.kind))
    first = client.hello
    station.server.drop_connections()
    _until(lambda: LOST in changes and OPENED in changes[changes.index(LOST):] and client.hello is not first)
    assert client.call("sys.hello", client="sync-test", protocol=PROTOCOL_VERSION)["protocol"] == PROTOCOL_VERSION


def test_the_timeout_goes_out_as_meta_and_the_tracer_sees_the_wire(make):
    sent: List[Dict[str, Any]] = []
    lock = threading.Lock()

    class Tracer:
        closed = False

        def on_link(self, event: str, reason: str = "", deliberate: bool = False) -> None: ...
        def on_tx(self, message: Dict[str, Any]) -> None:
            with lock:
                sent.append(message)
        def on_rx(self, message: Any) -> None: ...
        def on_rx_invalid(self, body: bytes) -> None: ...
        def close(self) -> None:
            Tracer.closed = True

    client = make(tracer=Tracer())
    client.call("sys.status", timeout_ms=1234)
    status = [m for m in sent if m.get("method") == "sys.status"]
    assert status[-1]["params"]["_meta"] == {"timeout_ms": 1234}
    client.close()
    assert Tracer.closed


def test_a_trace_dir_records_a_flight_trace_that_reads_back(make, tmp_path):
    client = make(trace_dir=tmp_path / "traces")
    client.call("sys.status")
    client.close()
    assert client.trace_path is not None and client.trace_path.parent == tmp_path / "traces"
    trace = read_trace(client.trace_path)
    assert trace.header["client"] == "sync-test" and trace.header["port"] == client.port
    sent = [r.msg["method"] for r in trace.by_dir(TX) if r.msg]
    assert sent[:2] == ["sys.hello", "sys.status"]
    assert any(r.is_reply for r in trace.by_dir(RX))


def test_a_tracer_and_a_trace_dir_together_are_refused(tmp_path):
    with TraceRecorder(tmp_path / "t.jsonl") as recorder, pytest.raises(ValueError):
        SyncClient("127.0.0.1", 1, "sync-test", tracer=recorder, trace_dir=tmp_path)


def _client_threads(client: str) -> List[threading.Thread]:
    return [t for t in threading.enumerate() if t.name == f"station-sync-{client}"]


def test_a_station_that_comes_back_on_another_protocol_is_refused(station: Station, make, monkeypatch):
    """Found in review: only open() checked the protocol, so a station restarted onto another release was used."""
    changes: List[str] = []
    client = make(on_change=lambda change: changes.append(change.kind))
    monkeypatch.setattr("sibench_ui.gateway.fake.fake_station.PROTOCOL", PROTOCOL_VERSION + 1)
    station.server.drop_connections()
    _until(lambda: client.state == CLOSED)
    assert client.hello["protocol"] == PROTOCOL_VERSION + 1
    started = time.monotonic()
    with pytest.raises(ApiError, match="protocol"):
        client.call("sys.status")
    assert time.monotonic() - started < 1


def test_close_fails_a_call_waiting_on_another_thread_at_once(station: Station, make):
    client = make()
    station.clock.run(lambda: station.fake.set_latency("sys.status", 3000))
    raised: List[BaseException] = []
    caller = threading.Thread(target=lambda: _record(raised, lambda: client.call("sys.status")))
    caller.start()
    _until(lambda: client._waiting)   # the call is in flight
    started = time.monotonic()
    client.close()
    caller.join(timeout=5)
    assert time.monotonic() - started < 1
    assert isinstance(raised[0], ApiError) and raised[0].code == ErrorCode.INTERNAL


def _record(raised: List[BaseException], fn: Callable[[], Any]) -> None:
    try:
        fn()
    except BaseException as exc:
        raised.append(exc)


def test_a_client_opens_once(make):
    client = make()
    with pytest.raises(RuntimeError, match="already opened"):
        client.open()
    assert client.call("sys.status")   # the first connection is untouched
    client.close()
    started = time.monotonic()
    with pytest.raises(RuntimeError):
        client.open()
    assert time.monotonic() - started < 1


def test_nothing_runs_before_open_and_closing_an_unopened_client_is_harmless(station: Station, tmp_path):
    client = SyncClient("127.0.0.1", station.port, "never-opened", trace_dir=tmp_path)
    assert _client_threads("never-opened") == [] and list(tmp_path.iterdir()) == []
    with pytest.raises(ApiError, match="open"):
        client.call("sys.status")
    client.close()
    assert client.state == CLOSED


def test_a_bad_link_option_leaves_no_thread_and_closes_the_trace(station: Station, tmp_path):
    """Found in review: the client's thread was started before the Link, so a misspelled option leaked it."""
    client = SyncClient("127.0.0.1", station.port, "bad-option", trace_dir=tmp_path, retry_frist_s=0.1)
    with pytest.raises(TypeError):
        client.open()
    assert _client_threads("bad-option") == []
    assert client.trace_path is not None
    client.trace_path.unlink()   # closed: Windows refuses to delete a file still open


def _while_opening(monkeypatch, then: Callable[[], None]) -> None:
    """Runs `then` while open() is building the Link: after the client began opening, before it can be used."""
    from station_client import sync
    real = sync.Link

    def link(*args: Any, **kwargs: Any) -> Any:
        then()
        return real(*args, **kwargs)
    monkeypatch.setattr(sync, "Link", link)


def test_a_call_while_opening_says_so(station: Station, monkeypatch):
    """Found in review: open() marked the client open before it had a thread and a link, so a call from another
    thread then failed an assert."""
    client = SyncClient("127.0.0.1", station.port, "sync-test", **FAST)
    raised: List[BaseException] = []
    _while_opening(monkeypatch, lambda: _record(raised, lambda: client.call("sys.status")))
    client.open()
    client.close()
    assert isinstance(raised[0], ApiError) and "still opening" in raised[0].message


def test_closing_while_opening_leaves_nothing_running(station: Station, monkeypatch, tmp_path):
    """Found in review: close() during that window found nothing to stop, and open() then started the thread and
    connected anyway, on a closed client."""
    client = SyncClient("127.0.0.1", station.port, "closed-early", trace_dir=tmp_path, **FAST)
    _while_opening(monkeypatch, client.close)
    with pytest.raises(ApiError, match="closed"):
        client.open()
    assert client.state == CLOSED and _client_threads("closed-early") == []
    assert client.trace_path is not None
    client.trace_path.unlink()   # closed: Windows refuses to delete a file still open


def test_a_timeout_that_isnt_positive_is_refused(make):
    with pytest.raises(ValueError):
        SyncClient("127.0.0.1", 1, "sync-test", timeout_ms=0)
    with pytest.raises(ValueError):
        make().call("sys.status", timeout_ms=-5)


def test_after_close_calls_fail_at_once_and_closing_again_is_harmless(make):
    client = make()
    client.close()
    client.close()
    started = time.monotonic()
    with pytest.raises(ApiError):
        client.call("sys.status")
    assert time.monotonic() - started < 1
