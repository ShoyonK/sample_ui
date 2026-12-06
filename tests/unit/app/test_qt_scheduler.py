"""QtScheduler.every keeps its rate: the data logger's polling depends on it (req 17)."""

import statistics
import time

import pytest
from PyQt5.QtCore import QEventLoop, QTimer

from sibench_ui.app.qt_scheduler import PRECISE_BELOW_MS, QtScheduler
from sibench_ui.shared.qt import COARSE_TIMER, PRECISE_TIMER


def _timer_of(handle):
    return handle._timer


def test_short_intervals_use_the_precise_timer(qapp):
    scheduler = QtScheduler()
    short, long = scheduler.every(50, lambda: None), scheduler.every(PRECISE_BELOW_MS, lambda: None)
    try:
        assert _timer_of(short).timerType() == PRECISE_TIMER
        assert _timer_of(long).timerType() == COARSE_TIMER
    finally:
        short.cancel()
        long.cancel()


# The most a precise timer's median gap may be, as a multiple of the interval. Windows' coarse timer snaps to the
# ~15.6 ms system tick: 1.25x at 50 ms (62.5 ms), 1.56x at 20 and 10 ms. So the limit sits just under the coarse
# gap, with room for a busy machine where the coarse timer is far off (10 ms: one late tick is already 1.1x).
LIMIT = {50: 1.2, 20: 1.4, 10: 1.4}


@pytest.mark.parametrize("ms", sorted(LIMIT, reverse=True))
def test_a_repeating_timer_fires_at_the_rate_asked_for(qapp, ms):
    """The data logger's polling rate. Checks the median gap between ticks, not the tick count: a busy machine can
    stall the event loop for a moment, which loses ticks from a count but barely moves the median."""
    ticks = []
    scheduler = QtScheduler()
    handle = scheduler.every(ms, lambda: ticks.append(time.perf_counter()))
    try:
        loop = QEventLoop()
        QTimer.singleShot(1000, loop.quit)
        loop.exec_()
    finally:
        handle.cancel()   # never leave a fast repeating timer running into later tests
    assert len(ticks) >= 5, f"only {len(ticks)} ticks in 1 s at {ms} ms"
    gap_ms = statistics.median(b - a for a, b in zip(ticks, ticks[1:])) * 1000
    assert gap_ms <= ms * LIMIT[ms], f"ticks every {gap_ms:.1f} ms when asked for {ms} ms"
