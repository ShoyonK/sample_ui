"""End-to-end journeys through the real QML window (docs/FRONTEND_PLAN.md section 7.5).

The other pages: hardware config, system info, sessions, diffs, radio, PRS, instruments, advanced (console, custom functions, memory), DUT control and test execution.
"""

import pytest
from PyQt5.QtCore import Qt
from pages import Dialogs, SCROLL_MS, Ui, console_text


@pytest.mark.req("32.validate")
def test_hardware_config_validation_in_the_real_page(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("settings")
    ui.wait_for(lambda: ui.exists("hwPortField"))
    assert ui.enabled("hwPortField") is False  # off until "Use a specific RPC address" is checked
    ui.click("hwOverrideBox")
    ui.wait_for(lambda: ui.enabled("hwPortField"))
    ui.click("hwPortField")
    for ch in "99999":
        ui._key(0, ch)
    ui.wait_for(lambda: ui.find("hwPortField").property("invalid") is True)
    assert ui.enabled("hwSaveButton") is False
    ui.click("hwTimeoutField")  # leave the field, then come back: the click selects the old value
    ui.click("hwPortField")
    for ch in "10002":
        ui._key(0, ch)
    ui.wait_for(lambda: ui.enabled("hwSaveButton"))
    ui.click("hwSaveButton")
    ui.wait_for(lambda: ui.text("hwStatus") == "Configuration saved successfully!")


@pytest.mark.req("31.info")
def test_system_info_tabs_in_the_real_page(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("settings")
    ui.wait_for(lambda: ui.exists("segment_RPC Information"))
    ui.click("segment_RPC Information")
    assert running.h.shell.systemInfo.tabIndex == 2
    assert {r["key"] for r in running.h.shell.systemInfo.currentRows} == {"Host", "Port", "Timeout"}


@pytest.mark.req("34.load")
def test_load_a_session_from_the_browser(running, qtbot):
    ui = Ui(running.app, qtbot)
    running.h.services.sessions.save("demo session")
    running.h.services.favorites.remove("MODEM.CTRL")
    ui.navigate("settings")
    ui.wait_for(lambda: ui.exists("loadSessionButton"))
    ui.click("loadSessionButton")
    ui.wait_for(lambda: ui.visible("sessionBrowser"))
    ui.wait_for(lambda: ui.exists("sessionRow_demo session"))
    ui.click("sessionRow_demo session")
    ui.click("sessionLoadButton")
    ui.wait_for(lambda: ui.visible("confirmDialog"))
    ui.click("confirmAcceptButton")
    ui.wait_for(lambda: not ui.visible("sessionBrowser"))
    assert "MODEM.CTRL" in running.h.services.favorites.names


@pytest.mark.req("12.take")
def test_take_a_dump_then_diff_it_against_live_values(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("dumps")
    ui.wait_for(lambda: ui.exists("takeDumpButton") and ui.enabled("takeDumpButton"))
    ui.click("takeDumpButton")
    ui.wait_for(lambda: ui.visible("dumpPicker"))
    ui.click("dumpPeripheral_BUFC")
    ui.click("dumpStartButton")
    ui.wait_for(lambda: ui.visible("promptDialog"))
    ui.click("promptSubmitButton")
    ui.wait_for(lambda: ui.exists("dump_dump") and not ui.visible("promptDialog"))

    running.h.select("BUFC.LPMODE")
    running.h.shell.detail.write("0x3")
    ui.click("dump_dump")
    ui.wait_for(lambda: ui.enabled("diffLiveButton"))
    ui.click("diffLiveButton")
    ui.wait_for(lambda: ui.exists("diff_BUFC.LPMODE"))
    assert ui.text("comparisonSummary").startswith("1 register differs")


@pytest.mark.req("21.compare")
def test_radio_calculator_diff_from_the_dumps_page(running, qtbot):
    from pathlib import Path
    ui = Ui(running.app, qtbot)
    sample = Path(__file__).resolve().parents[2] / "docs" / "samples" / "PHY_demo.cfg"
    running.h.container.dialogs.choose_open_file = lambda *_: str(sample)  # instead of the Windows dialog
    ui.navigate("dumps")
    ui.wait_for(lambda: ui.exists("radioDiffButton") and ui.enabled("radioDiffButton"))
    ui.click("radioDiffButton")
    ui.wait_for(lambda: ui.visible("dumpPicker"))
    ui.click("dumpPeripheral_USART0")  # uncheck it
    ui.click("dumpStartButton")
    ui.wait_for(lambda: ui.exists("radio_MODEM.CTRL.DEMODSEL")
                and not ui.visible("dumpPicker") and not ui.visible("dumpProgressDialog"))
    assert running.h.shell.comparison.resultSummary == "\u2713 7 Matches | \u26A0 2 Mismatches | \u274C 1 Errors"
    assert [ui.text(n) for n in ("radioMatchCount", "radioMismatchCount", "radioErrorCount")] == \
        ["7 matches", "2 mismatches", "1 error"]
    ui.click("radioSort_status")
    ui.wait_for(lambda: running.h.shell.comparison.sortColumn == "status")
    ui.click("comparisonHelp")  # click keeps the explanation open
    ui.wait_for(lambda: ui.visible("comparisonHelpPopup"))
    assert "Mismatch" in ui.find("comparisonHelpPopup").property("contentItem").property("text")


@pytest.mark.req("24.apply")
def test_route_a_prs_signal_then_remove_it(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("radio")
    ui.wait_for(lambda: ui.exists("prsApplyButton") and ui.enabled("prsApplyButton"))
    ui.click("prsApplyButton")
    ui.wait_for(lambda: ui.exists("prsRemove_PA0"))
    ui.click("prsRemove_PA0")
    ui.wait_for(lambda: running.h.shell.prs.routes.count == 0)
    assert running.h.services.history.entries[-1].target == "GPIO.PORTA_MODEL.MODE0"


def test_instruments_apply_the_signal_generator_and_capture_on_the_eca(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("instruments")
    ui.wait_for(lambda: ui.exists("sgApplyButton") and ui.enabled("sgApplyButton"))
    ui.click("sgApplyButton")
    ui.wait_for(lambda: ui.text("sgStatus") == "Configuration applied")
    ui.click("segment_RF on")
    ui.wait_for(lambda: running.h.fake.bench.rf_on)
    ui.click("rfConnectButton")
    ui.wait_for(lambda: ui.text("rfCurrent") == "DUT 1 is on TX_PATH")
    flick = ui.find("page_instruments").property("item").property("contentItem")   # scroll down to the ECA card
    flick.setProperty("contentY", max(0, flick.property("contentHeight") - flick.property("height")))
    ui.settle(SCROLL_MS)
    ui.click("ecaCaptureButton")
    running.h.scheduler.advance(2000)                  # the fake's capture steps run on test time
    ui.wait_for(lambda: ui.exists("ecaPlot_PA_EN") and ui.exists("ecaMeasure_RX_EN"), timeout=8000)
    assert not ui.visible("ecaEmpty")


def test_instruments_chamber_shows_the_live_reading(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("instruments")
    ui.wait_for(lambda: ui.exists("chActual") and ui.text("chActual") == "23.0 °C")
    assert ui.text("chTrend") == "Stable"


def test_advanced_console_and_custom_function_share_variables(running, qtbot):
    ui = Ui(running.app, qtbot)
    shell = running.h.shell
    ui.navigate("advanced")
    ui.wait_for(lambda: ui.visible("consoleInputArea"))
    ui.type_text("consoleInputArea", "x = 6 * 7")
    ui.type_text("consoleInputArea", "x")
    ui.wait_for(lambda: "\n42" in console_text(shell.pyConsole))
    ui._key(Qt.Key_Up, "")                                  # history: back to the last command
    ui.wait_for(lambda: ui.text("consoleInputArea") == "x")

    running.h.services.functions.create("double_x")
    running.h.services.functions.set_code("double_x", "return x * 2\n")
    ui.click("segment_Custom functions")
    ui.click("function_double_x")
    ui.wait_for(lambda: ui.enabled("functionRunButton"))
    ui.click("functionRunButton")
    ui.wait_for(lambda: "84" in console_text(shell.customFunctions))


def test_the_dut_control_page_executes_a_method(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.click("nav_dut_control")
    ui.wait_for(lambda: ui.exists("api_LPW"))
    ui.click("api_LPW")
    ui.click("api_lpw.radio")
    ui.click("api_lpw.radio.SetPower")
    ui.wait_for(lambda: ui.visible("param_power_dbm"))
    ui.type_text("param_power_dbm", "5", enter=False)
    ui.wait_for(lambda: ui.enabled("apiExecuteButton"))
    ui.click("apiExecuteButton")
    ui.wait_for(lambda: "Result (float): 5.0" in console_text(running.h.shell.dutControl))


def test_advanced_memory_read_and_confirmed_write(running, qtbot):
    ui, dialogs = Ui(running.app, qtbot), Dialogs(running.app, qtbot)
    ui.navigate("advanced")
    ui.click("segment_Memory")
    ui.wait_for(lambda: ui.enabled("memoryReadButton"))
    ui.click("memoryReadButton")
    ui.wait_for(lambda: running.h.shell.memory.rows.count == 16)
    assert "SiBench fake RAM" in running.h.shell.memory.rows.items[0]["ascii"]
    ui.click("segment_DWords")
    ui.type_text("memoryWriteValueField", "0x12345678", enter=False)
    ui.click("memoryWriteButton")
    ui.wait_for(dialogs.confirm_open)
    dialogs.accept_confirm()
    ui.wait_for(lambda: running.h.shell.memory.rows.items[0]["cells"][0] == {"t": "0x12345678", "c": True})


@pytest.mark.req("33.run")
def test_check_tests_run_them_and_read_a_failure(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("tests")
    ui.wait_for(lambda: ui.exists("testCheck_sample_test_3"))
    assert not ui.enabled("runTestsButton") and not ui.enabled("stopTestsButton")
    ui.click("testCheck_sample_test_1")
    ui.click("testCheck_sample_test_3")
    ui.wait_for(lambda: ui.enabled("runTestsButton"))
    assert ui.find("testCheck_sample_test_3").property("checked") is True
    ui.click("runTestsButton")
    running.h.scheduler.advance(150)
    ui.wait_for(lambda: ui.enabled("stopTestsButton") and ui.text("currentTestLabel") == "Current test: Sample test 1")
    running.h.scheduler.run_pending()
    ui.wait_for(lambda: ui.exists("testStatus_sample_test_3"))
    assert ui.text("testStatus_sample_test_1") == "Pass" and ui.text("testStatus_sample_test_3") == "Fail"
    ui.click("testResult_sample_test_3")
    ui.wait_for(lambda: ui.find("testOutput").property("title") == "Output · Sample test 3")
    assert ui.enabled("exportTestResultsButton") and not ui.enabled("stopTestsButton")



def test_what_is_typed_in_a_prompt_survives_an_alert(running, qtbot):
    """Found in review #5: every dialog shared one change signal, so an alert or confirm arriving while a prompt was
    open reset the prompt's fields to their defaults."""
    from sibench_ui.models.dialogs import Alert, PromptField, PromptRequest
    ui = Ui(running.app, qtbot)
    dialogs = running.h.container.dialogs
    answers = []
    dialogs.prompt_request(PromptRequest("Name it", [PromptField("name", "Name", "default")])).then(answers.append)
    ui.wait_for(lambda: ui.visible("promptField_name"))
    ui.type_text("promptField_name", "typed", enter=False)
    typed = ui.text("promptField_name")
    assert typed != "default"
    dialogs.show_alert(Alert("Something else", "happened", "error"))
    ui.wait_for(lambda: ui.visible("alertDialog"))
    assert ui.text("promptField_name") == typed
    dialogs.dismissAlert()
    ui.wait_for(lambda: not ui.visible("alertDialog"))
    ui.click("promptSubmitButton")
    ui.wait_for(lambda: bool(answers))
    assert answers == [{"name": typed}]
