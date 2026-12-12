"""station_client.trace: the wire flight recorder. A Link given a TraceRecorder writes what crosses the wire; the
recorder caps frames and files when asked, never fails its caller, and its traces read back even when cut off."""

from __future__ import annotations

import datetime as dt
import os
from pathlib import Path
from typing import Any, List

import pytest

from test_link import LinkHarness

from station_client.link import LOST, OPEN, OPENED
from station_client.trace import TraceRecord, TraceRecorder, dumps, loads, prune_traces, read_trace


class _Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def _wire(path: Path) -> List[Any]:
    """The trace as (conn, dir, what) triples: the method, "reply" with its id, or the link event."""
    out = []
    for r in read_trace(path).records:
        if r.direction == "link":
            out.append((r.conn, "link", r.event + (" (deliberate)" if r.deliberate else "")))
        elif r.direction in ("tx", "rx"):
            out.append((r.conn, r.direction, r.method or f"reply {r.request_id}"))
        else:
            out.append((r.conn, r.direction, r.event))
    return out


def test_a_link_records_requests_replies_events_and_a_drop_then_the_reconnect(tmp_path):
    path = tmp_path / "trace.jsonl"
    recorder = TraceRecorder(path, client="link-test", host="127.0.0.1")
    h = LinkHarness(tracer=recorder)
    try:
        h.link.open()
        h.link.subscribe(["status"], 5000, lambda *_: None)
        h.wait(h.send("dut.connect", pos=1, config_type="EFR32", config_file=""))
        recorder.record_ui("set_position", position=1)
        h.pump(lambda: any(n.method == "status.changed" for n in h.notes))
        h.server.drop_connections()
        h.pump(lambda: LOST in h.kinds() and h.link.state == OPEN and OPENED in h.kinds()[h.kinds().index(LOST):])
    finally:
        h.close()

    trace = read_trace(path)
    assert trace.warnings == []
    assert trace.header["client"] == "link-test" and trace.header["v"] == 1 and "started_wall" in trace.header
    wire = _wire(path)
    assert wire[:2] == [(1, "link", "opened"), (1, "tx", "sys.subscribe")]
    assert (1, "rx", "reply 1") in wire
    assert (1, "tx", "dut.connect") in wire and (1, "rx", "status.changed") in wire
    assert (1, "ui", "set_position") in wire
    dropped = wire.index((1, "link", "closed"))
    assert wire[dropped + 1] == (2, "link", "opened")
    assert (2, "tx", "sys.subscribe") in wire[dropped:]   # the link asked again on the new connection
    assert wire[-1] == (2, "link", "closed (deliberate)")  # close() ended it on purpose
    times = [r.t_ms for r in trace.records]
    assert times == sorted(times)
    assert recorder.closed   # closed with the link


def test_requests_carry_their_call_options_and_replies_their_ids(tmp_path):
    path = tmp_path / "trace.jsonl"
    h = LinkHarness(tracer=TraceRecorder(path))
    try:
        h.link.open()
        h.wait(h.send("sys.hello", client="x", protocol=2))
    finally:
        h.close()
    trace = read_trace(path)
    tx, rx = next(trace.by_dir("tx")), next(trace.by_dir("rx"))
    assert tx.is_request and tx.method == "sys.hello" and tx.params["_meta"] == {"timeout_ms": 5000}
    assert rx.is_reply and rx.request_id == tx.request_id and "result" in rx.msg
    assert trace.replies() == {trace.records.index(rx): trace.records.index(tx)}


def test_a_frame_that_isnt_json_is_recorded_beside_no_message(tmp_path):
    with TraceRecorder(tmp_path / "t.jsonl") as recorder:
        recorder.on_rx_invalid(b"\xff\xfegarbage" + b"x" * 1000)
    record = read_trace(tmp_path / "t.jsonl").records[0]
    assert record.msg is None and record.not_json.endswith("garbage" + "x" * 503)
    assert recorder.closed


