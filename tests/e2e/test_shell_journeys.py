"""End-to-end journeys through the real QML window (docs/FRONTEND_PLAN.md section 7.5).

The window as a whole: every page loads, connecting and recovering, the nav rail, the dock, theme, the log panel, Ctrl+K, button styles, and the chaos runner against the real window.
"""

import pytest
from pages import CHAOS_STEP_MS, Dialogs, RegistersPage, Ui
from sibench_ui.domains.shell.pages import PAGES as PAGE_TABLE

PAGES = [p["key"] for p in PAGE_TABLE]   # a new page row is load-tested without touching this file


def test_every_page_loads_without_qml_warnings(running, qtbot):
    ui = Ui(running.app, qtbot)
    for page in PAGES:
        ui.show_page(page)
        assert ui.find(f"page_{page}").property("item") is not None, page


@pytest.mark.req("3.connect")
def test_connect_from_the_status_pill_drop_down(running_disconnected, qtbot):
    ui = Ui(running_disconnected.app, qtbot)
    assert ui.text("connectionPill") == "Disconnected"
    assert not ui.exists("connectionButton")   # the pill opens it: there's no separate Connection button
    ui.click("connectionPill")
    ui.wait_for(lambda: ui.visible("connectButton"))
    ui.click("connectButton")
    ui.wait_for(lambda: ui.find("connectionPill").property("text") == "Connected")
    assert "EFR32XG29XFULL" in ui.text("chipLabel")
    ui.click("connectSheetCloseButton")
    ui.wait_for(lambda: ui.exists("treeRow_BUFC"))


@pytest.mark.req("3.disconnect-recovery")
def test_recover_after_a_dut_power_cycle(running, qtbot):
    page, dialogs = RegistersPage(running.app, qtbot), Dialogs(running.app, qtbot)
    page.open_register("BUFC.LPMODE")
    running.h.fake.drop_dut(1, "power cycle")
    page.wait_for(dialogs.recovery_open)
    assert not page.enabled("loadLpwPhyButton")
    page.click("reconnectButton")
    page.wait_for(lambda: page.enabled("loadLpwPhyButton"))
    assert page.text("recoveryStatus").startswith("Connected")
    page.click("recoveryCloseButton")
    page.wait_for(lambda: not dialogs.recovery_open())
    page.click("readButton")
    assert page.value_text().startswith("0x")


def test_dark_mode_button(running, qtbot):
    ui = Ui(running.app, qtbot)
    moon = ui.find("themeButton").property("iconColor")
    ui.click("themeButton")
    assert running.h.shell.state.darkMode is True
    ui.wait_for(lambda: ui.find("themeButton").property("iconName") == "sun")
    sun = ui.find("themeButton").property("iconColor")
    assert sun != moon and sun.red() > sun.green() > sun.blue()    # warm, not the grey of the other icon buttons
    ui.navigate("settings")
    ui.wait_for(lambda: ui.exists("darkModeBox"))
    assert ui.find("darkModeBox").property("checked") is True


@pytest.mark.req("35.search")
def test_search_the_log_panel(running, qtbot):
    ui = Ui(running.app, qtbot)
    assert not ui.enabled("logNextMatch")   # nothing searched yet
    ui.click("logSearchField")
    for ch in "CONNECTED":
        ui._key(0, ch)
    log = running.h.shell.log
    ui.wait_for(lambda: log.searchText == "CONNECTED")
    assert log.matchText == "2 of 2"  # "Connected to DUT 1 (EFR32)" and "Connected to DUT 1 · EFR32XG29…"
    ui.click("logNextMatch")
    assert log.matchText == "1 of 2"


def test_the_log_search_box_shows_the_search_the_list_is_filtered_by(running, qtbot):
    """Found in the third review: the dock and the popped-out log share one view model, but a search typed in one
    left the other's box empty while its list was filtered."""
    ui = Ui(running.app, qtbot)
    running.h.shell.log.setSearchText("CONNECTED")   # as typed in the other panel
    ui.wait_for(lambda: ui.text("logSearchField") == "CONNECTED")


