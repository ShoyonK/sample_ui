"""sibench-trace (station_client/trace_inspect.py): the timeline, the problems it marks, the latencies, and the
scrubbed copy."""

from __future__ import annotations

import runpy
import sys
from pathlib import Path
from typing import Any, Dict, List

from station_client import trace_inspect as inspect_trace
from station_client.trace import dumps, read_trace

ROOT = Path(__file__).resolve().parents[2]


def _write(path: Path, header: Dict[str, Any], records: List[Dict[str, Any]], tail: bytes = b"") -> Path:
    path.write_bytes(b"".join(dumps(r) + b"\n" for r in [header] + records) + tail)
    return path


def _tx(t, conn, rid, method, **params):
    return {"t_ms": t, "conn": conn, "dir": "tx", "msg": {"jsonrpc": "2.0", "id": rid, "method": method,
                                                          "params": {**params, "_meta": {"timeout_ms": 5000}}}}


def _ok(t, conn, rid, result):
    return {"t_ms": t, "conn": conn, "dir": "rx", "msg": {"jsonrpc": "2.0", "id": rid, "result": result}}


def _event(t, conn, method, seq, data):
    return {"t_ms": t, "conn": conn, "dir": "rx",
            "msg": {"jsonrpc": "2.0", "method": method, "params": {"seq": seq, "data": data}}}


HEADER = {"v": 1, "kind": "header", "client": "sibench-gui", "host": "bench-07.lab.example", "port": 47800}


def _sample(tmp_path: Path) -> Path:
    return _write(tmp_path / "t.jsonl", HEADER, [
        {"t_ms": 0, "conn": 1, "dir": "link", "event": "opened"},
        _tx(1, 1, 1, "registers.read", pos=1, name="A"),
        _ok(5, 1, 1, {"value": 1}),
        _tx(6, 1, 2, "registers.read", pos=1, name="B"),
        _ok(26, 1, 2, {"value": 2}),
        _tx(30, 1, 3, "tests.run", pos=1, ids=["t1"]),
        _event(32, 1, "activity.finished", 1, {"id": "a1"}),   # before its run's reply
        _ok(40, 1, 3, {"activity_id": "a1"}),
        _event(50, 1, "status.changed", 4, {}),                 # seq 2 and 3 lost
        {"t_ms": 60, "conn": 1, "dir": "ui", "event": "navigate", "page": "watch"},
        _tx(70, 1, 4, "registers.write", pos=1, name="A", value=3),
        {"t_ms": 71, "conn": 1, "dir": "rx", "msg": {"jsonrpc": "2.0", "id": 4, "error": {
            "code": -32002, "message": "registers.write didn't finish", "data": {"reason": "timeout"}}}},
        _tx(80, 1, 5, "sys.status"),
        {"t_ms": 90, "conn": 1, "dir": "link", "event": "closed", "reason": "Lost the connection to the station"},
        {"t_ms": 600, "conn": 2, "dir": "link", "event": "opened"},
        {"t_ms": 900, "conn": 2, "dir": "link", "event": "closed", "reason": "closed", "deliberate": True},
    ])


def test_the_analysis_pairs_replies_and_finds_gaps_drops_and_missing_replies(tmp_path):
    analysis = inspect_trace.analyze(read_trace(_sample(tmp_path)))
    latencies = {(e.method, e.request.request_id): e.latency_ms for e in analysis.exchanges}
    assert latencies == {("registers.read", 1): 4, ("registers.read", 2): 20, ("tests.run", 3): 10,
                         ("registers.write", 4): 1, ("sys.status", 5): None}
    assert list(analysis.gaps.values()) == [(2, 4)]
    assert len(analysis.drops) == 1   # the deliberate close isn't a loss


def test_the_timeline_marks_errors_gaps_drops_and_unanswered_requests(tmp_path, capsys):
    assert inspect_trace.main([str(_sample(tmp_path)), "--no-color"]) == 0
    out = capsys.readouterr().out
    assert "Trace: client=sibench-gui" in out
    assert "-> registers.read #1 {\"pos\":1,\"name\":\"A\"}" in out and "_meta" not in out
    assert "<- registers.read #1 4 ms" in out
    assert "<~ activity.finished seq 1" in out
    assert "[GAP: 2 events lost]" in out
    assert "** navigate page=\"watch\"" in out
    assert "[TIMEOUT] timeout: registers.write didn't finish" in out
    assert "-> sys.status #5 {}  [NO REPLY]" in out
    assert "connection closed: Lost the connection to the station  [LOST]" in out
    assert "Problems: 2 event(s) lost in 1 seq gap(s); 1 connection(s) lost; 1 error reply; " \
           "1 request(s) never answered" in out
    assert "\033[" not in out


def test_the_stats_give_per_method_percentiles(tmp_path, capsys):
    assert inspect_trace.main([str(_sample(tmp_path)), "--stats", "--no-color"]) == 0
    out = capsys.readouterr().out
    row = next(line for line in out.splitlines() if line.startswith("registers.read"))
    assert row.split() == ["registers.read", "2", "0", "0", "4", "20", "20"]
    assert "-> " not in out   # no timeline
    assert inspect_trace.percentile([5, 1, 3, 2, 4], 0.5) == 3 and inspect_trace.percentile([7], 0.95) == 7


