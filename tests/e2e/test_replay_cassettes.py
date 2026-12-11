"""The real window and the real ApiStationGateway against recorded station traffic: cassettes (tests/cassettes).

Each test replays its cassette through ReplayStationServer in strict mode, as fast as it goes, and does what the
user did when it was recorded: any request the cassette has no reply for fails the test, and so does a recorded
request the window never sent. The cassettes here were recorded from the fake station over TCP; one recorded on
a real bench (`sibench --backend api --record-trace <file>`) is played the same way.

To record them again (after a change in what the window asks the station):

    uv run pytest tests/e2e/test_replay_cassettes.py --record-cassettes

Each journey then runs twice: against the fake station over TCP with the wire recorded to its cassette, then
against the replay. What the station does on its own in a journey (a DUT already connected, the station going
away) is done to the fake while recording; on replay the cassette does it.

The data logger isn't in a cassette: it polls on a timer, so how many reads it makes depends on the clock, and a
strict replay would fail on the difference.
"""

from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import pytest

from pages import FIRST_FRAME_MS, RegistersPage, Ui
from station_client.trace import Trace, TraceRecord, read_trace, write_records
from sibench_ui.app.application import Application
from sibench_ui.app.launch import build_app
from sibench_ui.gateway.api.client import ApiStationGateway
from sibench_ui.gateway.fake.fake_station import FakeStationGateway
from sibench_ui.gateway.fake.server import FakeStationServer, serve
from sibench_ui.gateway.replay import ReplayStationServer

CASSETTES = Path(__file__).resolve().parents[1] / "cassettes"
REG = "BUFC.LPMODE"


class Station:
    """What the station does on its own during a journey: done to the fake while recording, nothing on replay
    (the cassette has it)."""

    def __init__(self, server: Optional[FakeStationServer] = None) -> None:
        self.server = server

    def run(self, fn: Callable[[FakeStationGateway], Any]) -> None:
        if self.server is not None:
            server = self.server
            server.scheduler.run(lambda: fn(server.fake))

    def go_away(self) -> None:
        """The station service restarts: every connection to it drops."""
        if self.server is not None:
            self.server.drop_connections()


Journey = Callable[[Application, Any, Station], None]


def _launch(qtbot, home: Path, address: Any, record: Optional[Path] = None) -> Application:
    host, port = address
    app, _ = build_app("api", home=home, seed_demo=True, dumps=home / "dumps", host=host, port=port,
                       record_trace=record)
    try:
        app.load()
        app.window.resize(1600, 950)
        qtbot.waitExposed(app.window)
        qtbot.wait(FIRST_FRAME_MS)
        app.container.start(autoconnect=False, position=1)
    except BaseException:
        app.shutdown()
        raise
    return app


def _record(name: str, journey: Journey, qtbot, tmp_path: Path, prepare: Callable[[FakeStationGateway], Any],
            edit: Optional[Callable[[Path], None]]) -> None:
    path = CASSETTES / f"{name}.jsonl"
    server, _ = serve(port=0, scenario="disconnected_at_start")
    try:
        station = Station(server)
        station.run(prepare)
        app = _launch(qtbot, tmp_path / "record", server.address, record=path)
        try:
            journey(app, qtbot, station)
        finally:
            app.shutdown()
    finally:
        server.stop()
    if edit is not None:
        edit(path)


def play(name: str, journey: Journey, qtbot, tmp_path: Path, record: bool,
         prepare: Callable[[FakeStationGateway], Any] = lambda fake: None,
         edit: Optional[Callable[[Path], None]] = None) -> Trace:
    """Records the cassette when asked, then replays it strictly with the journey. Returns the wire as the window
    saw it during the replay (recorded on its side), to check what it received and in what order."""
    if record:
        _record(name, journey, qtbot, tmp_path, prepare, edit)
    path = CASSETTES / f"{name}.jsonl"
    assert path.exists(), f"{path} is missing: run with --record-cassettes"
    seen = tmp_path / "replayed.jsonl"
    with ReplayStationServer(path, strict=True, speed=0) as replay:
        app = _launch(qtbot, tmp_path / "replay", replay.address, record=seen)
        try:
            journey(app, qtbot, Station())
        finally:
            app.shutdown()
        # what the window sent last (as it closed) reaches the replay station a moment later
        deadline = time.monotonic() + 2
        while replay.unplayed() and time.monotonic() < deadline:
            qtbot.wait(20)
        assert replay.mismatches == [], "the window sent requests the cassette has no reply for"
        assert replay.unplayed() == [], "the window didn't send requests the cassette recorded"
        assert replay.warnings == []
    return read_trace(seen)


@pytest.fixture
def record_cassettes(request) -> bool:
    return bool(request.config.getoption("--record-cassettes"))


def _sent(name: str) -> List[str]:
    return [r.method or "" for r in read_trace(CASSETTES / f"{name}.jsonl").by_dir("tx")]


