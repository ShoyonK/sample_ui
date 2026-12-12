"""ReplayStationServer (gateway/replay/server.py): a session recorded against the fake station over TCP plays back
the same to a client that does the same, with no station; and the replay holds to the trace's timing and order."""

from __future__ import annotations

import queue
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import pytest

from posted import pump

from station_client.link import LOST, OPEN, OPENED, Link
from station_client.threads import ThreadScheduler
from station_client.trace import TraceRecorder, dumps
from station_protocol.errors import ErrorCode
from sibench_ui.gateway.fake.server import serve
from sibench_ui.gateway.replay import ReplayStationServer

REG = "BUFC.LPMODE"


class Client:
    """A Link to host:port, its callbacks run on the test's thread."""

    def __init__(self, port: int, tracer: Optional[TraceRecorder] = None) -> None:
        self.clock = ThreadScheduler("replay-test-client").start()
        self._posted: "queue.Queue[Callable[[], None]]" = queue.Queue()
        self.notes: List[Any] = []
        self.order: List[str] = []   # replies and events, in the order the client saw them
        self.changes: List[Any] = []
        self.link = Link("127.0.0.1", port, self.clock, self._posted.put, "replay-test", self._noted,
                         self.changes.append, retry_first_s=0.05, retry_max_s=0.2, tracer=tracer)

    def _noted(self, note: Any, gap: bool) -> None:
        self.notes.append((note, gap))
        self.order.append(note.method)

    def pump(self, until: Callable[[], Any], timeout: float = 5.0) -> None:
        pump(self._posted, until, timeout)

    def call(self, method: str, **params: Any) -> Any:
        box: List[Any] = []

        def done(raw: Any, error: Any) -> None:
            box.append((raw, error))
            self.order.append(f"reply {method}")
        self.link.request(method, params, 5000, done)
        self.pump(lambda: box)
        return box[0]

    def kinds(self) -> List[str]:
        return [c.kind for c in self.changes]

    def close(self) -> None:
        self.link.close()
        self.clock.stop()
        assert self.clock.errors == []


def session(client: Client, drop: Callable[[], None]) -> Dict[str, Any]:
    """Connect, read, write, run a sequence to its end, lose the connection, reconnect and read again."""
    out: Dict[str, Any] = {}
    client.link.start()
    box: List[Any] = []
    client.link.subscribe(["status", "activity"], 5000, lambda raw, error: box.append(error))
    client.pump(lambda: box)
    out["connect"] = client.call("dut.connect", pos=1, config_type="EFR32", config_file="")
    out["read"] = client.call("registers.read", pos=1, name=REG)
    out["write"] = client.call("registers.write", pos=1, name=REG, value=1, confirm=True)
    ops = [{"type": "register_write", "register": REG, "value": 0}]
    out["run"] = client.call("automation.seq.run", pos=1, ops=ops)
    client.pump(lambda: any(n.method == "activity.finished" for n, _ in client.notes))
    out["read_after"] = client.call("registers.read", pos=1, name=REG)
    drop()
    client.pump(lambda: LOST in client.kinds() and client.link.state == OPEN
                and OPENED in client.kinds()[client.kinds().index(LOST):])
    out["read_reconnected"] = client.call("registers.read", pos=1, name=REG)
    out["events"] = [n.method for n, _ in client.notes]
    out["gaps"] = [gap for _, gap in client.notes]
    out["changes"] = client.kinds()
    return out


@pytest.fixture
def recorded(tmp_path) -> Dict[str, Any]:
    path = tmp_path / "session.jsonl"
    server, _ = serve(port=0, scenario="disconnected_at_start")
    client = Client(server.address[1], TraceRecorder(path, client="replay-test"))
    try:
        result = session(client, server.drop_connections)
    finally:
        client.close()
        server.stop()
    return {"path": path, "result": result}


def test_a_recorded_session_replays_the_same_with_no_station(recorded):
    replay = ReplayStationServer(recorded["path"], strict=True).start()
    client = Client(replay.address[1])
    try:
        result = session(client, lambda: None)   # the replay drops the connection where the station did
    finally:
        client.close()
        replay.stop()
    assert replay.mismatches == [] and replay.warnings == []
    assert replay.unplayed() == []
    assert result == recorded["result"]
    assert result["read"][1] is None and result["read_reconnected"][1] is None
    assert "activity.finished" in result["events"] and LOST in result["changes"]


