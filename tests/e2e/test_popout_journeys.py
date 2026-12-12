"""End-to-end journeys through the real QML window (docs/FRONTEND_PLAN.md section 7.5).

Pop-out windows: pages, panels and tool cards in their own windows, and dialogs that follow them.
"""

import pytest
from pages import STAYS_PUT_MS, THEME_SWITCH_MS, Ui, WAIT_MS, in_window, popout


@pytest.mark.req("ui.popout")
def test_right_click_a_nav_tab_to_open_the_page_in_its_own_window(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.open_menu("nav_watch", "navMenu_watch")
    ui.click("navMenuPopOut_watch")
    ui.wait_for(lambda: popout("page:watch") is not None)
    ui.wait_for(lambda: in_window(popout("page:watch"), "watchList") is not None)
    assert ui.visible("navPopped_watch")
    ui.navigate("watch")
    ui.wait_for(lambda: ui.visible("pagePlaceholder_watch"))
    ui.click("placeholderDock")
    ui.wait_for(lambda: popout("page:watch") is None)
    ui.wait_for(lambda: ui.visible("watchList"))


@pytest.mark.req("ui.popout")
def test_pop_out_the_watch_list_the_logger_and_one_graph(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.exists("watchPopOutButton"))
    ui.click("watchPopOutButton")
    ui.wait_for(lambda: popout("watchList") is not None and ui.visible("watchListPlaceholder"))
    ui.click("loggerPopOutButton")
    ui.wait_for(lambda: popout("logger") is not None and ui.visible("loggerPlaceholder"))
    running.h.shell.windows.close("logger")
    ui.wait_for(lambda: ui.exists("seriesPopOut_SYNTH.FREQ.FREQ") and ui.visible("seriesPopOut_SYNTH.FREQ.FREQ"))
    ui.click("seriesPopOut_SYNTH.FREQ.FREQ")
    ui.wait_for(lambda: popout("graph:SYNTH.FREQ.FREQ") is not None)
    window = popout("graph:SYNTH.FREQ.FREQ")
    ui.wait_for(lambda: in_window(window, "graphPlot_SYNTH.FREQ.FREQ") is not None)
    assert ui.visible("graphPlaceholder_SYNTH.FREQ.FREQ") and not ui.visible("plot_SYNTH.FREQ.FREQ")
    window.close()
    ui.wait_for(lambda: running.h.shell.windows.openKeys == ["watchList"])
    ui.wait_for(lambda: ui.visible("plot_SYNTH.FREQ.FREQ"))


@pytest.mark.req("ui.popout")
def test_a_popped_out_dumps_page_opens_its_dialogs_in_its_own_window(running, qtbot):
    ui = Ui(running.app, qtbot)
    running.h.shell.windows.open("page", "dumps")
    ui.wait_for(lambda: popout("page:dumps") is not None
                and in_window(popout("page:dumps"), "takeDumpButton") is not None)
    window = ui.activate("page:dumps")
    picker = ui.find("dumpPicker")
    ui.wait_for(lambda: picker.property("parent").window() is window)

    ui.click_item(in_window(window, "takeDumpButton"), window=window)
    ui.wait_for(lambda: picker.property("opened"))
    assert picker.property("parent").window() is window

    # It stays put while open, even if the main window gets used
    ui.window.requestActivate()
    qtbot.waitUntil(ui.window.isActive, timeout=WAIT_MS)
    ui.settle(STAYS_PUT_MS)
    assert picker.property("parent").window() is window
    running.h.shell.dumpPicker.closePicker()

    # Closing the pop-out brings dialogs home
    ui.wait_for(lambda: not picker.property("visible"))
    running.h.shell.windows.close("page:dumps")
    ui.wait_for(lambda: popout("page:dumps") is None)
    ui.wait_for(lambda: picker.property("parent") is not None and picker.property("parent").window() is ui.window)


def test_popping_out_advanced_after_using_custom_functions_keeps_the_editor_working(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("advanced")
    running.h.shell.advanced.setTab(1)
    ui.wait_for(lambda: ui.exists("functionList"))
    running.h.shell.windows.open("page", "advanced")     # the editor moves to the new window
    ui.wait_for(lambda: popout("page:advanced") is not None
                and in_window(popout("page:advanced"), "functionList") is not None)
    running.h.shell.windows.close("page:advanced")       # and back again
    ui.wait_for(lambda: popout("page:advanced") is None and ui.exists("functionList"))
    running.h.shell.state.toggleDarkMode()               # re-attaches the highlighter to the new editor
    ui.settle(THEME_SWITCH_MS)


@pytest.mark.req("22.window")
def test_right_click_dut_control_to_open_the_explorer_with_its_results(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("dut_control")
    ui.open_menu("nav_dut_control", "navMenu_dut_control")
    ui.click("navMenuPopOut_dut_control")
    ui.wait_for(lambda: popout("page:dut_control") is not None)
    window = popout("page:dut_control")
    assert (window.width(), window.height()) == (1200, 800)               # req 22's window size
    ui.wait_for(lambda: in_window(window, "apiExecuteButton") is not None and in_window(window, "apiLines") is not None)
    ui.wait_for(lambda: ui.visible("pagePlaceholder_dut_control"))       # the page shows where it went
    dc = running.h.shell.dutControl
    dc.setFilter("SetPower")
    dc.activate(next(i for i, r in enumerate(dc.rows.items) if r["key"] == "lpw.radio.SetPower"))
    dc.setParam("power_dbm", "10")
    ui.click_item(in_window(window, "apiExecuteButton"), window=ui.activate("page:dut_control"))
    ui.wait_for(lambda: in_window(window, "apiLines").property("count") > 0)   # its own console shows the result
    ui.open_menu("nav_dut_control", "navMenu_dut_control")
    ui.click("navMenuDock_dut_control")
    ui.wait_for(lambda: popout("page:dut_control") is None and ui.exists("apiExecuteButton"))


@pytest.mark.req("17.window")
def test_right_click_watch_to_open_the_data_logger(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.open_menu("nav_watch", "navMenu_watch")
    ui.click("navMenuPart_logger")
    ui.wait_for(lambda: popout("logger") is not None and in_window(popout("logger"), "loggerStatus") is not None)
    running.h.shell.windows.close("logger")
    ui.wait_for(lambda: popout("logger") is None)


def test_an_instrument_card_opens_in_its_own_window_and_comes_back(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("instruments")
    ui.open_menu("nav_instruments", "navMenu_instruments")
    ui.click("navMenuPart_tool:rfSwitch")
    ui.wait_for(lambda: popout("tool:rfSwitch") is not None)
    ui.wait_for(lambda: ui.visible("toolPlaceholder_rfSwitch"))
    ui.click("placeholderDock")
    ui.wait_for(lambda: popout("tool:rfSwitch") is None and not ui.visible("toolPlaceholder_rfSwitch"))


@pytest.mark.req("ui.popout")
def test_a_dialog_open_in_a_pop_out_that_closes_can_open_again(running, qtbot):
    """Found by the chaos runner: the dialog lost its window and couldn't open again."""
    ui = Ui(running.app, qtbot)
    running.h.shell.windows.open("page", "dumps")
    ui.wait_for(lambda: popout("page:dumps") is not None
                and in_window(popout("page:dumps"), "takeDumpButton") is not None)
    window = ui.activate("page:dumps")
    picker = ui.find("dumpPicker")
    running.h.shell.dumps.dumpPeripheral("BUFC")
    ui.wait_for(lambda: picker.property("opened") and picker.property("parent").window() is window)

    running.h.shell.windows.close("page:dumps")           # its window goes while it's open
    ui.wait_for(lambda: popout("page:dumps") is None)
    running.h.shell.dumpPicker.closePicker()
    ui.wait_for(lambda: not picker.property("visible"))
    running.h.shell.dumps.dumpPeripheral("MODEM")           # and it opens again, in the main window
    ui.wait_for(lambda: picker.property("opened"))
    assert picker.property("parent").window() is ui.window
    running.h.shell.dumpPicker.closePicker()


@pytest.mark.req("ui.popout")
def test_a_dialog_open_in_a_pop_out_moves_to_the_main_window_when_the_pop_out_closes(running, qtbot):
    """Found by the chaos runner: the dialog stayed in the hidden pop-out, modal but out of sight."""
    from sibench_ui.models.dialogs import Alert
    ui = Ui(running.app, qtbot)
    running.h.shell.windows.open("page", "dumps")
    ui.wait_for(lambda: popout("page:dumps") is not None
                and in_window(popout("page:dumps"), "takeDumpButton") is not None)
    window = ui.activate("page:dumps")
    running.h.container.interactions.alert(Alert("Station busy", "Try again in a moment.", "warning"))
    alert = ui.find("alertDialog")
    ui.wait_for(lambda: alert.property("opened") and alert.property("parent").window() is window)
    running.h.shell.windows.close("page:dumps")
    ui.wait_for(lambda: alert.property("parent").window() is ui.window)
    assert alert.property("visible")



@pytest.mark.req("ui.popout")
def test_a_dialog_in_a_pop_out_closed_while_the_main_window_is_in_use_moves_too(running, qtbot):
    """Found in review: with the main window in use when the pop-out closed, nothing moved the dialog, which
    stayed open in the hidden window and blocked every later dialog."""
    from sibench_ui.models.dialogs import Alert
    ui = Ui(running.app, qtbot)
    running.h.shell.windows.open("page", "dumps")
    window = ui.wait_for_popout("page:dumps", "takeDumpButton")
    ui.activate("page:dumps")
    running.h.container.interactions.alert(Alert("Station busy", "Try again in a moment.", "warning"))
    alert = ui.find("alertDialog")
    ui.wait_for(lambda: alert.property("opened") and alert.property("parent").window() is window)
    ui.window.requestActivate()                                  # the user goes back to the main window
    qtbot.waitUntil(ui.window.isActive, timeout=WAIT_MS)
    running.h.shell.windows.close("page:dumps")                  # and closes the pop-out from there
    ui.wait_for(lambda: alert.property("parent").window() is ui.window)
    assert alert.property("visible")


@pytest.mark.req("plan.palette")
def test_ctrl_k_in_a_pop_out_opens_the_palette_there(running, qtbot):
    """Found in review: the palette always opened in the main window, behind the pop-out."""
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    ui = Ui(running.app, qtbot)
    running.h.shell.windows.open("page", "dumps")
    ui.wait_for_popout("page:dumps", "takeDumpButton")
    window = ui.activate("page:dumps")
    QTest.keyClick(window, Qt.Key_K, Qt.ControlModifier)
    palette = ui.find("commandPalette")
    ui.wait_for(lambda: palette.property("opened"))
    assert palette.property("parent").window() is window
    running.h.shell.palette.close()


@pytest.mark.req("ui.popout")
def test_the_chamber_keeps_polling_through_a_pop_out_and_back(running, qtbot):
    """Found in review: docking the chamber card again stopped its polling for good."""
    ui = Ui(running.app, qtbot)
    chamber = running.h.services.chamber
    ui.navigate("instruments")
    ui.wait_for(lambda: chamber.polling)
    running.h.shell.windows.open("tool", "chamber")
    ui.wait_for(lambda: popout("tool:chamber") is not None)
    ui.settle(STAYS_PUT_MS)
    assert chamber.polling
    running.h.shell.windows.close("tool:chamber")
    ui.wait_for(lambda: popout("tool:chamber") is None)
    ui.settle(STAYS_PUT_MS)
    assert chamber.polling


@pytest.mark.req("ui.popout")
def test_a_popped_out_graph_says_its_field_isnt_logged_any_more(running, qtbot):
    """Found in review #5: a row could be counted twice as it was made, so removing the field left the count at
    one and the window stayed blank instead of saying the field isn't logged."""
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.exists("seriesPopOut_SYNTH.FREQ.FREQ") and ui.visible("seriesPopOut_SYNTH.FREQ.FREQ"))
    ui.click("seriesPopOut_SYNTH.FREQ.FREQ")
    ui.wait_for(lambda: popout("graph:SYNTH.FREQ.FREQ") is not None)
    window = popout("graph:SYNTH.FREQ.FREQ")
    ui.wait_for(lambda: in_window(window, "graphPlot_SYNTH.FREQ.FREQ") is not None)
    assert not in_window(window, "graphNotLogged").isVisible()
    running.h.services.logger.untrack("SYNTH.FREQ.FREQ")
    ui.wait_for(lambda: in_window(window, "graphNotLogged").isVisible())
    running.h.services.logger.track("SYNTH.FREQ.FREQ")
    ui.wait_for(lambda: not in_window(window, "graphNotLogged").isVisible())


@pytest.mark.req("plan.palette")
def test_closing_the_pop_out_the_palette_is_open_in_closes_it(running, qtbot):
    """Found in review #5: it stayed open on the closed window, so the app's shortcuts stayed off."""
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    ui = Ui(running.app, qtbot)
    running.h.shell.windows.open("page", "dumps")
    ui.wait_for_popout("page:dumps", "takeDumpButton")
    window = ui.activate("page:dumps")
    QTest.keyClick(window, Qt.Key_K, Qt.ControlModifier)
    palette = ui.find("commandPalette")
    ui.wait_for(lambda: palette.property("opened"))
    running.h.shell.windows.close("page:dumps")
    ui.wait_for(lambda: not running.h.shell.palette.isOpen and not palette.property("visible"))
    ui.window.requestActivate()
    qtbot.waitUntil(ui.window.isActive, timeout=WAIT_MS)
    QTest.keyClick(ui.window, Qt.Key_K, Qt.ControlModifier)   # Ctrl+K is held back while a modal is open
    ui.wait_for(lambda: palette.property("opened") and palette.property("parent").window() is ui.window)
    running.h.shell.palette.close()
