"""station_client.Link keeps the link up: reconnecting, the heartbeat, requests made while connecting, and
subscribing again. The peer is this repository's fake station over TCP (gateway/fake/server.py)."""

from __future__ import annotations

import queue
import socket
import threading
import time
from typing import Any, Callable, List

import pytest

from posted import pump

from station_client.connection import Connection
from station_client.link import CLOSED, CONNECTING, LOST, OPEN, OPENED, UNREACHABLE, WAITING, Link
from station_client.threads import ThreadScheduler
from station_protocol import jsonrpc
from station_protocol.errors import ErrorCode
from sibench_ui.gateway.fake.fake_station import FakeStationGateway
from sibench_ui.gateway.fake.server import FakeStationServer


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class LinkHarness:
    """A Link to a fake station that can be started late (`serve`) and dropped (`drop`)."""

    def __init__(self, listen: bool = True, port: int = 0, **options: Any) -> None:
        self.server_clock = ThreadScheduler("link-station").start()
        self.client_clock = ThreadScheduler("link-client").start()
        self.server = None
        try:
            self.fake = self.server_clock.run(lambda: FakeStationGateway(self.server_clock))
            # listening now: bind port 0 and read the port back, so nothing can take it in between. A station
            # that starts later needs its port up front: _free_port() then, the one case with that race.
            self.port = port
            if listen:
                self.serve()
            elif not self.port:
                self.port = _free_port()
        except BaseException:
            self._stop()
            raise
        self._posted: "queue.Queue[Callable[[], None]]" = queue.Queue()
        self.notes: List[Any] = []
        self.changes: List[Any] = []
        self.link = Link("127.0.0.1", self.port, self.client_clock, self._posted.put, "link-test",
                         lambda note, gap: self.notes.append(note), self.changes.append,
                         **{"retry_first_s": 0.05, "retry_max_s": 0.2, **options})

    def serve(self) -> None:
        self.server = FakeStationServer(self.fake, self.server_clock, port=self.port).start()
        self.port = self.server.address[1]

    def pump(self, until: Callable[[], Any], timeout: float = 5.0) -> None:
        pump(self._posted, until, timeout)

    def send(self, method: str, **params: Any) -> List[Any]:
        box: List[Any] = []
        self.link.request(method, params, 5000, lambda raw, error: box.append((raw, error)))
        return box

    def wait(self, box: List[Any]) -> Any:
        self.pump(lambda: box)
        return box[0]

    def kinds(self) -> List[str]:
        return [c.kind for c in self.changes]

    def _stop(self) -> List[BaseException]:
        """Stops the server and both threads, whatever fails on the way; returns the errors tasks raised."""
        try:
            if self.server is not None:
                self.server.stop()
        finally:
            self.server_clock.stop()
            self.client_clock.stop()
        return self.server_clock.errors + self.client_clock.errors

    def release(self) -> List[BaseException]:
        try:
            self.link.close()
        finally:
            errors = self._stop()
        return errors

    def close(self) -> None:
        errors = self.release()
        assert errors == [], errors


@pytest.fixture
def make():
    made: List[LinkHarness] = []

    def build(**options: Any) -> LinkHarness:
        made.append(LinkHarness(**options))
        return made[-1]
    yield build
    errors = [error for h in made for error in h.release()]   # every one stopped before asserting on any
    assert errors == [], errors


def test_a_dropped_link_fails_pending_requests_then_reconnects_and_subscribes_again(make):
    h = make()
    h.link.open()
    h.link.subscribe(["watch"], 5000, lambda *_: None)
    h.wait(h.send("dut.connect", pos=1, config_type="EFR32", config_file=""))
    h.server_clock.run(lambda: h.fake.set_latency("registers.read", 2000))
    pending = h.send("registers.read", pos=1, name="BUFC.LPMODE")
    h.server.drop_connections()
    _, error = h.wait(pending)
    assert error.code == ErrorCode.INTERNAL and "connection" in error.message.lower()
    h.pump(lambda: h.link.state == OPEN and OPENED in h.kinds()[h.kinds().index(LOST):])
    assert [c for c in h.changes if c.kind == OPENED][-1].reconnect
    h.server_clock.run(lambda: h.fake.set_latency("registers.read", 0))
    raw, _ = h.wait(h.send("registers.watch", pos=1, names=["BUFC.LPMODE"], interval_s=0.1))
    h.pump(lambda: any(n.method == "registers.watch" and n.data["sub_id"] == raw["sub_id"] for n in h.notes))


