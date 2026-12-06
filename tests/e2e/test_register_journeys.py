"""End-to-end journeys through the real QML window (docs/FRONTEND_PLAN.md section 7.5).

The Registers page: find, read and write registers and fields, critical writes, favorites, read all, and a dump from the tree's menu.
"""

import pytest
from pages import Dialogs, RegistersPage, Ui


@pytest.mark.req("5.read")
def test_search_open_and_read_a_register(running, qtbot):
    page = RegistersPage(running.app, qtbot)
    page.search("lpmode")
    page.wait_for(lambda: page.text("detailTitle") == "BUFC.LPMODE")
    page.click("readButton")
    assert page.value_text() == "0x00000001"
    assert running.h.shell.history.model.count == 1


@pytest.mark.req("5.write")
def test_type_a_value_and_write_it(running, qtbot):
    page = RegistersPage(running.app, qtbot)
    page.open_register("BUFC.LPMODE")
    page.write("0x3")
    assert page.value_text() == "0x00000003"
    assert running.h.fake.board(1).memory.values["BUFC.LPMODE"] == 3


@pytest.mark.req("7.critical-cancel")
def test_cancelled_bit_toggle_on_a_critical_register_sends_nothing(running, qtbot):
    page, dialogs = RegistersPage(running.app, qtbot), Dialogs(running.app, qtbot)
    page.open_register("CMU.CLKEN0")
    page.toggle_bit(3)
    page.wait_for(dialogs.confirm_open)
    dialogs.cancel_confirm()
    page.wait_for(lambda: not dialogs.confirm_open())
    assert running.h.fake.board(1).memory.values["CMU.CLKEN0"] == 0xF07
    assert page.value_text() == "0x00000F07"


@pytest.mark.req("7.critical-confirm")
def test_confirmed_critical_write_goes_through(running, qtbot):
    page, dialogs = RegistersPage(running.app, qtbot), Dialogs(running.app, qtbot)
    page.open_register("CMU.CLKEN0")
    page.write("0xF0F")
    page.wait_for(dialogs.confirm_open)
    dialogs.accept_confirm()
    page.wait_for(lambda: page.value_text() == "0x00000F0F")


@pytest.mark.req("7.verify")
def test_verification_failure_alert(running, qtbot):
    page, dialogs = RegistersPage(running.app, qtbot), Dialogs(running.app, qtbot)
    page.open_register("BUFC.BUF0_CTRL")
    page.write("0xFF")
    page.wait_for(dialogs.alert_open)
    page.click("alertOkButton")
    page.wait_for(lambda: not dialogs.alert_open())
    assert page.value_text() == "0x00000007"


@pytest.mark.req("5.field-write")
def test_double_click_a_field_value_and_press_enter(running, qtbot):
    page = RegistersPage(running.app, qtbot)
    page.open_register("MODEM.CTRL")
    page.click("fieldRow_OPMODE")
    page.click_item(page.find("fieldValueEditor_OPMODE").parentItem(), double=True)
    page.type_text("fieldValueEditor_OPMODE", "1")
    page.wait_for(lambda: running.h.fake.board(1).memory.values["MODEM.CTRL"] & 0x3 == 1)


@pytest.mark.req("8.favorites")
def test_star_a_register_and_open_it_from_favorites(running, qtbot):
    page = RegistersPage(running.app, qtbot)
    page.open_register("GPIO.PA_DOUT")
    page.click("favoriteButton")
    page.wait_for(lambda: page.exists("favorite_GPIO.PA_DOUT"))
    page.open_register("BUFC.LPMODE")
    page.click("favorite_GPIO.PA_DOUT")
    assert page.text("detailTitle") == "GPIO.PA_DOUT"


@pytest.mark.req("4.read-all-progress")
def test_read_all_dialog_shows_and_cancels(running, qtbot):
    ui = Ui(running.app, qtbot)
    running.h.fake.set_latency("registers.read", 40)
    running.h.shell.tree.readAll([r["name"] for r in running.h.shell.tree.model.items].index("BUFC"))
    ui.wait_for(lambda: ui.visible("readAllDialog"))
    assert ui.text("readAllCount") == "1 of 9"
    ui.click("readAllCancelButton")
    running.h.scheduler.advance(40)
    ui.wait_for(lambda: not ui.visible("readAllDialog"))


@pytest.mark.req("12.take")
def test_right_click_a_peripheral_to_take_a_dump_of_it(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.wait_for(lambda: ui.visible("treeRow_MODEM"))
    ui.open_menu("treeRow_MODEM", "treeMenu_MODEM")
    ui.click("treeMenuDump_MODEM")
    picker = running.h.shell.dumpPicker
    ui.wait_for(lambda: ui.visible("dumpPeripheral_MODEM"))
    assert [r["name"] for r in picker.peripherals.items if r["checked"]] == ["MODEM"]
    picker.closePicker()

