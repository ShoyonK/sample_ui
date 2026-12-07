"""ActivityTracker (gateway/activities.py): events go to whoever follows the activity, and an activity whose owner
the station shows idle, with no finish after GRACE_MS, is finished as interrupted."""

from sibench_ui.core.observable import Event
from sibench_ui.gateway.activities import GRACE_MS, ActivityTracker
from sibench_ui.gateway.scheduler import ManualScheduler
from sibench_ui.models.facts import InstrumentFacts, PositionFacts
from sibench_ui.models.station import ActivityFinished, ActivityProgress, StationStatus, StatusChanged


class Source:
    def __init__(self) -> None:
        self.events = Event()


def setup():
    source, clock = Source(), ManualScheduler()
    tracker = ActivityTracker(source, clock)
    done: list = []
    return source, clock, tracker, done


def status(dut_activity="idle", eca_activity="idle"):
    return StatusChanged(StationStatus("r1", [PositionFacts(1, True, activity=dut_activity)],
                                       [InstrumentFacts("eca1", "eca", True, activity=eca_activity)]))


def test_progress_then_the_finish_go_to_the_follower_once():
    source, _, tracker, done = setup()
    progress: list = []
    tracker.follow("a1", progress.append, done.append, position=1)
    source.events.emit(ActivityProgress("a1", 1, 1, 2, "Writing"))
    source.events.emit(ActivityFinished("a1", 1, True))
    source.events.emit(ActivityFinished("a1", 1, True))   # a duplicate is ignored
    assert len(progress) == 1 and [d.ok for d in done] == [True]


def test_an_idle_owner_without_a_finish_ends_the_activity_as_interrupted_after_the_grace():
    source, clock, tracker, done = setup()
    tracker.follow("a1", lambda _: None, done.append, position=1)
    source.events.emit(status(dut_activity="idle"))
    clock.advance(GRACE_MS - 1)
    assert done == []
    clock.advance(1)
    assert len(done) == 1 and not done[0].ok and "result never arrived" in done[0].error.message


def test_a_status_sent_just_before_the_finish_doesnt_interrupt_it():
    """The fake's instruments send the status change first, then the finish."""
    source, clock, tracker, done = setup()
    tracker.follow("c1", lambda _: None, done.append, instrument_id="eca1")
    source.events.emit(status(eca_activity="idle"))
    source.events.emit(ActivityFinished("c1", 0, True, instrument_id="eca1", result={"capture_id": "x"}))
    clock.advance(GRACE_MS * 2)
    assert [d.result for d in done] == [{"capture_id": "x"}]


def test_an_owner_still_busy_is_left_running():
    """No news from a run the station still shows running isn't an end (open question 1)."""
    source, clock, tracker, done = setup()
    tracker.follow("a1", lambda _: None, done.append, position=1)
    source.events.emit(status(dut_activity="executing"))
    clock.advance(GRACE_MS * 10)
    assert done == []


def test_an_owner_busy_again_by_the_end_of_the_grace_is_left_running():
    source, clock, tracker, done = setup()
    tracker.follow("a1", lambda _: None, done.append, position=1)
    source.events.emit(status(dut_activity="idle"))
    source.events.emit(status(dut_activity="executing"))
    clock.advance(GRACE_MS)
    assert done == []


def test_another_owner_going_idle_doesnt_touch_this_activity():
    source, clock, tracker, done = setup()
    tracker.follow("c1", lambda _: None, done.append, instrument_id="eca1")
    source.events.emit(status(dut_activity="idle", eca_activity="capturing"))
    clock.advance(GRACE_MS)
    assert done == []


def test_a_finish_that_arrives_before_the_start_reply_still_reaches_the_follower():
    """Found in the third review: the station promises no order between a start call's reply and the activity's
    events, so a quick run's finish could come before follow() and be dropped; the run then showed Running…"""
    source, clock, tracker, done = setup()
    source.events.emit(status(dut_activity="busy"))
    source.events.emit(ActivityFinished("a1", 1, True))
    source.events.emit(status(dut_activity="idle"))
    tracker.follow("a1", lambda _: None, done.append, position=1)
    assert [d.ok for d in done] == [True]


def test_following_an_activity_whose_owner_already_shows_idle_ends_it_after_the_grace():
    """The idle status came before follow(), and no later status change would have noticed it."""
    source, clock, tracker, done = setup()
    source.events.emit(status(dut_activity="idle"))
    tracker.follow("a1", lambda _: None, done.append, position=1)
    clock.advance(GRACE_MS)
    assert len(done) == 1 and not done[0].ok


def test_an_owner_that_turns_busy_within_the_grace_keeps_a_new_activity_running():
    """The idle status seen at follow() was from before the start: the station's busy status comes next."""
    source, clock, tracker, done = setup()
    source.events.emit(status(dut_activity="idle"))
    tracker.follow("a1", lambda _: None, done.append, position=1)
    source.events.emit(status(dut_activity="busy"))
    clock.advance(GRACE_MS * 2)
    assert done == []
