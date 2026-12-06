"""End-to-end journeys through the real QML window (docs/FRONTEND_PLAN.md section 7.5).

Actions and sequences: the real dialogs, the docked actions panel, formulas and generated code.
"""

import pytest
from PyQt5.QtCore import Qt
from pages import Dialogs, RegistersPage, Ui


@pytest.mark.req("14.abort")
def test_run_and_abort_a_sequence(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("sequences")
    ui.wait_for(lambda: ui.exists("runSequenceButton"))
    ui.click("runSequenceButton")
    running.h.scheduler.advance(500)
    ui.wait_for(lambda: ui.text("runSequenceButton") == "Abort")
    ui.click("runSequenceButton")
    running.h.scheduler.run_pending()
    ui.wait_for(lambda: ui.text("runSequenceButton") == "Run")
    assert running.h.shell.sequences.statusText == "Failed"


@pytest.mark.req("13.view")
def test_view_and_edit_an_action_in_the_real_dialogs(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("actions")
    ui.wait_for(lambda: ui.exists("actionRow_ble_1m_rx_setup"))
    ui.click("actionRow_ble_1m_rx_setup")
    ui.click("actionsViewButton")
    ui.wait_for(lambda: ui.visible("actionViewDialog"))
    assert "rf switch" in ui.find("actionViewText").property("text")
    ui.click("actionViewCloseButton")
    ui.wait_for(lambda: not ui.visible("actionViewDialog"))

    ui.click("actionsEditButton")
    ui.wait_for(lambda: ui.visible("actionEditDialog"))
    ui.wait_for(lambda: ui.exists("editValue_3"))
    ui.type_text("editValue_3", "1", enter=False)
    ui.click("actionEditSaveButton")
    ui.wait_for(lambda: not ui.visible("actionEditDialog"))
    assert running.h.services.actions.get("ble_1m_rx_setup").operations[3]["value"] == 1


@pytest.mark.req("14.edit-steps")
def test_reorder_a_sequence_with_the_buttons(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("sequences")
    ui.wait_for(lambda: ui.exists("step_siggen_2440_0dbm"))
    ui.click("step_siggen_2440_0dbm")
    ui.click("stepUpButton")
    order = running.h.services.sequences.sequences["ble_rx_bringup"]
    assert order == ["reconnect_rpc", "siggen_2440_0dbm", "ble_1m_rx_setup"]
    ui.click("removeStepButton")
    assert running.h.services.sequences.sequences["ble_rx_bringup"] == ["reconnect_rpc", "ble_1m_rx_setup"]


@pytest.mark.req("14.add-from-actions")
def test_add_checked_actions_to_an_existing_sequence_through_the_dropdown(running, qtbot):
    from PyQt5.QtCore import Qt
    ui = Ui(running.app, qtbot)
    ui.navigate("actions")
    ui.wait_for(lambda: ui.exists("actionAddToSequenceButton"))
    ui.click("actionAddToSequenceButton")
    ui.wait_for(lambda: ui.visible("promptDialog"))
    combo = ui.find("promptChoice_sequence")
    combo.setProperty("currentIndex", 2)  # "lp_mode_check"
    combo.activated.emit(2)
    ui.click("promptSubmitButton")
    ui.wait_for(lambda: len(running.h.services.sequences.sequences["lp_mode_check"]) == 4)


@pytest.mark.req("11.test")
def test_formula_dialog_test_and_save(running, qtbot):
    page = RegistersPage(running.app, qtbot)
    page.open_register("GPIO.PA_DOUT")
    page.click("formulaButton_DOUT")
    page.wait_for(lambda: page.visible("formulaDialog"))
    page.click("formulaExample_2")
    page.click("formulaTestButton")
    page.wait_for(lambda: "0.080566 V" in page.text("formulaTestResult"))
    page.click("formulaSaveButton")
    page.wait_for(lambda: not page.visible("formulaDialog"))
    assert running.h.services.annotations.formula("GPIO.PA_DOUT.DOUT") == ("x * 3.3 / 4096", "V")


@pytest.mark.req("16.dialog")
def test_generate_code_opens_the_code_dialog(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.click("actionsCodeButton")
    ui.wait_for(lambda: ui.visible("codeDialog"))
    assert "Generated code from SiBench Actions" in ui.find("codeText").property("text") or \
        "Generated" in ui.find("codeText").property("text")
    ui.click("codeCloseButton")
    ui.wait_for(lambda: not ui.visible("codeDialog"))


@pytest.mark.req("13.panel")
def test_the_docked_actions_panel_checks_all_reorders_and_deletes(running, qtbot):
    ui = Ui(running.app, qtbot)
    vm = running.h.shell.actions
    ui.wait_for(lambda: ui.visible("actionsAllCheck"))
    assert ui.text("actionsCheckedLabel") == "3 of 4 checked"
    ui.click("actionsAllCheck")                        # some checked: checks them all
    ui.wait_for(lambda: vm.checkedCount == 4)
    assert ui.find("actionsAllCheck").property("checkState") == 2
    ui.click("actionsAllCheck")                        # all checked: unchecks them all
    ui.wait_for(lambda: vm.checkedCount == 0)
    assert ui.text("actionsCheckedLabel") == "0 of 4 checked"

    assert not ui.enabled("dockActionUpButton")        # nothing selected yet
    ui.click("actionRow_siggen_2440_0dbm")
    ui.click("dockActionUpButton")
    assert list(running.h.services.actions.actions)[1] == "siggen_2440_0dbm"
    ui.click("dockActionDownButton")
    assert list(running.h.services.actions.actions)[2] == "siggen_2440_0dbm"
    ui.click("dockActionDeleteButton")
    assert "siggen_2440_0dbm" not in running.h.services.actions.actions
    ui.click("dockActionDeleteAllButton")
    dialogs = Dialogs(running.app, qtbot)
    ui.wait_for(dialogs.confirm_open)
    dialogs.accept_confirm()
    ui.wait_for(lambda: vm.total == 0)
    assert ui.text("actionsCheckedLabel") == "No actions"


@pytest.mark.req("13.delete")
def test_ctrl_click_several_actions_and_delete_them(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.wait_for(lambda: ui.visible("actionRow_lpmode_on"))
    ui.click("actionRow_lpmode_on")
    ui.click_item(ui.find("actionRow_reconnect_rpc"), modifiers=Qt.ControlModifier)
    assert running.h.shell.actions.selectedCount == 2
    assert not ui.enabled("actionsRunButton") and not ui.enabled("dockActionUpButton")
    ui.click("dockActionDeleteButton")
    dialogs = Dialogs(running.app, qtbot)
    ui.wait_for(dialogs.confirm_open)
    dialogs.accept_confirm()
    ui.wait_for(lambda: running.h.shell.actions.total == 2)
    assert list(running.h.services.actions.actions) == ["ble_1m_rx_setup", "siggen_2440_0dbm"]