def test_a_request_the_trace_has_no_reply_for_is_refused_in_strict_mode(recorded):
    replay = ReplayStationServer(recorded["path"], strict=True).start()
    client = Client(replay.address[1])
    try:
        client.link.start()
        _, error = client.call("registers.read", pos=1, name="NOT.RECORDED")
    finally:
        client.close()
        replay.stop()
    assert error.code == ErrorCode.INTERNAL and "no reply left" in error.message
    assert replay.mismatches == ['connection 1: registers.read {"name":"NOT.RECORDED","pos":1}']


def test_when_not_strict_a_repeated_request_gets_the_last_recorded_reply(recorded):
    replay = ReplayStationServer(recorded["path"], strict=False).start()
    client = Client(replay.address[1])
    try:
        client.link.start()
        answers = [client.call("dut.connect", pos=1, config_type="EFR32", config_file="") for _ in range(3)]
    finally:
        client.close()
        replay.stop()
    assert all(error is None for _, error in answers)
    assert answers[0][0] == answers[2][0] and replay.mismatches == []


def _hand_trace(tmp_path: Path, records: List[Dict[str, Any]]) -> Path:
    path = tmp_path / "hand.jsonl"
    path.write_bytes(b"".join(dumps(r) + b"\n" for r in [{"v": 1, "kind": "header"}] + records))
    return path


def _reply(t: int, rid: int, result: Any) -> Dict[str, Any]:
    return {"t_ms": t, "conn": 1, "dir": "rx", "msg": {"jsonrpc": "2.0", "id": rid, "result": result}}


def _event(t: int, method: str, seq: int) -> Dict[str, Any]:
    return {"t_ms": t, "conn": 1, "dir": "rx",
            "msg": {"jsonrpc": "2.0", "method": method, "params": {"seq": seq, "data": {"id": "a1"}}}}


EARLY_FINISH = [
    {"t_ms": 0, "conn": 1, "dir": "link", "event": "opened"},
    {"t_ms": 1000, "conn": 1, "dir": "tx", "msg": {"jsonrpc": "2.0", "id": 9, "method": "tests.run",
                                                   "params": {"pos": 1, "test_ids": ["t1"]}}},
    _event(1002, "activity.progress", 7),
    _event(1004, "activity.finished", 8),
    {"t_ms": 1005, "conn": 1, "dir": "ui", "event": "navigate", "page": "tests"},
    _reply(1300, 9, {"activity_id": "a1"}),
]


@pytest.mark.parametrize("speed", [0, 1])
def test_events_recorded_before_their_reply_come_before_it_again_at_any_speed(tmp_path, speed):
    replay = ReplayStationServer(_hand_trace(tmp_path, EARLY_FINISH), strict=True, speed=speed).start()
    client = Client(replay.address[1])
    try:
        client.link.start()
        started = time.monotonic()
        raw, error = client.call("tests.run", pos=1, test_ids=["t1"])
        took = time.monotonic() - started
    finally:
        client.close()
        replay.stop()
    assert error is None and raw == {"activity_id": "a1"}
    assert client.order == ["activity.progress", "activity.finished", "reply tests.run"]
    assert [n.seq for n, _ in client.notes] == [1, 2]   # renumbered for this connection
    if speed == 1:
        assert took >= 0.25   # the recorded 300 ms
    else:
        assert took < 0.25


def test_a_recorded_gap_in_events_is_still_a_gap(tmp_path):
    records = EARLY_FINISH[:2] + [_event(1002, "activity.progress", 7), _event(1004, "activity.finished", 10),
                                  _reply(1005, 9, {"activity_id": "a1"})]
    replay = ReplayStationServer(_hand_trace(tmp_path, records), strict=True).start()
    client = Client(replay.address[1])
    try:
        client.link.start()
        client.call("tests.run", pos=1, test_ids=["t1"])
    finally:
        client.close()
        replay.stop()
    assert [(n.seq, gap) for n, gap in client.notes] == [(1, False), (4, True)]


