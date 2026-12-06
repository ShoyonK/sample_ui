"""End-to-end journeys through the real QML window (docs/FRONTEND_PLAN.md section 7.5).

The watch list and the data logger.
"""

import pytest
from pages import Ui


@pytest.mark.req("18.watch")
def test_start_the_watch_list(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.exists("segment_Live"))
    assert not ui.visible("watchAddSelectedButton")  # selection actions only while rows are selected
    ui.click("segment_Live")
    running.h.scheduler.advance(2000)
    ui.wait_for(lambda: running.h.shell.watch.live and ui.exists("watchRow_SYNTH.FREQ.FREQ"))
    ui.click("segment_Live")  # already live: nothing changes
    assert running.h.shell.watch.live
    ui.click("segment_Paused")
    ui.wait_for(lambda: not running.h.shell.watch.live)


@pytest.mark.req("17.zoom")
def test_drag_on_a_logger_plot_zooms_every_plot(running, qtbot):
    from PyQt5.QtCore import QPointF, Qt
    from PyQt5.QtTest import QTest

    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.exists("loggerRecordButton"))
    ui.click("loggerRecordButton")
    running.h.scheduler.advance(10_000)
    ui.wait_for(lambda: ui.exists("plot_SYNTH.FREQ.FREQ"))
    plot = ui.find("plot_SYNTH.FREQ.FREQ")
    area = [c for c in plot.childItems() if c.objectName() == "plotZoomArea"][0]
    y = area.height() / 2
    start = area.mapToScene(QPointF(area.width() * 0.2, y)).toPoint()
    end = area.mapToScene(QPointF(area.width() * 0.7, y)).toPoint()
    QTest.mousePress(running.window, Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(running.window, end)
    QTest.mouseRelease(running.window, Qt.LeftButton, Qt.NoModifier, end)
    ui.settle()
    vm = running.h.shell.logger
    assert 0 <= vm.zoomStart < vm.zoomEnd
    assert ui.find("plot_AGC.RSSI.RSSI").property("xMin") == vm.zoomStart
    ui.click("loggerResetZoomButton")
    assert vm.zoomStart == -1


@pytest.mark.req("17.rate")
def test_sample_rate_applies_when_leaving_the_field_and_rejects_bad_values(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.exists("loggerRateField"))
    ui.click("loggerRateField")
    for ch in "0.25":
        ui._key(0, ch)  # the click selected the old value, so typing replaces it
    ui.click("watchIntervalField")  # leave the field without pressing Enter
    assert running.h.shell.logger.rateText == "0.25"

    ui.click("loggerRateField")
    for ch in "9999":
        ui._key(0, ch)
    ui.click("watchIntervalField")
    ui.wait_for(lambda: ui.text("loggerRateField") == "0.25")  # rejected value snaps back
    assert running.h.shell.logger.rateText == "0.25"


@pytest.mark.req("18.rate")
def test_watch_refresh_rate_applies_when_leaving_the_field(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.exists("watchIntervalField"))
    ui.click("watchIntervalField")
    for ch in "2.5":
        ui._key(0, ch)
    ui.click("loggerRateField")
    assert running.h.shell.watch.intervalText == "2.5"


def test_a_running_logger_swaps_start_for_a_stop_button(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.exists("loggerRecordButton"))
    running.h.shell.logger.toggleRecording()
    ui.wait_for(lambda: ui.find("loggerRecordButton").property("variant") == "danger")
    assert ui.text("loggerRecordButton") == "Stop"


def test_clicking_another_page_stops_the_watch_and_the_logger(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.exists("loggerRecordButton") and ui.enabled("loggerRecordButton"))
    ui.click("loggerRecordButton")
    ui.click("segment_Live")
    ui.wait_for(lambda: ui.text("loggerRecordButton") == "Stop" and running.h.shell.watch.live)
    ui.navigate("registers")
    ui.wait_for(lambda: not running.h.shell.watch.live and not running.h.services.logger.recording)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.text("loggerRecordButton") == "Start")
    assert ui.find("segment_Live").property("inviting") is True



@pytest.mark.req("18.rate")
def test_a_poll_doesnt_reset_a_refresh_rate_being_typed(running, qtbot):
    """Found in review: every poll put the current rate back while it was being typed."""
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.exists("watchIntervalField"))
    running.h.shell.watch.toggleLive()
    ui.click("watchIntervalField")
    for ch in "2.5":
        ui._key(0, ch)
    updates = []
    running.h.shell.watch.changed.connect(lambda: updates.append(1))
    running.h.scheduler.advance(3000)
    ui.settle()
    assert updates                                                    # new values came in meanwhile
    assert ui.text("watchIntervalField") == "2.5"
    ui.click("loggerRateField")
    assert running.h.shell.watch.intervalText == "2.5"


@pytest.mark.req("17.rate")
def test_recording_doesnt_reset_a_sample_rate_being_typed(running, qtbot):
    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.exists("loggerRecordButton"))
    ui.click("loggerRecordButton")
    ui.click("loggerRateField")
    for ch in "0.25":
        ui._key(0, ch)
    samples = running.h.shell.logger.sampleCount
    running.h.scheduler.advance(3000)
    ui.settle()
    assert running.h.shell.logger.sampleCount > samples
    assert ui.text("loggerRateField") == "0.25"
    ui.click("watchIntervalField")
    assert running.h.shell.logger.rateText == "0.25"


@pytest.mark.req("17.zoom")
def test_a_zoom_drag_released_past_the_axis_zooms_to_the_plots_edge(running, qtbot):
    """Found in review: releasing left of the Y axis stored a negative start, which read as "not zoomed" and hid
    Reset zoom."""
    from PyQt5.QtCore import QPointF, Qt
    from PyQt5.QtTest import QTest

    ui = Ui(running.app, qtbot)
    ui.navigate("watch")
    ui.wait_for(lambda: ui.exists("loggerRecordButton"))
    ui.click("loggerRecordButton")
    running.h.scheduler.advance(10_000)
    ui.wait_for(lambda: ui.exists("plot_SYNTH.FREQ.FREQ"))
    plot = ui.find("plot_SYNTH.FREQ.FREQ")
    area = [c for c in plot.childItems() if c.objectName() == "plotZoomArea"][0]
    y = area.height() / 2
    start = area.mapToScene(QPointF(area.width() * 0.5, y)).toPoint()
    end = area.mapToScene(QPointF(-30, y)).toPoint()             # over the Y axis labels
    QTest.mousePress(running.window, Qt.LeftButton, Qt.NoModifier, start)
    QTest.mouseMove(running.window, end)
    QTest.mouseRelease(running.window, Qt.LeftButton, Qt.NoModifier, end)
    ui.settle()
    vm = running.h.shell.logger
    assert 0 <= vm.zoomStart < vm.zoomEnd
    assert ui.visible("loggerResetZoomButton")