def test_a_watch_answered_after_its_client_left_is_ended(make):
    """Found in review: a watch still being opened when its client left was kept for the gone client, and ran on
    with nobody to unwatch it (the same for console sessions)."""
    h = make()
    h.link.open()
    h.wait(h.send("dut.connect", pos=1, config_type="EFR32", config_file=""))
    h.server_clock.run(lambda: h.fake.set_latency("registers.watch", 300))
    h.send("registers.watch", pos=1, names=["BUFC.LPMODE"], interval_s=0.1)
    h.server.drop_connections()
    asked = time.monotonic()
    h.pump(lambda: time.monotonic() - asked > 0.6)   # the station answers the watch after the client has gone
    assert h.server_clock.run(lambda: dict(h.fake.fake_registers.watches)) == {}


def test_a_station_that_starts_late_is_connected_to_when_it_comes_up(make):
    h = make(listen=False)
    h.link.start()
    _, error = h.wait(h.send("sys.status"))   # made while connecting: held, then failed when the attempt fails
    assert error.code == ErrorCode.INTERNAL and "Can't reach the station" in error.message
    h.pump(lambda: h.link.state == WAITING)
    _, error = h.wait(h.send("sys.status"))   # while waiting: fails at once
    assert error.code == ErrorCode.INTERNAL
    h.serve()
    h.pump(lambda: h.link.state == OPEN)
    raw, error = h.wait(h.send("sys.status"))
    assert error is None and raw["release_id"]
    assert h.kinds().count(UNREACHABLE) == 1   # said once, not on every retry


def test_a_subscribe_lost_before_a_late_station_came_up_is_sent_once_it_does(make):
    """Found in review: the startup's subscribe failed with the first attempt, and the first open didn't count as
    a reconnect, so nothing subscribed again and no event ever arrived."""
    h = make(listen=False)
    h.link.start()
    failed: list = []
    h.link.subscribe(["watch"], 5000, lambda raw, error: failed.append(error))
    h.pump(lambda: failed)
    assert failed[0] is not None
    h.serve()
    h.pump(lambda: h.link.state == OPEN)
    opened = [c for c in h.changes if c.kind == OPENED][-1]
    assert (opened.reconnect, opened.resync) == (False, True)   # first open, but the owner must refetch
    h.wait(h.send("dut.connect", pos=1, config_type="EFR32", config_file=""))
    raw, _ = h.wait(h.send("registers.watch", pos=1, names=["BUFC.LPMODE"], interval_s=0.1))
    h.pump(lambda: any(n.method == "registers.watch" and n.data["sub_id"] == raw["sub_id"] for n in h.notes))


def test_a_request_refused_while_waiting_to_retry_makes_the_first_open_resync(make):
    """Found in review: only requests held while connecting counted as lost, so a status asked for between
    attempts was never fetched again once the station came up."""
    h = make(listen=False)
    h.link.start()
    h.pump(lambda: h.link.state == WAITING)
    h.link._lost_requests = False            # whatever the first attempt held is not what this test is about
    _, error = h.wait(h.send("sys.status"))
    assert error is not None
    h.serve()
    h.pump(lambda: h.link.state == OPEN)
    opened = [c for c in h.changes if c.kind == OPENED][-1]
    assert (opened.reconnect, opened.resync) == (False, True)


def test_a_first_open_with_nothing_lost_needs_no_resync(make):
    h = make()
    h.link.open()
    h.pump(lambda: h.link.state == OPEN)
    opened = [c for c in h.changes if c.kind == OPENED][-1]
    assert (opened.reconnect, opened.resync) == (False, False)


def test_requests_made_while_connecting_are_sent_once_the_link_is_up(make):
    h = make()
    h.link.start()
    assert h.link.state == CONNECTING
    raw, error = h.wait(h.send("sys.status"))
    assert error is None and raw["release_id"]


def test_close_stops_retrying(make):
    h = make(listen=False)
    h.link.start()
    h.pump(lambda: h.link.state == WAITING)
    h.link.close()
    h.serve()
    _, error = h.wait(h.send("sys.status"))
    assert error.code == ErrorCode.INTERNAL


def test_a_station_that_stops_answering_is_found_by_the_heartbeat(make):
    """A server that accepts the connection and reads, but never answers."""
    silent = socket.socket()
    silent.bind(("127.0.0.1", 0))
    silent.listen()
    accepted = []

    def accept():
        conn, _ = silent.accept()
        accepted.append(conn)
        try:
            while conn.recv(65536):
                pass
        except OSError:
            pass
    threading.Thread(target=accept, daemon=True).start()
    h = make(listen=False, port=silent.getsockname()[1], heartbeat_s=0.3, heartbeat_timeout_ms=500)
    h.link.start()
    try:
        h.pump(lambda: h.link.state == OPEN)
        h.pump(lambda: any(c.kind == LOST and "stopped answering" in c.reason for c in h.changes), timeout=8)
    finally:
        for conn in accepted:
            conn.close()
        silent.close()


def test_a_seq_gap_is_reported():
    clock = ThreadScheduler("link-gap").start()
    seen: List[bool] = []
    link = Link("127.0.0.1", 1, clock, lambda fn: fn(), "link-test", lambda note, gap: seen.append(gap),
                lambda change: None)
    try:
        for seq in (1, 2, 5):
            link._notified(jsonrpc.Notification("log.line", seq, {}))   # what the connection hands the link
        assert seen == [False, False, True]
    finally:
        link.close()
        clock.stop()


