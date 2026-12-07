"""Closing SiBench stops everything that repeats, and a viewer that failed to open can open again. Found in the
third review."""

import pytest

from sibench_ui.app import launch


def test_closing_stops_the_watch_and_the_data_logger(harness):
    """Inside another program's Qt loop (launch_viewer) the loop runs on after the window closes; the logger's
    polling went on reading the DUT for nobody."""
    harness.shell.logger.setRateText("0.01")          # polling
    harness.shell.logger.toggleRecording()
    harness.services.watch.start()
    harness.scheduler.advance(100)
    harness.container.stop()
    reads = len(harness.fake.calls)
    harness.scheduler.advance(1000)
    assert len(harness.fake.calls) == reads
    assert harness.fake.calls_to("registers.unwatch")   # the station's watch ends too


def test_a_viewer_whose_window_failed_to_load_can_be_launched_again(monkeypatch):
    """It was remembered before loading, so every later launch only 'brought to front' a window that never was."""
    class BrokenApp:
        shut = False

        def load(self):
            raise RuntimeError("QML failed")

        def shutdown(self):
            self.shut = True

    broken = BrokenApp()
    monkeypatch.setattr(launch, "setup_logging", lambda *a: None)
    monkeypatch.setattr(launch, "build_app", lambda *a, **k: (broken, None))
    monkeypatch.setattr(launch, "_running", None)
    with pytest.raises(RuntimeError):
        launch.launch_viewer_async()
    assert launch._running is None and broken.shut
