"""SiBench started on a position (--position, as the Debug Harness opens it) shows that position."""

from __future__ import annotations

from sibench_ui.app.container import ServiceContainer
from sibench_ui.gateway.fake import FakeStationGateway
from bench_kit.scheduler import ManualScheduler
from sibench_ui.shared.interactions import ScriptedInteractions


def test_starting_on_a_position_shows_that_position(qapp, tmp_path):
    scheduler = ManualScheduler()
    container = ServiceContainer(FakeStationGateway(scheduler), tmp_path, scheduler, "test", ScriptedInteractions())
    container.start(autoconnect=True, position=3)
    scheduler.advance(10_000)
    assert container.state.position == 3
    assert container.state.chip is not None       # connected, and its tree loaded: it's the DUT on screen
