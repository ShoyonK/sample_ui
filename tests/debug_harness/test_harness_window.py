"""The real Debug Harness window, driven like a user: clicks and typing on named elements (qml_driver.Ui).

Time is the ManualScheduler's, so nothing sleeps for the station; any QML warning fails the test.
"""

from __future__ import annotations

import pytest
from PyQt5.QtCore import QPointF, Qt, QtMsgType
from PyQt5.QtGui import QGuiApplication

from debug_harness.app.application import Application
from debug_harness.domains.tests.service import CHECK_PAUSE_MS
from dh_support import PMON, RUN_MS, SESSION_OPEN_MS, SWEEP, DebugHarness
from qml_driver import FIRST_FRAME_MS, THEME_SWITCH_MS, Ui


class HarnessWindow(Ui):
    def __init__(self, app: Application, h: DebugHarness, qtbot) -> None:
        super().__init__(app, qtbot)
        self.h = h

    def advance(self, ms: int) -> None:
        self.h.advance(ms)
        self.settle()

    def open_tree_to(self, *keys: str) -> None:
        for key in keys:
            self.click(f"tree_{key}")


@pytest.fixture
def window(qapp, qtbot, tmp_path):
    h = DebugHarness(tmp_path)
    app = Application(qapp, h.container)
    try:
        app.load()
        app.window.resize(1440, 900)
        qtbot.waitExposed(app.window)
        qtbot.wait(FIRST_FRAME_MS)
    except BaseException:
        app.shutdown()
        raise
    yield HarnessWindow(app, h, qtbot)
    app.shutdown()


@pytest.fixture(autouse=True)
def no_qml_warnings(qtlog):
    yield
    problems = [r.message for r in qtlog.records
                if r.type in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg)
                and "QFontDatabase" not in r.message and "Note that Qt no longer ships fonts" not in r.message
                and "This plugin does not support raise()" not in r.message]
    assert problems == []


def test_the_window_opens_on_setup_unconfigured(window):
    assert window.text("statePill") == "Unconfigured"
    assert not window.enabled("sessionButton")
    assert window.find("sessionButton").property("tip") == "Fix the configuration on Setup first"
    assert window.text("statusStation") == "LAB-FAKE-01 · release 2.4.1 · protocol 3"


def test_the_window_opens_on_a_valid_configuration_without_warnings(qapp, qtbot, tmp_path):
    # opened with a saved valid configuration and the station's answer already in: the Setup page lays out quietly
    h = DebugHarness(tmp_path)
    h.configure()
    h.advance(1000)
    app = Application(qapp, h.container)
    try:
        app.load()
        app.window.resize(1440, 900)
        qtbot.waitExposed(app.window)
        qtbot.wait(FIRST_FRAME_MS)
        assert Ui(app, qtbot).text("statePill") == "Ready"
    finally:
        app.shutdown()


def test_typing_a_bad_value_shows_its_problem_and_a_good_one_clears_it(window):
    window.type_text("outputDirField", r"C:\out", enter=False)
    assert window.text("statePill") == "Ready"
    window.type_text("temperatureField", "hot", enter=False)
    assert window.visible("temperatureError") and window.text("temperatureError") == "Enter a number"
    assert window.text("setupProblems") == "1 problem" and window.text("statePill") == "Unconfigured"
    window.type_text("temperatureField", "-20", enter=False)
    assert not window.visible("temperatureError") and window.text("statePill") == "Ready"


def test_a_rail_typed_above_its_limit_is_marked(window):
    window.type_text("railVoltage_VDD_PA", "4.2", enter=False)
    assert window.find("railVoltage_VDD_PA").property("invalid")


