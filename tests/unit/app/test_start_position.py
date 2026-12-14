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


def test_a_position_asked_for_at_launch_isnt_remembered_and_none_keeps_the_last(qapp, tmp_path):
    scheduler = ManualScheduler()
    container = ServiceContainer(FakeStationGateway(scheduler), tmp_path, scheduler, "test", ScriptedInteractions())
    container.state.set_position(2)
    container.start(position=3)
    assert container.state.position == 3 and container.prefs.value.last_position == 2
    container.state.set_position(4)               # picked by the user: remembered
    assert container.prefs.value.last_position == 4


def test_starting_without_a_position_shows_the_last_one(qapp, tmp_path):
    scheduler = ManualScheduler()
    container = ServiceContainer(FakeStationGateway(scheduler), tmp_path, scheduler, "test", ScriptedInteractions())
    container.state.set_position(2)
    container.start()
    assert container.state.position == 2 and container.prefs.value.last_position == 2