# ---- found in the third review --------------------------------------------------------------------------------

def test_closing_the_link_when_told_the_station_is_unreachable_keeps_it_closed(make):
    """The owner may close the link from on_change; the link went back to waiting and reconnected anyway."""
    h = make(listen=False)

    def close_on_unreachable(change):
        h.changes.append(change)
        if change.kind == UNREACHABLE:
            h.link.close()
    h.link._on_change = close_on_unreachable
    h.link.start()
    h.pump(lambda: UNREACHABLE in h.kinds())
    started = time.monotonic()
    h.pump(lambda: time.monotonic() - started > 0.3)   # several retry delays
    assert h.link.state == CLOSED


def test_a_refused_resubscribe_drops_the_connection_and_tries_again(make):
    """A reconnect whose subscribe failed looked open but never got another event: watches and runs froze."""
    h = make()
    h.link.open()
    h.link.subscribe(["watch"], 5000, lambda *_: None)
    h.pump(lambda: h.server_clock.run(lambda: bool(h.fake.calls_to("sys.subscribe"))))
    h.server_clock.run(lambda: h.fake.fail_next("sys.subscribe", ErrorCode.BUSY))
    h.server.drop_connections()
    h.pump(lambda: any(c.kind == LOST and "subscription" in c.reason for c in h.changes))
    h.pump(lambda: h.link.state == OPEN and len(h.server_clock.run(lambda: h.fake.calls_to("sys.subscribe"))) >= 3)
    h.wait(h.send("dut.connect", pos=1, config_type="EFR32", config_file=""))
    raw, _ = h.wait(h.send("registers.watch", pos=1, names=["BUFC.LPMODE"], interval_s=0.1))
    h.pump(lambda: any(n.method == "registers.watch" and n.data["sub_id"] == raw["sub_id"] for n in h.notes))


def test_a_station_that_stops_reading_cant_freeze_the_sender():
    """Requests are sent on the GUI thread; with the station's buffers full, sendall() blocked it for good."""
    deaf = socket.socket()
    deaf.bind(("127.0.0.1", 0))
    deaf.listen()
    accepted: List[socket.socket] = []
    threading.Thread(target=lambda: accepted.append(deaf.accept()[0]), daemon=True).start()
    clock = ThreadScheduler("conn-deaf").start()
    conn = Connection("127.0.0.1", deaf.getsockname()[1], clock, lambda fn: None, lambda note: None,
                      lambda reason: None, send_timeout_s=0.3)

    def send_until_closed() -> None:
        big = "x" * (4 * 1024 * 1024)
        for _ in range(64):   # far more than the send and receive buffers hold
            if not conn.is_open:
                return
            conn.request("sys.hello", {"client": big}, 60000, lambda raw, error: None)
    try:
        conn.open()
        sender = threading.Thread(target=send_until_closed, daemon=True)
        sender.start()
        sender.join(15)
        assert not sender.is_alive(), "the sender is stuck in sendall()"
        assert not conn.is_open and "Lost the connection" in conn.closed_reason
    finally:
        for sock in accepted:
            sock.close()
        deaf.close()
        conn.close()
        clock.stop()


def test_what_the_link_says_lost_or_unreachable_is_said_once_it_is_waiting(make):
    """The notices ran while the link still said CONNECTING or OPEN: a request made from them was held as if still
    connecting, or went to the dead connection without the next open resyncing for it."""
    h = make(listen=False)
    seen: list = []

    def note(change: Any) -> None:
        seen.append((change.kind, h.link.state))
        h.changes.append(change)
    h.link._on_change = note
    h.link.start()
    h.pump(lambda: any(kind == UNREACHABLE for kind, _ in seen))
    assert (UNREACHABLE, WAITING) in seen
    h.serve()
    h.pump(lambda: h.link.state == OPEN)
    h.link.drop("pulled the cable")
    h.pump(lambda: any(kind == LOST for kind, _ in seen))
    assert (LOST, WAITING) in seen


def test_a_connection_dropped_while_connecting_isnt_opened_late(make):
    """Found in review #5: its connect finished after the drop and opened it anyway, leaking the socket and its
    reader, and said the link was OPEN while the retry's connection wasn't open yet."""
    h = make(retry_first_s=60)            # the retry below is started by hand, before the first attempt lands
    h.link.start()
    dropped = h.link._conn
    h.link.drop("Dropped while connecting")
    assert h.link.state == WAITING
    h.link.start()
    retry = h.link._conn
    h.pump(lambda: retry.is_open and h.link.state == OPEN)
    h.pump(lambda: h._posted.empty())
    assert not dropped.is_open
    assert h.kinds().count(OPENED) == 1