def test_times_count_from_the_start_and_never_go_back(tmp_path):
    clock = _Clock()
    recorder = TraceRecorder(tmp_path / "t.jsonl", clock=clock)
    clock.now += 0.25
    recorder.on_link("opened")
    clock.now -= 1   # a clock that stepped back can't reorder the lines
    recorder.on_tx({"id": 1, "method": "sys.status"})
    recorder.close()
    assert [(r.t_ms, r.conn) for r in read_trace(tmp_path / "t.jsonl").records] == [(250, 1), (250, 1)]


def test_a_flight_recorder_keeps_a_big_frame_as_a_summary_beside_it(tmp_path):
    with TraceRecorder(tmp_path / "t.jsonl", max_frame_bytes=500) as recorder:
        recorder.on_rx({"jsonrpc": "2.0", "id": 7, "result": {"data": "x" * 2000}})
        recorder.on_rx({"jsonrpc": "2.0", "id": 8, "result": {"data": "small"}})
    big, small = read_trace(tmp_path / "t.jsonl").records
    assert big.msg == {"jsonrpc": "2.0", "id": 7} and big.truncated_bytes > 2000   # the message itself untouched
    assert small.msg["result"] == {"data": "small"} and small.truncated_bytes is None


def test_a_lossless_capture_keeps_every_frame_whole(tmp_path):
    with TraceRecorder(tmp_path / "t.jsonl") as recorder:
        recorder.on_rx({"jsonrpc": "2.0", "id": 7, "result": {"data": "x" * 400_000}})
    assert read_trace(tmp_path / "t.jsonl").records[0].msg["result"]["data"] == "x" * 400_000


def test_a_full_file_moves_to_dot_one_and_a_new_one_starts_with_the_header(tmp_path):
    path = tmp_path / "t.jsonl"
    with TraceRecorder(path, max_file_bytes=2000, client="c") as recorder:
        recorder.on_link("opened")
        for i in range(60):
            recorder.on_tx({"jsonrpc": "2.0", "id": i, "method": "registers.read", "params": {"pos": 1}})
    older = path.with_name("t.jsonl.1")
    assert older.exists() and path.stat().st_size <= 2000 and older.stat().st_size <= 2000
    current = read_trace(path)
    assert current.header["client"] == "c" and current.header["rotated"] is True
    assert current.records[-1].request_id == 59 and current.records[-1].conn == 1   # numbering carries on


def test_a_file_that_cant_be_written_stops_the_recording_without_failing_the_caller(tmp_path, caplog):
    blocker = tmp_path / "not_a_folder"
    blocker.write_text("")
    with TraceRecorder(blocker / "t.jsonl") as recorder:
        recorder.on_tx({"id": 1, "method": "sys.status"})
        recorder.record_ui("navigate", page="watch")
    assert recorder.failed
    assert sum("Stopped recording" in r.message for r in caplog.records) == 1


def test_a_write_that_fails_later_is_logged_once(tmp_path, caplog):
    recorder = TraceRecorder(tmp_path / "t.jsonl")

    class Full:
        def write(self, _: bytes) -> None:
            raise OSError(28, "No space left on device")

        def close(self) -> None:
            pass

    recorder._file = Full()  # type: ignore[assignment]
    for _ in range(3):
        recorder.on_tx({"id": 1, "method": "sys.status"})
    assert recorder.failed
    assert sum("No space left" in r.message for r in caplog.records) == 1


def test_values_json_has_no_form_for_are_still_written(tmp_path):
    with TraceRecorder(tmp_path / "t.jsonl") as recorder:
        recorder.on_rx({"id": 1, "result": {"value": 1 << 70, "path": Path("a"), "nan": float("nan")}})
        # past 64 bits, so the standard library writes it: with a key that isn't a string as well
        recorder.on_rx({"id": 2, "result": {(1, 2): 1 << 70, 3: float("inf")}})
    first, second = [r.msg["result"] for r in read_trace(tmp_path / "t.jsonl").records]
    assert first["value"] == 1 << 70 and "a" in first["path"] and first["nan"] is None
    assert second == {"(1, 2)": 1 << 70, "3": None}