@pytest.mark.req("plan.palette")
def test_ctrl_k_jumps_to_a_register(running, qtbot):
    from PyQt5.QtCore import Qt
    from PyQt5.QtTest import QTest
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    QTest.keyClick(running.window, Qt.Key_K, Qt.ControlModifier)
    ui.wait_for(lambda: ui.visible("commandPalette"))
    ui.wait_for(lambda: ui.find("paletteField").property("activeFocus"))
    for ch in "lpmode":
        ui._key(0, ch)
    ui.wait_for(lambda: running.h.shell.palette.results.count > 0)
    ui._key(Qt.Key_Return, "\r")
    ui.wait_for(lambda: not ui.visible("commandPalette"))
    assert running.h.shell.currentPage == "registers"
    assert ui.text("detailTitle") == "BUFC.LPMODE"


def test_recover_a_faulted_dut_from_the_top_bar(running, qtbot):
    ui, dialogs = Ui(running.app, qtbot), Dialogs(running.app, qtbot)
    assert not ui.visible("recoverButton")
    op = {"type": "dut_control_method", "method_path": "lpw.radio.SetPower", "method_name": "SetPower",
          "params": {"power_dbm": 30}}                  # the fake DUT asserts: a hardware error mid-run
    action = running.h.services.actions.add("fault_journey", [op])
    running.h.services.actions.run([action.name])
    running.h.scheduler.advance(2000)
    ui.wait_for(lambda: ui.visible("recoverButton") and ui.text("connectionPill") == "Fault")
    ui.click("recoverButton")
    ui.wait_for(dialogs.confirm_open)
    dialogs.accept_confirm()
    ui.wait_for(lambda: not ui.visible("recoverButton") and ui.text("connectionPill") == "Connected")