def _read_a_register(app: Application, qtbot) -> None:
    page = RegistersPage(app, qtbot)
    page.open_register(REG)
    page.click("readButton")
    page.wait_for(lambda: page.value_text().startswith("0x"))


# ---- the journeys ------------------------------------------------------------------------------------------------

def test_a_dut_connected_before_the_window_opened_is_shown_connected(qtbot, tmp_path, record_cassettes):
    def journey(app: Application, qtbot: Any, station: Station) -> None:
        ui = Ui(app, qtbot)
        ui.wait_for(lambda: app.container.state.connected, timeout=5000)
        _read_a_register(app, qtbot)

    play("preconnected_dut", journey, qtbot, tmp_path, record_cassettes, prepare=lambda fake: fake.connect_dut(1))
    assert "dut.connect" not in _sent("preconnected_dut")   # the window never connected it itself


def _finish_before_reply(path: Path) -> None:
    """The run's activity events moved ahead of its tests.run reply, at the reply's time: a station whose test
    finished before it answered (the race a fast test causes)."""
    trace = read_trace(path)
    records = trace.records
    run = next(i for i, r in enumerate(records) if r.is_request and r.method == "tests.run")
    reply = next(i for i, request in trace.replies().items() if request == run)
    activity = records[reply].msg["result"]["activity_id"]
    moved = [i for i, r in enumerate(records) if r.is_event and str(r.method).startswith("activity.")
             and r.params.get("data", {}).get("activity_id") == activity]
    order = [i for i in range(len(records)) if i not in moved]
    at = order.index(reply)
    order[at:at] = moved
    seq: Dict[int, int] = {}   # renumbered in the new order, or the client sees the moved events as a gap
    edited: List[TraceRecord] = []
    for i in order:
        record = records[i]
        if i in moved:
            record = replace(record, t_ms=records[reply].t_ms)
        if record.seq is not None:
            seq[record.conn] = seq.get(record.conn, 0) + 1
            record = replace(record, msg={**record.msg, "params": {**record.params, "seq": seq[record.conn]}})
        edited.append(record)
    write_records(path, trace.header, edited)


def test_a_test_that_finished_before_its_run_was_answered_still_shows_its_result(qtbot, tmp_path,
                                                                                    record_cassettes):
    def journey(app: Application, qtbot: Any, station: Station) -> None:
        ui = Ui(app, qtbot)
        ui.wait_for(lambda: app.container.state.connected, timeout=5000)
        ui.navigate("tests")
        ui.wait_for(lambda: ui.exists("testCheck_sample_test_1"))
        ui.click("testCheck_sample_test_1")
        ui.wait_for(lambda: ui.enabled("runTestsButton"))
        ui.click("runTestsButton")
        ui.wait_for(lambda: ui.exists("testStatus_sample_test_1") and ui.text("testStatus_sample_test_1") == "Pass",
                    timeout=5000)
        ui.wait_for(lambda: not ui.enabled("stopTestsButton"))

    seen = play("fast_test_early_finish", journey, qtbot, tmp_path, record_cassettes,
                prepare=lambda fake: fake.connect_dut(1), edit=_finish_before_reply)
    # the window really received the finish before the reply (the cassette's file order isn't enough: found in
    # review, the replay sent a reply first when the two shared a millisecond)
    replies = seen.replies()
    run = next(i for i, r in enumerate(seen.records) if r.is_request and r.method == "tests.run")
    reply = next(i for i, request in replies.items() if request == run)
    finished = next(i for i, r in enumerate(seen.records) if r.method == "activity.finished")
    assert run < finished < reply


def test_switching_dut_pauses_its_watch_list_and_shows_the_other_duts_registers(qtbot, tmp_path, record_cassettes):
    def journey(app: Application, qtbot: Any, station: Station) -> None:
        ui = Ui(app, qtbot)
        shell: Any = app.container.shell
        state = app.container.state
        ui.wait_for(lambda: state.connected, timeout=5000)
        RegistersPage(app, qtbot).open_register(REG)
        field = app.container.services.catalog.register(REG).fields[0].full_name
        shell.registerShortcuts.addToWatch(field)   # what a field row's watch button does
        ui.navigate("watch")
        ui.wait_for(lambda: ui.exists("segment_Live"))
        ui.click("segment_Live")
        ui.wait_for(lambda: shell.watch.live and ui.exists(f"watchRow_{field}"), timeout=5000)
        shell.state.setPosition(2)   # what the top bar's DUT picker does
        ui.wait_for(lambda: not shell.watch.live and app.container.services.catalog.position == 2, timeout=5000)
        ui.wait_for(lambda: app.container.services.catalog.register(REG) is not None, timeout=5000)
        shell.state.setPosition(1)
        ui.wait_for(lambda: app.container.services.catalog.position == 1
                    and app.container.services.catalog.register(REG) is not None, timeout=5000)

    def two_duts(fake: FakeStationGateway) -> None:
        fake.connect_dut(1)
        fake.connect_dut(2)

    play("dut_switch_watch", journey, qtbot, tmp_path, record_cassettes, prepare=two_duts)
    sent = _sent("dut_switch_watch")
    assert "registers.watch" in sent and "registers.unwatch" in sent


