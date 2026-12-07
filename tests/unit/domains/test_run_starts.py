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