def test_right_clicking_a_nav_tab_stays_on_the_current_page(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.right_click("nav_dumps")
    ui.wait_for(lambda: ui.visible("navMenuPopOut_dumps"))
    assert running.h.shell.currentPage == "watch"


def test_right_clicking_a_segment_does_not_pick_it(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("advanced")
    ui.wait_for(lambda: ui.exists("segment_Memory"))
    ui.right_click("segment_Memory")
    assert running.h.shell.advanced.tab == 0


def test_start_buttons_are_red_until_they_are_running(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.exists("loggerRecordButton"))
    assert ui.find("loggerRecordButton").property("variant") == "run"

    live = ui.find("segment_Live")
    assert live.property("inviting") is True
    ui.click("segment_Live")
    ui.wait_for(lambda: running.h.shell.watch.live)
    assert live.property("inviting") is False


@pytest.mark.parametrize("page, button", [("actions", "actionsRunSelectedButton"), ("sequences", "runSequenceButton"),
                                          ("instruments", "ecaCaptureButton"), ("instruments", "sgInfiniteButton")])
def test_each_run_button_uses_the_run_style(running, qtbot, page, button):
    ui = Ui(running.app, qtbot)
    ui.navigate(page)
    ui.wait_for(lambda: ui.exists(button))
    assert ui.find(button).property("variant") == "run"


def test_hide_the_dock_to_a_strip_and_bring_it_back(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.wait_for(lambda: ui.visible("dockHideButton"))
    ui.click("dockHideButton")
    ui.wait_for(lambda: ui.visible("dockToggle") and not ui.visible("dockHideButton"))
    ui.navigate("dumps")                       # other pages keep their own setting
    ui.wait_for(lambda: ui.visible("dockHideButton"))
    ui.navigate("watch")                       # Watch starts with the strip
    ui.wait_for(lambda: ui.visible("dockLogSegment"))
    ui.click("dockLogSegment")
    ui.wait_for(lambda: ui.visible("dockHideButton"))
    ui.navigate("registers")
    ui.wait_for(lambda: ui.visible("dockToggle") and not ui.visible("dockHideButton"))
    ui.click("dockToggle")
    ui.wait_for(lambda: ui.visible("dockHideButton"))


@pytest.mark.chaos
def test_chaos_with_the_real_window(running, qtbot, chaos_seed, request):
    """The chaos runner's steps against the real QML window: any QML warning fails it (conftest). The runner
    answers the real dialogs with the steps' scripted answers (chaos_runner.answer_real_dialogs)."""
    from chaos_runner import play, radio_diff
    ui = Ui(running.app, qtbot)
    play(chaos_seed, steps=request.config.getoption("--chaos-steps"), home=running.h.home, harness=running.h,
         after_step=lambda: ui.settle(CHAOS_STEP_MS),
         skip=(radio_diff,))      # it opens Windows' own file dialog, which waits for a person



def test_the_connection_drop_down_hangs_from_the_pill_and_always_opens_again(running, qtbot):
    """Found in review: a click outside closed the sheet without telling the ViewModel, and the Connection button
    then did nothing (the ViewModel thought it was still open)."""
    from PyQt5.QtCore import QPointF
    ui = Ui(running.app, qtbot)
    vm = running.h.shell.connection
    pill = ui.find("connectionPill")
    ui.click("connectionPill")
    sheet = ui.find("connectSheet")
    ui.wait_for(lambda: sheet.property("opened"))
    assert vm.sheetOpen and pill.property("checked")
    frame = ui.find("connectSheet").property("contentItem")
    top_left = frame.mapToScene(QPointF(0, 0))
    under = pill.mapToScene(QPointF(0, pill.height()))
    assert abs(top_left.x() - under.x()) <= 2 and 0 <= top_left.y() - under.y() <= 8   # just under the pill
    ui.click("connectionPill")                  # the pill closes it again (its press doesn't close and reopen it)
    ui.wait_for(lambda: not sheet.property("visible"))
    assert not vm.sheetOpen
    ui.click("connectionPill")
    ui.wait_for(lambda: sheet.property("opened"))
    ui.click("nav_watch")                       # a press outside closes it, and the ViewModel hears of it
    ui.wait_for(lambda: not sheet.property("visible"))
    assert not vm.sheetOpen
    vm.openSheet()                              # Connect to DUT… in the command palette opens it there too
    ui.wait_for(lambda: sheet.property("opened"))
    vm.closeSheet()


def test_pages_without_a_shortcut_dont_show_undefined(running, qtbot):
    """Found in review: Tests, the 10th page, has no Ctrl+number and its tooltip ended in "· undefined"."""
    ui = Ui(running.app, qtbot)
    tips = {page: str(ui.find(f"nav_{page}").property("tip")) for page in PAGES if page != "settings"}
    assert not [page for page, tip in tips.items() if "undefined" in tip]
    assert tips["registers"].endswith("· Ctrl+1") and "·" not in tips["tests"]


def test_the_log_stops_following_new_lines_once_scrolled_up(running, qtbot):
    """Found in review: every new line jumped the log back to the bottom while it was being read. (It also
    stopped a line short of the bottom, and further behind after a burst of lines.)"""
    from PyQt5.QtCore import QPointF, Qt
    from PyQt5.QtTest import QTest
    ui = Ui(running.app, qtbot)
    log = running.h.services.log
    for i in range(120):
        log.info(f"line {i}")
    lines = ui.find("logList")
    ui.wait_for(lambda: lines.property("atYEnd"))           # follows to the very last line
    top = lines.mapToScene(QPointF(lines.width() / 2, 10)).toPoint()
    bottom = lines.mapToScene(QPointF(lines.width() / 2, lines.height() - 10)).toPoint()
    QTest.mousePress(running.window, Qt.LeftButton, Qt.NoModifier, top)
    for step in range(1, 11):
        QTest.mouseMove(running.window, top + (bottom - top) * step / 10, 16)
    QTest.mouseRelease(running.window, Qt.LeftButton, Qt.NoModifier, bottom, 16)
    ui.wait_for(lambda: not lines.property("moving"))
    reading = lines.property("contentY")
    assert not lines.property("atYEnd")
    log.info("a new line")
    ui.settle()
    assert lines.property("contentY") == reading            # still where the user is reading


def test_the_test_list_still_scrolls_during_a_run(running, qtbot):
    """Found in review: disabling the whole list for a run also stopped it scrolling."""
    ui = Ui(running.app, qtbot)
    ui.show_page("tests")
    vm = running.h.shell.stationTests
    ui.wait_for(lambda: vm.catalogue.count > 0)
    running.h.fake.auto_resolve = False
    vm.toggle(0)
    vm.run()
    ui.wait_for(lambda: vm.running)
    assert ui.find("testList").property("enabled")
    first = vm.catalogue.get(0)["id"]
    assert not ui.find(f"testRow_{first}").property("enabled")   # the rows are what locks
    running.h.fake.auto_resolve = True
    running.h.fake.release()


def test_view_menu_and_settings_show_and_change_zoom_percentage(running, qtbot):
    from pages import MENU_OPEN_MS
    ui = Ui(running.app, qtbot)
    assert ui.text("statusZoom") == "100%"
    normal_px = running.window.property("font").pixelSize()
    assert normal_px == 13

    # Top-bar View button opens the View menu with live zoom percentage
    ui.click("viewButton")
    ui.wait_for(lambda: ui.find("viewMenu").property("opened"))
    ui.settle(MENU_OPEN_MS)
    assert ui.text("viewMenuZoomPercent") == "100%"
    ui.click("viewMenuZoomIn")
    ui.wait_for(lambda: ui.text("statusZoom") == "110%")
    assert running.window.property("font").pixelSize() > normal_px

    # Settings reflects the same percentage and lets you step/reset
    ui.navigate("settings")
    ui.wait_for(lambda: ui.exists("zoomPercentLabel"))
    assert ui.text("zoomPercentLabel") == "110%"
    ui.click("zoomOutButton")
    ui.wait_for(lambda: ui.text("zoomPercentLabel") == "100%")
    ui.click("zoomOutButton")
    ui.wait_for(lambda: ui.text("zoomPercentLabel") == "90%")
    assert running.window.property("font").pixelSize() < normal_px
    ui.click("zoomResetButton")
    ui.wait_for(lambda: ui.text("zoomPercentLabel") == "100%" and ui.text("statusZoom") == "100%")


def test_ctrl_scroll_steps_text_size(running, qtbot):
    from PyQt5.QtCore import QPoint, QPointF, Qt
    from PyQt5.QtGui import QGuiApplication, QWheelEvent

    def wheel(dy: int, modifiers=Qt.ControlModifier) -> None:
        pos = QPointF(200, 200)
        event = QWheelEvent(pos, pos, QPoint(), QPoint(0, dy), Qt.NoButton, modifiers, Qt.NoScrollPhase, False)
        QGuiApplication.sendEvent(running.window, event)

    wheel(120, Qt.NoModifier)
    assert running.h.shell.state.zoomText == "100%"        # plain scroll doesn't zoom

    wheel(120)
    assert running.h.shell.state.zoomText == "110%"
    wheel(-120)
    assert running.h.shell.state.zoomText == "100%"
    wheel(-120)
    assert running.h.shell.state.zoomText == "90%"
    wheel(60)                                              # fine trackpad ticks wait for a full step
    assert running.h.shell.state.zoomText == "90%"
    wheel(60)
    assert running.h.shell.state.zoomText == "100%"


def test_max_zoom_does_not_leak_topbar_navrail_or_search_icons(running, qtbot):
    from PyQt5.QtCore import QPointF
    ui = Ui(running.app, qtbot)
    # File / View / Window sit in their own top menu strip above the main toolbar
    view_btn = ui.find("viewButton")
    chip = ui.find("chipLabel")
    assert ui.exists("fileMenuButton") and ui.exists("windowMenuButton")
    assert view_btn.mapToScene(QPointF(0, view_btn.height())).y() <= chip.mapToScene(QPointF(0, 0)).y()

    running.h.prefs.update(font_scale=1.5)
    ui.wait_for(lambda: ui.text("statusZoom") == "150%")
    ui.settle()
    search = ui.find("searchButton")
    conn = ui.find("themeButton")
    assert search.property("clip") is True
    assert search.mapToScene(QPointF(search.width(), 0)).x() <= conn.mapToScene(QPointF(0, 0)).x() + 1
    field = ui.find("treeSearchField")
    assert field.property("leftPadding") >= 9 + round(13 * 1.5) + 4
    nav_inst = ui.find("nav_instruments")
    assert nav_inst.property("width") >= 90
    # Peripheral names keep enough room to display cleanly at 150%
    row = ui.find("treeRow_AMUXCP0")
    assert row.property("width") >= 360


def test_a_menu_button_closes_its_own_menu(running, qtbot):
    """Found in review: the press closed the menu and the click opened it again."""
    from pages import MENU_OPEN_MS
    ui = Ui(running.app, qtbot)
    menu = ui.find("viewMenu")
    ui.click("viewButton")
    ui.wait_for(lambda: menu.property("opened"))
    ui.settle(MENU_OPEN_MS)
    ui.click("viewButton")
    ui.wait_for(lambda: not menu.property("visible"))
    ui.settle(MENU_OPEN_MS)
    assert not menu.property("visible")


def test_the_register_detail_fits_the_smallest_window(running, qtbot):
    """Found in review: at 1180 px the tree and favourites left the detail under its 560 px minimum, so it ran
    off the window's right edge."""
    from PyQt5.QtCore import QPointF
    from pages import RegistersPage
    page = RegistersPage(running.app, qtbot)
    running.window.resize(1180, 950)
    page.open_register("CMU.CLKEN0")
    page.settle(100)
    write = page.find("writeButton")
    right = write.mapToScene(QPointF(write.width(), 0)).x()
    assert right <= running.window.width()


def test_the_title_bar_shows_the_title_and_maximises_restores_and_minimises(running, qtbot):
    """The main window is frameless: the menu strip carries its title and its caption buttons."""
    from PyQt5.QtGui import QWindow
    ui = Ui(running.app, qtbot)
    window = running.window
    assert ui.find("titleBarTitle").property("text") == window.title()
    assert window.title().startswith("SiBench")
    ui.click("maximizeButton")
    ui.wait_for(lambda: window.visibility() == QWindow.Maximized)
    assert ui.find("maximizeButton").property("tip") == "Restore"
    ui.click("maximizeButton")
    ui.wait_for(lambda: window.visibility() == QWindow.Windowed)
    assert ui.find("maximizeButton").property("tip") == "Maximise"
    ui.click("minimizeButton")
    ui.wait_for(lambda: window.visibility() == QWindow.Minimized)
    window.showNormal()
    ui.wait_for(lambda: window.visibility() == QWindow.Windowed)


def test_switching_to_a_dut_without_a_chip_moves_nothing_in_the_top_bar_or_register_header(running, qtbot):
    """Found by the user: the chip name, the connection status and the header's chip line changed size with
    the DUT, which shifted the DUT buttons and the register's description."""
    from PyQt5.QtCore import QPointF
    page = RegistersPage(running.app, qtbot)
    page.open_register("CMU.CLKEN0")
    page.settle(100)

    def places():
        found = {name: page.find(name) for name in ("positionControl", "connectionPill", "detailDescription")}
        return {name: (item.mapToScene(QPointF(0, 0)), item.width()) for name, item in found.items()}
    before = places()
    running.h.shell.state.setPosition(2)
    page.wait_for(lambda: page.text("connectionPill") != "Connected")
    page.settle(100)
    assert places() == before


@pytest.mark.req("plan.palette")
def test_the_palette_holds_the_shortcuts_back_and_opens_again_after_a_click_outside(running, qtbot):
    """Found in review #5: the page shortcuts (and F5, Ctrl+R) acted behind the open palette, which no other modal
    allows."""
    from PyQt5.QtCore import QPoint, Qt
    from PyQt5.QtTest import QTest
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    palette = ui.find("commandPalette")
    QTest.keyClick(running.window, Qt.Key_K, Qt.ControlModifier)
    ui.wait_for(lambda: palette.property("opened"))
    QTest.keyClick(running.window, Qt.Key_1, Qt.ControlModifier)   # a page shortcut
    ui.settle()
    assert running.h.shell.currentPage == "watch"
    QTest.mouseClick(running.window, Qt.LeftButton, Qt.NoModifier, QPoint(8, running.window.height() - 8))
    ui.wait_for(lambda: not palette.property("visible") and not running.h.shell.palette.isOpen)
    QTest.keyClick(running.window, Qt.Key_K, Qt.ControlModifier)
    ui.wait_for(lambda: palette.property("opened"))
    running.h.shell.palette.close()
    ui.wait_for(lambda: not palette.property("visible"))
    QTest.keyClick(running.window, Qt.Key_1, Qt.ControlModifier)   # and work again once it's closed
    ui.wait_for(lambda: running.h.shell.currentPage != "watch")