def test_the_window_recovers_when_the_station_restarts(qtbot, tmp_path, record_cassettes):
    def journey(app: Application, qtbot: Any, station: Station) -> None:
        ui = Ui(app, qtbot)
        gateway = app.container.gateway
        assert isinstance(gateway, ApiStationGateway)
        ui.wait_for(lambda: app.container.state.connected, timeout=5000)
        _read_a_register(app, qtbot)
        station.go_away()
        ui.wait_for(lambda: any("Reconnected to the station" in line.text
                                for line in app.container.services.log.lines), timeout=5000)
        ui.wait_for(lambda: app.container.state.connected, timeout=5000)
        page = RegistersPage(app, qtbot)   # the tree comes back and the register opens again
        page.wait_for(lambda: page.exists("detailTitle") and page.text("detailTitle") == REG
                      and page.enabled("readButton"), timeout=5000)
        page.click("readButton")
        page.wait_for(lambda: page.value_text().startswith("0x"))

    play("station_restart", journey, qtbot, tmp_path, record_cassettes, prepare=lambda fake: fake.connect_dut(1))
    links = [(r.conn, r.event) for r in read_trace(CASSETTES / "station_restart.jsonl").by_dir("link")]
    assert (1, "closed") in links and (2, "opened") in links


# ---- the replay backend itself ---------------------------------------------------------------------------------

def test_the_replay_backend_plays_a_cassette_in_the_app(qapp, qtbot, tmp_path):
    app, scenario = build_app("replay", home=tmp_path, seed_demo=True, dumps=tmp_path / "dumps",
                              replay_trace=CASSETTES / "preconnected_dut.jsonl", replay_speed=0)
    try:
        assert not scenario.autoconnect and "Replay of preconnected_dut.jsonl" in app.container.state.backend_label
        app.load()
        qtbot.waitExposed(app.window)
        app.container.start(autoconnect=False, position=1)
        qtbot.waitUntil(lambda: app.container.state.connected, timeout=5000)
    finally:
        app.shutdown()


def test_the_replay_backend_needs_a_trace_it_can_read(tmp_path):
    with pytest.raises(SystemExit, match="--trace"):
        build_app("replay")
    with pytest.raises(SystemExit, match="Can't replay .*missing.jsonl"):
        build_app("replay", home=tmp_path, replay_trace=tmp_path / "missing.jsonl")
    with pytest.raises(SystemExit, match="replay speed"):
        build_app("replay", home=tmp_path, replay_trace=CASSETTES / "preconnected_dut.jsonl", replay_speed=-1)


def test_the_replay_speed_option_refuses_what_cant_be_played():
    from sibench_ui.app.launch import _parse
    assert _parse(["--replay-speed", "0.25"]).replay_speed == 0.25 and _parse([]).replay_speed == 1.0
    for bad in ("-1", "nan", "inf", "1e-300", "fast"):
        with pytest.raises(SystemExit):
            _parse(["--replay-speed", bad])


def test_a_recorded_app_session_leaves_ui_breadcrumbs(qapp, qtbot, tmp_path):
    """--record-trace on the app: the wire and what the user did, in one file."""
    path = tmp_path / "session.jsonl"
    app, _ = build_app("fake-tcp", "happy", home=tmp_path, seed_demo=False, dumps=tmp_path / "dumps",
                       record_trace=path)
    try:
        app.load()
        qtbot.waitExposed(app.window)
        app.container.start(autoconnect=True, position=1)
        qtbot.waitUntil(lambda: app.container.state.connected, timeout=5000)
        Ui(app, qtbot).navigate("watch")
    finally:
        app.shutdown()
    trace = read_trace(path)
    assert trace.header["client"] == "sibench-gui" and trace.header["backend"] == "fake-tcp"
    ui = list(trace.by_dir("ui"))
    assert (ui[-1].event, ui[-1].fields) == ("navigate", {"page": "watch"})
    sent = [r.method for r in trace.by_dir("tx")]
    assert sent[:3] == ["sys.hello", "sys.subscribe", "sys.status"] and "dut.connect" in sent
    assert list(trace.by_dir("link"))[-1].deliberate


def test_a_window_that_asks_for_more_than_the_cassette_recorded_fails_the_replay(qtbot, tmp_path):
    def journey(app: Application, qtbot: Any, station: Station) -> None:
        Ui(app, qtbot).wait_for(lambda: app.container.state.connected, timeout=5000)
        _read_a_register(app, qtbot)
        settled: List[Any] = []
        app.container.gateway.read_register(1, "BUFC.CTRL").then(settled.append, settled.append)
        qtbot.waitUntil(lambda: bool(settled), timeout=5000)

    with pytest.raises(AssertionError, match="no reply for"):
        play("preconnected_dut", journey, qtbot, tmp_path, record=False)