def test_a_structure_that_contains_itself_becomes_a_note():
    loop: List[Any] = [1 << 70]
    loop.append(loop)
    assert "_unwritable" in loads(dumps({"msg": loop}))


def test_sorted_keys_are_the_same_text_whatever_the_order():
    assert dumps({"b": 1, "a": [1 << 70]}, sort_keys=True) == dumps({"a": [1 << 70], "b": 1}, sort_keys=True)


def test_a_record_survives_the_round_trip_with_its_breadcrumb_fields():
    raw = {"t_ms": 5, "conn": 2, "dir": "ui", "event": "navigate", "page": "watch"}
    record = TraceRecord.from_json(raw)
    assert record.fields == {"page": "watch"} and record.to_json() == raw
    lost = TraceRecord.from_json({"t_ms": 9, "conn": 2, "dir": "link", "event": "closed", "reason": "gone"})
    assert lost.lost and not TraceRecord.from_json({**lost.to_json(), "deliberate": True}).lost
    event = TraceRecord.from_json({"t_ms": 1, "conn": 1, "dir": "rx",
                                   "msg": {"jsonrpc": "2.0", "method": "status.changed", "params": {"seq": True}}})
    assert event.is_event and event.seq is None   # a bool is no seq


def test_a_line_cut_off_by_a_crash_or_that_isnt_a_record_is_skipped_with_a_warning(tmp_path):
    path = tmp_path / "t.jsonl"
    with TraceRecorder(path) as recorder:
        recorder.on_link("opened")
        recorder.on_tx({"id": 1, "method": "sys.status"})
    with path.open("ab") as file:
        file.write(b'{"t_ms": "soon", "conn": 1, "dir": "rx"}\n')
        file.write('{"t_ms": 9, "conn": 1, "dir": "rx", "msg": {"id": 1, "resu'.encode("utf-8"))
    trace = read_trace(path)
    assert len(trace.records) == 2
    assert len(trace.warnings) == 2 and "no t_ms" in trace.warnings[0] and "last line" in trace.warnings[1]


def test_a_flight_recorder_names_its_trace_by_time_and_process_and_deletes_old_ones(tmp_path):
    now = dt.datetime(2026, 12, 10, 20, 42, 0)
    old = tmp_path / "trace_20261101_080000.jsonl"
    recent = tmp_path / "trace_20261201_080000_77.jsonl.1"
    unrelated = tmp_path / "notes.txt"
    for path in (old, recent, unrelated):
        path.write_text("{}\n")
    os.utime(old, (now.timestamp() - 31 * 86400,) * 2)
    os.utime(recent, (now.timestamp() - 9 * 86400,) * 2)
    os.utime(unrelated, (now.timestamp() - 90 * 86400,) * 2)
    with TraceRecorder.flight_recorder(tmp_path, now=now, client="c") as recorder:
        pass
    assert recorder.path.name == f"trace_20261210_204200_{os.getpid()}.jsonl"
    assert recorder.max_frame_bytes == 256 * 1024 and recorder.max_file_bytes == 25 * 1024 * 1024
    assert not old.exists() and recent.exists() and unrelated.exists()
    assert prune_traces(tmp_path / "missing") == []


@pytest.mark.parametrize("raw", [{"conn": 1, "dir": "rx"}, {"t_ms": 1, "conn": 1, "dir": "sideways"},
                                 {"t_ms": 1, "conn": 1, "dir": "rx", "msg": [1]}])
def test_a_line_that_isnt_a_record_is_refused(raw):
    with pytest.raises(ValueError):
        TraceRecord.from_json(raw)