def test_open_a_session_run_an_instance_and_see_it_pass(window):
    window.type_text("outputDirField", r"C:\out", enter=False)
    window.click("sessionButton")
    window.advance(SESSION_OPEN_MS)
    assert window.text("statePill") == "Initialized" and window.text("sessionButton") == "Close session"
    window.navigate("tests")
    window.open_tree_to("gp_test_suite", "gp_test_suite/GpPmonTest", PMON)
    window.wait_for(lambda: window.text("instanceName") == PMON)
    assert window.enabled("runTestButton")
    window.click("runTestButton")
    # the plan first: nothing runs until Start (H-RUN-5)
    assert window.h.shell.page == "run" and window.text("runOutcome") == "Not started"
    assert window.visible("planFacts") and window.text("statePill") == "Initialized"
    window.click("startButton")
    assert window.text("statePill") == "Running" and not window.visible("startButton")
    window.advance(RUN_MS)
    assert window.text("runOutcome") == "Passed" and window.text("stepStatus_s1") == "Passed"
    assert window.text("statePill") == "Initialized"


def test_a_failing_run_shows_the_failure_on_its_step(window):
    window.h.fake.script_failure(SWEEP, "gain too low")
    window.h.open_session()
    window.h.choose(SWEEP)
    window.navigate("tests")
    window.click("runTestButton")
    window.click("startButton")
    window.advance(RUN_MS)
    assert window.text("runOutcome") == "Finished with failures"
    assert window.text("stepStatus_s1") == "Failed"
    assert window.text("runSummary") == "0 passed · 1 failed · 0 cancelled"
    window.click("copyFailure_s1")      # H-OUT-5
    assert "AssertionError: gain too low" in QGuiApplication.clipboard().text()


def test_cancel_from_the_run_page(window):
    window.h.open_session()
    window.h.choose(PMON)
    window.h.tests.runTest()
    window.h.run.start()
    window.navigate("run")
    window.click("abortButton")
    assert window.text("statePill") == "Cancelling"
    window.advance(RUN_MS)
    assert window.text("runOutcome") == "Cancelled"


def test_collapse_all_closes_the_tree(window):
    window.navigate("tests")
    window.open_tree_to("rx_block_test_suite")
    assert window.exists("tree_rx_block_test_suite/lpw")
    window.click("collapseAllButton")
    window.wait_for(lambda: not window.exists("tree_rx_block_test_suite/lpw"))


def test_save_and_load_a_profile_through_the_dialog(window):
    window.type_text("outputDirField", r"C:\out", enter=False)
    window.type_text("temperatureField", "-20", enter=False)
    window.click("saveProfileButton")
    window.wait_for(lambda: window.visible("profileNameField"))
    window.type_text("profileNameField", "cold", enter=False)
    window.click("profileOkButton")
    window.wait_for(lambda: not window.find("profileDialog").property("visible"))
    window.type_text("temperatureField", "85", enter=False)
    window.click("loadProfileButton")
    window.wait_for(lambda: window.visible("profileBox"))
    window.click("profileOkButton")
    window.wait_for(lambda: window.text("temperatureField") == "-20")


def test_recover_appears_only_after_a_fault(window):
    assert not window.visible("recoverButton")
    window.h.fake.set_fault(1, "tripped")
    window.settle()
    assert window.visible("recoverButton") and window.text("statePill") == "Failed"
    window.click("recoverButton")
    window.wait_for(lambda: window.visible("confirmDialog"))
    assert window.visible("recoverButton") and window.text("confirmOkButton") == "Recover"
    window.click("confirmOkButton")
    window.wait_for(lambda: not window.visible("recoverButton"))


def test_dark_mode_and_zoom_from_the_window(window):
    window.click("themeButton")
    window.settle(THEME_SWITCH_MS)
    assert window.h.shell.darkMode
    window.h.shell.zoomIn()
    window.settle()
    assert window.text("statusZoom") == "110%"


def test_every_page_loads_without_warnings(window):
    for page in ("tests", "sequences", "run", "diagnostics", "settings", "setup"):
        window.navigate(page)
        assert window.h.shell.page == page


def test_revert_from_the_window(window):
    window.h.choose(PMON)
    window.navigate("tests")
    saved = window.h.tests.text
    window.h.tests.editText("junk")
    window.settle()
    window.click("revertButton")
    assert window.h.tests.text == saved and not window.enabled("revertButton")