def test_a_reply_the_trace_kept_only_as_a_summary_is_an_error(tmp_path):
    records = EARLY_FINISH[:2] + [{"t_ms": 1001, "conn": 1, "dir": "rx",
                                   "truncated_bytes": 999999, "msg": {"jsonrpc": "2.0", "id": 9}}]
    replay = ReplayStationServer(_hand_trace(tmp_path, records), strict=True).start()
    client = Client(replay.address[1])
    try:
        client.link.start()
        _, error = client.call("tests.run", pos=1, test_ids=["t1"])
    finally:
        client.close()
        replay.stop()
    assert error.code == ErrorCode.INTERNAL and "999999 bytes" in error.message


def test_a_connection_the_trace_didnt_have_is_refused_in_strict_mode(tmp_path):
    replay = ReplayStationServer(_hand_trace(tmp_path, EARLY_FINISH[:1]), strict=True).start()
    first, second = Client(replay.address[1]), Client(replay.address[1])
    try:
        first.link.start()
        first.pump(lambda: first.link.state == OPEN)
        second.link.start()
        second.pump(lambda: replay.mismatches)
    finally:
        first.close()
        second.close()
        replay.stop()
    assert replay.mismatches == ["connection 2: the trace has only 1"]


@pytest.mark.parametrize("event_first", [True, False])
def test_what_shares_a_millisecond_goes_in_the_recorded_order(tmp_path, event_first):
    """Found in review: a reply always went before an event recorded at the same offset (Windows' clock ticks in
    about 16 ms, so they often share one), which undid an early finish."""
    run, finished, reply = EARLY_FINISH[1], _event(1004, "activity.finished", 8), _reply(1004, 9, {"activity_id": "a1"})
    records = [EARLY_FINISH[0], run] + ([finished, reply] if event_first else [reply, finished])
    with ReplayStationServer(_hand_trace(tmp_path, records), strict=True) as replay:
        client = Client(replay.address[1])
        try:
            client.link.start()
            client.call("tests.run", pos=1, test_ids=["t1"])
            client.pump(lambda: client.notes)
        finally:
            client.close()
    expected = ["activity.finished", "reply tests.run"]
    assert client.order == (expected if event_first else expected[::-1])


def test_a_rotated_trace_starts_partway_through_its_connection(tmp_path):
    """Found in review: a trace rotated mid-connection has no `opened`, and nothing of it was played."""
    records = [_reply(990, 4, {"value": 1}),   # answers a request from before the rotation
               {**EARLY_FINISH[1], "conn": 3}, {**_event(1002, "activity.progress", 7), "conn": 3},
               {**_reply(1003, 9, {"activity_id": "a1"}), "conn": 3}]
    records[0] = {**records[0], "conn": 3}
    with ReplayStationServer(_hand_trace(tmp_path, records), strict=True) as replay:
        client = Client(replay.address[1])
        try:
            client.link.start()
            raw, error = client.call("tests.run", pos=1, test_ids=["t1"])
            client.pump(lambda: client.notes)
        finally:
            client.close()
        warnings = replay.warnings
    assert error is None and raw == {"activity_id": "a1"}
    assert client.order == ["activity.progress", "reply tests.run"]   # the orphan reply wasn't sent
    assert len(warnings) == 1 and "reply to request 4" in warnings[0]


def test_a_frame_that_wasnt_json_is_sent_again_as_it_was(tmp_path):
    records = EARLY_FINISH[:2] + [{"t_ms": 1001, "conn": 1, "dir": "rx", "not_json": "{oops"}]
    with ReplayStationServer(_hand_trace(tmp_path, records), strict=True) as replay:
        client = Client(replay.address[1])
        try:
            client.link.start()
            _, error = client.call("tests.run", pos=1, test_ids=["t1"])
        finally:
            client.close()
    assert error.code == ErrorCode.INTERNAL and "isn't JSON-RPC" in error.message


@pytest.mark.parametrize("speed", [-1, float("nan"), float("inf"), 1e-300])
def test_a_speed_that_cant_be_played_is_refused(tmp_path, speed):
    with pytest.raises(ValueError, match="replay speed"):
        ReplayStationServer(_hand_trace(tmp_path, EARLY_FINISH), speed=speed)
