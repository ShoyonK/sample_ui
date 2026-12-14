"""The question at startup (H-RUN-14): which DUT position, then Connect opens a session there with the
configuration on Setup, or Not now leaves the window as it was."""

from __future__ import annotations

import pytest
from PyQt5.QtCore import Qt, QtMsgType

from debug_harness.app.application import Application
from dh_support import SESSION_OPEN_MS, DebugHarness
from test_harness_safety import Held
from qml_driver import FIRST_FRAME_MS, Ui


def asking(tmp_path, configured: bool = True) -> DebugHarness:
    """The harness as the app starts it: the question shows before the station has answered."""
    h = DebugHarness(tmp_path, start=False)
    if configured:
        h.configure()
    h.container.start(ask_position=True)
    return h


def test_it_asks_with_the_position_used_last_time_chosen(qapp, tmp_path):
    first = DebugHarness(tmp_path / "home")
    first.setup.setChoice("position", "3")
    first.container.stop()                   # writes the draft, as quitting does

    h = DebugHarness(tmp_path / "home", start=False)
    held = Held(h.fake, "hello")
    h.container.start(ask_position=True)
    vm = h.shell.startup
    assert vm.shown and not vm.waiting
    assert vm.positions == ["Position 1", "Position 2", "Position 3", "Position 4"]
    assert vm.currentIndex == 2
    assert vm.positionText == "The station hasn't answered yet"
    held.release()
    h.advance(0)
    assert vm.positionText == "Free"


def test_connect_opens_a_session_on_the_chosen_position(qapp, tmp_path):
    h = asking(tmp_path)
    h.advance(0)
    vm = h.shell.startup
    vm.choose(1)
    assert vm.currentIndex == 1 and vm.positionText == "Free"
    vm.connectPosition()
    h.advance(0)
    assert not vm.shown
    assert h.container.state.position == 2
    assert h.shell.page == "run"                          # the session's progress shows there
    h.advance(SESSION_OPEN_MS)
    facts = h.container.state.facts
    assert facts is not None and facts.session is not None and facts.session.state == "open"
    assert facts.dut_connected
    assert h.shell.sessionOpen


def test_connect_before_the_station_answers_waits_for_it(qapp, tmp_path):
    h = DebugHarness(tmp_path, start=False)
    h.configure()
    held = Held(h.fake, "hello")
    h.container.start(ask_position=True)
    vm = h.shell.startup
    vm.connectPosition()
    assert vm.shown and vm.waiting
    assert vm.positionText == "Waiting for the station and the DUT config…"
    h.advance(SESSION_OPEN_MS)
    assert vm.waiting and not h.shell.sessionOpen
    held.release()
    h.advance(SESSION_OPEN_MS)
    assert not vm.shown
    assert h.shell.sessionOpen


def test_a_configuration_with_errors_opens_nothing_and_shows_setup(qapp, tmp_path):
    h = asking(tmp_path, configured=False)
    h.advance(0)
    h.shell.navigate("tests")
    h.shell.startup.connectPosition()
    h.advance(SESSION_OPEN_MS)
    assert not h.shell.startup.shown
    assert not h.shell.sessionOpen and h.container.state.facts.session is None
    assert h.shell.page == "setup"
    assert h.shell.statusMessage == ("No session opened on position 1: fix the configuration on Setup, then use "
                                     "Open session")


def test_a_position_with_a_fault_isnt_opened_and_says_why(qapp, tmp_path):
    h = asking(tmp_path)
    h.fake.set_fault(2, "runner_crashed")
    h.advance(0)
    vm = h.shell.startup
    vm.choose(1)
    assert vm.positionText == "Has a fault (runner_crashed): it has to be recovered before a session can open"
    vm.connectPosition()
    h.advance(SESSION_OPEN_MS)
    assert not vm.shown and not h.shell.sessionOpen
    assert h.shell.statusMessage == ("No session opened on position 2: the position has a fault (runner_crashed): "
                                     "recover it first")


def test_not_now_leaves_the_window_as_it_was(qapp, tmp_path):
    h = asking(tmp_path)
    h.advance(0)
    h.shell.startup.notNow()
    h.advance(SESSION_OPEN_MS)
    assert not h.shell.startup.shown
    assert not h.shell.sessionOpen
    assert h.shell.canOpenSession                         # Open session is still there for later


def test_without_the_question_nothing_is_asked(dh):
    assert not dh.shell.startup.shown


# ---- the real window ----------------------------------------------------------------------------------------

@pytest.fixture
def window(qapp, qtbot, tmp_path):
    # configured once the window is up: a window opened on a valid configuration warns of a layout loop in the
    # Setup page's Power card, which isn't this question's
    h = asking(tmp_path, configured=False)
    app = Application(qapp, h.container)
    try:
        app.load()
        h.configure()
        app.window.resize(1440, 900)
        qtbot.waitExposed(app.window)
        qtbot.wait(FIRST_FRAME_MS)
    except BaseException:
        app.shutdown()
        raise
    ui = Ui(app, qtbot)
    yield h, ui
    app.shutdown()


@pytest.fixture(autouse=True)
def no_qml_warnings(qtlog):
    yield
    problems = [r.message for r in qtlog.records
                if r.type in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg)
                and "QFontDatabase" not in r.message and "Note that Qt no longer ships fonts" not in r.message
                and "This plugin does not support raise()" not in r.message]
    assert problems == []


def test_the_window_asks_then_connects(window):
    h, ui = window
    h.advance(0)
    ui.settle()
    assert ui.visible("startupDialog")
    assert ui.text("startupPositionState") == "Free"
    ui.click("segment_Position 2")
    ui.click("startupConnectButton")
    h.advance(SESSION_OPEN_MS)
    ui.wait_for(lambda: not ui.visible("startupDialog"))
    assert h.container.state.position == 2 and h.shell.sessionOpen


def test_escape_is_not_now(window):
    h, ui = window
    h.advance(0)
    ui.settle()
    ui._key(Qt.Key_Escape, "\x1b")
    ui.wait_for(lambda: not ui.visible("startupDialog"))
    assert not h.shell.sessionOpen