def test_position_is_locked_on_setup_while_a_session_is_open(window):
    assert not window.visible("positionNote") and window.enabled("positionBox")
    window.h.open_session()
    window.settle()
    assert not window.enabled("positionBox")
    assert window.text("positionNote") == "Close the session on position 1 first"


# ---- the second review -------------------------------------------------------------------------------------------

def test_the_profile_dialog_starts_empty_keeps_its_title_while_closing_and_closes_on_escape(window):
    window.type_text("outputDirField", r"C:\out", enter=False)
    window.click("saveProfileButton")
    window.wait_for(lambda: window.visible("profileNameField"))
    window.type_text("profileNameField", "cold", enter=False)
    window.click("profileOkButton")
    assert window.text("profileTitle") == "Save Profile"      # not "Load Profile" while it fades out
    window.wait_for(lambda: not window.find("profileDialog").property("visible"))
    window.click("saveProfileButton")
    window.wait_for(lambda: window.visible("profileNameField"))
    assert window.text("profileNameField") == "" and not window.enabled("profileOkButton")
    window._key(Qt.Key_Escape, "\x1b")
    window.wait_for(lambda: not window.find("profileDialog").property("visible"))
    assert window.h.setup.profileMode == ""


def test_closing_the_window_with_a_session_open_asks_and_closes_the_session_first(window):
    window.h.open_session()
    window.settle()
    window.app.window.close()
    window.wait_for(lambda: window.visible("confirmDialog"))
    assert window.app.window.isVisible() and window.text("confirmOkButton") == "Close session and quit"
    window.click("confirmOkButton")
    window.advance(RUN_MS)
    window.wait_for(lambda: not window.app.window.isVisible())
    assert window.h.fake.facts(1).session is None


def test_the_top_bar_and_run_buttons_fit_at_the_smallest_window_and_largest_text(window):
    window.app.window.resize(1100, 680)
    for _ in range(5):
        window.h.shell.zoomIn()
    window.navigate("tests")
    window.h.choose(PMON)
    window.settle()
    right = window.app.window.width()
    for name in ("runTestButton", "runOnceButton", "loadProfileButton", "themeButton"):
        item = window.find(name)
        edge = item.mapToScene(QPointF(item.width(), 0)).x()
        assert window.visible(name) and edge <= right - 8, name
    assert window.find("instanceEditor").height() > 100


def test_a_bad_value_typed_in_the_xml_is_marked_at_its_line_and_its_problem_goes_there(window):
    window.navigate("tests")
    window.h.choose(PMON)
    window.settle()
    area = window.find("codeEditorArea")
    area.setProperty("text", window.h.tests.text.replace('value="20"', 'value="1e3"'))   # as if typed
    window.advance(CHECK_PAUSE_MS)
    assert window.text("problemChip") == "1 problem"
    assert window.find("codeEditorLine_7").property("error") and not window.find("codeEditorLine_6").property("error")
    assert window.text("problem_0").startswith("Line 7: DC_meas_AvgNum")
    window.click("problem_0")
    text = str(area.property("text"))
    assert area.property("cursorPosition") == len("\n".join(text.split("\n")[:6])) + 1


def test_a_windows_file_opens_in_the_editor_unedited(window):
    window.h.fake.edit_on_disk(PMON, window.h.fake.instance_text(PMON).replace("\n", "\r\n"))
    window.navigate("tests")
    window.h.choose(PMON)
    window.settle()
    assert not window.h.tests.edited and not window.enabled("revertButton")


def test_tab_doesnt_change_a_read_only_editor(window):
    window.navigate("tests")
    window.h.choose(PMON)
    window.settle()
    window.find("instanceEditor").setProperty("readOnly", True)
    area = window.find("codeEditorArea")
    before = str(area.property("text"))
    area.forceActiveFocus()
    window._key(Qt.Key_Tab, "\t")
    window.settle()
    assert str(area.property("text")) == before and not window.h.tests.edited
