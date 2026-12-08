"""Runs between their start call and its reply, and while they run: nothing the user does is dropped or doubled,
and the page never loses track of a run. Found in the third review."""

import pytest


def hold_replies(harness):
    harness.fake.auto_resolve = False


def release(harness):
    harness.fake.auto_resolve = True
    harness.fake.release()
    harness.scheduler.run_pending()


# ---- sequences ----------------------------------------------------------------------------------------------

def test_a_running_sequence_cant_be_renamed_or_deleted(harness):
    """The page finds a run by its sequence's name: renaming or deleting it hid the run and its Abort button."""
    seqs = harness.services.sequences
    name = harness.shell.sequences.selectedName
    hold_replies(harness)
    harness.shell.sequences.run()
    with pytest.raises(ValueError, match="is running"):
        seqs.rename(name, "renamed")
    harness.ix.answer_next(True)
    harness.shell.sequences.deleteSequence()
    assert name in seqs.sequences
    assert "is running" in harness.ix.toasts[-1][1]
    release(harness)


def test_abort_pressed_before_the_start_reply_still_aborts(harness):
    """Abort did nothing until the start reply had given the run its activity id."""
    hold_replies(harness)
    harness.shell.sequences.run()
    harness.shell.sequences.abort()
    assert harness.fake.calls_to("activity.abort") == []
    release(harness)
    assert len(harness.fake.calls_to("activity.abort")) == 1


def test_stop_pressed_before_the_test_runs_start_reply_still_stops_it(harness):
    tests = harness.services.station_tests
    tests.load()
    harness.scheduler.run_pending()
    assert tests.tests
    hold_replies(harness)
    tests.start([t.id for t in tests.tests][:1])
    tests.stop()
    release(harness)
    assert len(harness.fake.calls_to("activity.abort")) == 1


# ---- instruments --------------------------------------------------------------------------------------------

def test_a_second_capture_click_before_the_first_reply_starts_nothing(harness):
    eca = harness.shell.eca
    hold_replies(harness)
    eca.capture()
    assert eca.capturing and not eca.canCapture
    eca.capture()
    release(harness)
    assert len(harness.fake.calls_to("instruments.eca.capture")) == 1


def test_a_second_wait_click_before_the_first_reply_starts_nothing(harness):
    ch = harness.shell.chamber
    hold_replies(harness)
    ch.waitForStable()
    assert ch.waiting and not ch.canWait
    ch.waitForStable()
    release(harness)
    assert len(harness.fake.calls_to("instruments.chamber.wait_stable")) == 1


def test_an_abort_pressed_before_the_waits_start_reply_still_aborts(harness):
    """The Stop button shows from the click, but pressing it before the reply did nothing."""
    ch = harness.shell.chamber
    hold_replies(harness)
    ch.waitForStable()
    ch.abortWait()
    release(harness)
    assert len(harness.fake.calls_to("activity.abort")) == 1


def test_an_abort_pressed_before_the_captures_start_reply_still_aborts(harness):
    eca = harness.shell.eca
    hold_replies(harness)
    eca.capture()
    eca.abort()
    release(harness)
    assert len(harness.fake.calls_to("activity.abort")) == 1


# ---- an activity that finishes before its start reply -------------------------------------------------------

def finishing_before_its_reply(harness, method, ok=True, results=()):
    """The station sends the activity's finish before the reply that names it, which the API allows."""
    from sibench_ui.gateway.call import Call
    from sibench_ui.models.station import ActivityFinished
    original = getattr(harness.fake, method)

    def early(position, *args, **kwargs):
        original(position, *args, **kwargs)   # recorded, as a real call is
        harness.fake.events.emit(ActivityFinished("early-1", position, ok, list(results)))
        return Call.succeeded("early-1")
    setattr(harness.fake, method, early)


def test_a_test_run_that_finished_before_its_reply_leaves_no_ticker_running(harness):
    """The 500 ms progress ticker started after the run had already ended, and fired for good."""
    tests = harness.services.station_tests
    tests.load()
    harness.scheduler.run_pending()
    finishing_before_its_reply(harness, "run_tests")
    ticks = []
    tests.progress.connect(lambda *_: ticks.append(1))
    tests.start([t.id for t in tests.tests][:1])
    harness.scheduler.run_pending()
    assert not tests.run.running
    ticks.clear()
    harness.scheduler.advance(2000)
    assert ticks == []
    assert harness.fake.calls_to("activity.abort") == []


def test_a_test_run_that_finished_before_its_reply_keeps_its_results(harness):
    """Found in review #5: results came only from progress events, which were lost then, so a run whose test failed
    showed no results and logged success."""
    tests = harness.services.station_tests
    tests.load()
    harness.scheduler.run_pending()
    first, second = [t.id for t in tests.tests][:2]
    results = [{"id": first, "passed": True, "started": 1.0, "duration_s": 0.5, "notes": "", "output": []},
               {"id": second, "passed": False, "started": 2.0, "duration_s": 0.5, "notes": "Too low", "output": ["x"]}]
    finishing_before_its_reply(harness, "run_tests", ok=False, results=results)
    tests.start([first, second])
    harness.scheduler.run_pending()
    run = tests.run
    assert [(r.test.id, r.passed, r.notes) for r in run.results] == [(first, True, ""), (second, False, "Too low")]
    assert run.summary() == "1 passed, 1 failed"


def test_an_action_that_finished_before_its_reply_says_it_started_before_it_finished(harness):
    actions = harness.services.actions
    finishing_before_its_reply(harness, "run_sequence")
    lines = []
    actions.console.connect(lambda level, text: lines.append(text))
    actions.run([next(iter(actions.actions))])
    harness.scheduler.run_pending()
    started = next(i for i, t in enumerate(lines) if t.startswith("▶"))
    assert all(not t.startswith("✓") for t in lines[:started])


def test_a_stopped_tracker_arms_no_timer_for_a_status_that_comes_during_teardown(harness):
    from sibench_ui.models.station import ActivityFinished
    tracker = harness.container._activities
    done = []
    tracker.follow("a-1", lambda e: None, done.append, position=1)
    tracker.stop()
    harness.fake.drop_dut(1)   # a status showing DUT 1 idle: it armed a grace timer
    harness.scheduler.advance(5000)
    harness.fake.events.emit(ActivityFinished("a-1", 1, True))
    assert done == []