def test_a_trace_cut_off_by_a_crash_is_read_with_a_warning(tmp_path, capsys):
    path = _write(tmp_path / "t.jsonl", HEADER, [_tx(1, 1, 1, "sys.status")], tail=b'{"t_ms": 2, "conn": 1, "di')
    assert inspect_trace.main([str(path), "--no-color"]) == 0
    captured = capsys.readouterr()
    assert "isn't whole JSON" in captured.err and "-> sys.status #1" in captured.out


def test_a_missing_trace_is_an_error_not_a_crash(tmp_path, capsys):
    assert inspect_trace.main([str(tmp_path / "missing.jsonl")]) == 2
    assert "Can't read" in capsys.readouterr().err


def test_the_scrubbed_copy_has_no_host_or_user_names(tmp_path, monkeypatch):
    monkeypatch.setenv("USERNAME", "jdoe")
    monkeypatch.setenv("USER", "jdoe")
    path = _write(tmp_path / "t.jsonl", HEADER, [
        {"t_ms": 0, "conn": 1, "dir": "link", "event": "opened"},
        _tx(1, 1, 1, "dut.connect", pos=1, config_type="EFR32", config_file="C:\\Users\\jdoe\\cfg\\board.cfg"),
        _ok(2, 1, 1, {"log": "/home/someone/out.txt on bench-07.lab.example", "who": "JDoe"}),
    ])
    out = tmp_path / "scrubbed.jsonl"
    assert inspect_trace.main([str(path), "--scrub", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "jdoe" not in text.lower() and "someone" not in text and "bench-07" not in text
    scrubbed = read_trace(out)
    assert scrubbed.header["host"] == "<host>"
    assert scrubbed.records[1].params["config_file"] == "C:\\Users\\<user>\\cfg\\board.cfg"
    assert scrubbed.records[2].msg["result"]["log"] == "/home/<user>/out.txt on <host>"
    assert len(scrubbed.records) == 3


def test_scrubbing_a_short_common_user_name_leaves_methods_and_register_names_alone(tmp_path):
    """Found in review: a lab account called "test" turned tests.run into <user>s.run, and so on."""
    path = _write(tmp_path / "t.jsonl", HEADER, [
        _tx(1, 1, 1, "tests.run", pos=1, test_ids=["sample_test_1"]),
        _tx(2, 1, 2, "registers.read", pos=1, name="DEVINFO.TEST_MODE"),
        _ok(3, 1, 2, {"note": "run by test on C:\\Users\\test\\x", "who": "Test"}),
        {"t_ms": 4, "conn": 1, "dir": "ui", "event": "navigate", "page": "tests"},
    ])
    out = tmp_path / "scrubbed.jsonl"
    inspect_trace.scrub(read_trace(path), out, user="test")
    run, read, reply, ui = read_trace(out).records
    assert run.method == "tests.run" and run.params["test_ids"] == ["sample_test_1"]
    assert read.params["name"] == "DEVINFO.TEST_MODE"
    assert reply.msg["result"] == {"note": "run by <user> on C:\\Users\\<user>\\x", "who": "<user>"}
    assert ui.event == "navigate" and ui.fields == {"page": "tests"}
    assert read_trace(out).header["client"] == "sibench-gui"


def test_a_trace_with_no_header_is_scrubbed_without_inventing_one(tmp_path):
    path = tmp_path / "t.jsonl"
    path.write_bytes(dumps(_tx(1, 1, 1, "sys.status")) + b"\n")
    out = tmp_path / "scrubbed.jsonl"
    inspect_trace.scrub(read_trace(path), out, user="")
    assert out.read_bytes().count(b"\n") == 1 and read_trace(out).header == {}


def test_a_scrubbed_copy_that_cant_be_written_is_an_error_not_a_crash(tmp_path, capsys):
    blocker = tmp_path / "file"
    blocker.write_text("")
    assert inspect_trace.main([str(_sample(tmp_path)), "--scrub", str(blocker / "out.jsonl")]) == 2
    assert "Can't write" in capsys.readouterr().err


def test_a_frame_that_wasnt_json_is_marked(tmp_path, capsys):
    path = _write(tmp_path / "t.jsonl", HEADER, [{"t_ms": 1, "conn": 1, "dir": "rx", "not_json": "garbage"}])
    assert inspect_trace.main([str(path), "--no-color"]) == 0
    out = capsys.readouterr().out
    assert '<- not JSON: "garbage"' in out and "1 frame(s) that weren't JSON" in out


def test_the_script_in_scripts_runs_the_same_command(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["inspect_trace.py", str(_sample(tmp_path)), "--stats", "--no-color"])
    try:
        runpy.run_path(str(ROOT / "scripts" / "inspect_trace.py"), run_name="__main__")
    except SystemExit as exc:
        assert exc.code == 0
    assert "registers.read" in capsys.readouterr().out
