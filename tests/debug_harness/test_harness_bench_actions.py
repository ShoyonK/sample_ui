"""Open in SiBench (H-EXT-1) and Disconnect DUT (H-EXT-2)."""

from __future__ import annotations

import pytest

from dh_support import PMON, RUN_MS, DebugHarness
from debug_harness.app.sibench import sibench_command
from debug_harness.gateway.fake.station import STEP_MS
from debug_harness.models.tests import COMPLETED_WITH_FAILURES


@pytest.fixture
def dh(tmp_path) -> DebugHarness:
    return DebugHarness(tmp_path)


def _console(dh: DebugHarness):
    return [line.text for line in dh.container.console_log.lines]


def test_open_in_sibench_needs_a_session_and_starts_it_on_the_position(dh):
    assert not dh.shell.canOpenSibench and dh.shell.openSibenchWhy == "Needs an open session"
    dh.open_session()
    assert dh.shell.canOpenSibench
    dh.shell.openSibench()
    assert dh.launched == [1]
    assert dh.shell.statusMessage == "Started SiBench on position 1 (process 4242)"
    assert "Started SiBench on position 1 (process 4242)" in _console(dh)


def test_a_sibench_that_cant_start_says_why(dh):
    dh.open_session()

    def refuse(position: int) -> int:
        raise FileNotFoundError(2, "The system cannot find the file specified")
    dh.container.bench._launch = refuse
    dh.shell.openSibench()
    assert dh.shell.statusMessage == "SiBench didn't start: The system cannot find the file specified"


def test_sibench_is_started_by_its_command_line_on_that_position():
    command = sibench_command(3)
    assert command[1:3] == ["-m", "sibench_ui"] and command[-2:] == ["--position", "3"]


def test_disconnect_is_offered_only_while_the_dut_is_connected(dh):
    dh.configure()
    assert not dh.shell.showDisconnect and dh.shell.disconnectWhy == "The DUT isn't connected"
    dh.open_session()
    assert dh.shell.showDisconnect and dh.shell.canDisconnect


def test_disconnect_asks_names_the_bench_and_needs_a_reason(dh):
    dh.open_session()
    dh.shell.disconnectDut()
    assert dh.shell.confirmKind == "disconnect" and dh.shell.confirmNeedsReason
    assert dh.shell.confirmTitle == "Disconnect the DUT on LAB-FAKE-01, position 1?"
    assert "EFR32" in dh.shell.confirmText and "may fail" in dh.shell.confirmText
    dh.shell.setConfirmReason("   ")
    dh.shell.confirm()
    assert dh.shell.confirmError == "Say why the DUT is being disconnected"
    assert dh.fake.facts(1).dut_connected


def test_disconnect_records_who_when_and_why_then_disconnects(dh):
    dh.container.bench._user = lambda: "bench-user"
    dh.open_session()
    dh.shell.disconnectDut()
    dh.shell.setConfirmReason("Swapping the  board")
    dh.shell.confirm()
    assert dh.shell.confirmKind == ""
    asked, answered = dh.container.console_log.lines[-2:]
    assert asked.level == "warning"
    assert asked.text == "bench-user asked to disconnect the DUT on LAB-FAKE-01, position 1 (EFR32): Swapping the board"
    assert answered.text == "The DUT on position 1 is disconnected"
    assert not dh.fake.facts(1).dut_connected and dh.shell.statusMessage == "DUT disconnected"
    assert not dh.shell.showDisconnect


def test_disconnect_waits_while_the_session_is_cleaned_up(dh):
    dh.open_session()
    dh.shell.closeSession()
    assert dh.fake.facts(1).dut_connected
    assert not dh.shell.canDisconnect and dh.shell.disconnectWhy == "Wait until the current activity ends"


def test_a_second_disconnect_isnt_sent_while_the_first_is_on_its_way(dh):
    dh.open_session()
    sent = []
    dh.container.bench._dut = type("Slow", (), {"disconnect_dut": lambda self, p: sent.append(p) or Pending()})()
    assert dh.container.bench.disconnect("Swapping the board") == ""
    assert not dh.shell.canDisconnect and dh.shell.disconnectWhy == "The DUT is being disconnected already"
    assert dh.container.bench.disconnect("Swapping the board") == "The DUT is being disconnected already"
    assert sent == [1]


class Pending:
    """A call the station hasn't answered."""

    def then(self, *_):
        return self


def test_cancelling_disconnect_changes_nothing(dh):
    dh.open_session()
    dh.shell.disconnectDut()
    dh.shell.setConfirmReason("oops")
    dh.shell.cancelConfirm()
    assert dh.shell.confirmKind == "" and dh.fake.facts(1).dut_connected


def test_a_test_running_when_the_dut_is_disconnected_fails(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    dh.run.start()
    dh.advance(STEP_MS // 2)
    dh.shell.disconnectDut()
    dh.shell.setConfirmReason("Board overheating")
    dh.shell.confirm()
    dh.advance(RUN_MS)
    assert dh.container.runs.current.result.outcome == COMPLETED_WITH_FAILURES
    assert "The DUT was disconnected" in dh.run.steps.get(0)["failure"]
