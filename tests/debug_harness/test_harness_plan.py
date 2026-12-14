"""The plan is shown before a run (H-RUN-5) and runs exactly as shown (H-RUN-6): Run Test and Run once resolve the
instance into a plan, the Run page shows it, and nothing touches the hardware until the user presses Start."""

from __future__ import annotations

from PyQt5.QtGui import QGuiApplication

from bench_kit.call import Call
from dh_support import PMON, RUN_MS, SESSION_OPEN_MS, SWEEP


def facts(dh) -> dict:
    return {row["label"]: row["value"] for row in dh.run.facts.items}


def test_run_test_shows_the_plan_and_runs_nothing_until_start(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    assert dh.shell.page == "setup" and dh.run.planShown        # a popup over the page: no page change
    assert dh.run.title == "Run of GpPmonTest" and dh.run.outcomeText == "Not started"
    assert dh.run.outcomeLevel == "info" and dh.run.summaryText == "1 step"
    assert [(s["instance"], s["statusText"]) for s in dh.run.steps.items] == [(PMON, "Planned")]
    assert dh.fake.facts(1).activity == "idle" and dh.shell.stateText == "Initialized"
    assert dh.run.canStart and not dh.run.running
    dh.run.start()
    assert not dh.run.planShown and dh.shell.stateText == "Running"
    dh.advance(RUN_MS)
    assert dh.run.outcomeText == "Passed" and dh.run.pillText == "Passed" and dh.shell.page == "setup"


def test_the_plan_says_where_at_what_condition_and_what_is_simulated(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    shown = facts(dh)
    assert shown["Position"] == "1"
    assert shown["DUT config"].startswith("Station default (") and shown["Station config"].startswith("Station default (")
    assert shown["Temperature"] == "25 °C, simulated chamber: no physical temperature change"
    assert shown["Rails"].endswith(" · recorded only, not applied to the supplies")
    assert shown["DUT"] == "Real" and shown["Order"] == "As listed" and shown["Stops"] == "At the first failure"


def test_discard_drops_the_plan_without_running_it(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    dh.run.discard()
    assert not dh.run.planShown and dh.run.title == "Opening the session"
    dh.advance(RUN_MS)
    assert dh.fake.facts(1).activity == "idle"


def test_an_edit_after_the_plan_was_made_means_resolving_again(dh):
    dh.open_session()
    dh.choose(PMON)
    original = dh.tests.text
    dh.tests.runTest()
    dh.tests.editText(original.replace('value="20"', 'value="21"'))
    assert not dh.run.canStart
    assert dh.run.startWhy == f"{PMON} changed since this plan was made: run it again from Tests"
    dh.run.start()                       # refused: what would run isn't what the editor shows
    assert dh.fake.facts(1).activity == "idle"
    dh.tests.editText(original)          # back to what the plan holds
    assert dh.run.canStart


def test_a_one_shot_plan_goes_stale_when_setup_changes(dh):
    dh.configure()
    dh.choose(PMON)
    dh.tests.runOnce()
    assert dh.run.title == "Run once of GpPmonTest" and dh.run.canStart
    dh.setup.setText("output_dir", r"C:\temp\other")
    assert not dh.run.canStart
    assert dh.run.startWhy == "The configuration changed since this plan was made: run it again from Tests"


def test_a_plan_with_problems_shows_them_and_cannot_start(dh):
    dh.open_session()
    dh.choose(PMON)
    # someone breaks the file after the harness read it: the station's check at resolve finds it
    dh.fake.edit_on_disk(PMON, dh.tests.text.replace('value="20"', 'value="x"'))
    dh.tests.runTest()
    assert dh.run.planShown and dh.run.outcomeText == "Has problems" and dh.run.outcomeLevel == "danger"
    assert dh.run.issues.count >= 1 and dh.run.issues.get(0)["severity"] == "error"
    assert not dh.run.canStart and dh.run.startWhy == "Fix the problems below, then run it again from Tests"


def test_closing_the_session_shows_the_closing_in_place_of_a_waiting_plan(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    dh.shell.closeSession()
    dh.advance(SESSION_OPEN_MS)
    assert not dh.run.planShown and dh.run.title == "Closing the session"


def test_a_session_plan_cannot_start_once_its_session_is_closed_elsewhere(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    config = dh.container.state.session_config
    dh.fake.close_session(1)                # another client
    dh.advance(SESSION_OPEN_MS)
    ended = "The session this plan was made in has ended: run it again from Tests"
    assert dh.run.planShown and not dh.run.canStart and dh.run.startWhy == ended
    dh.fake.open_session(config)            # and opens a new one: still not this plan's session
    dh.advance(SESSION_OPEN_MS)
    assert not dh.run.canStart and dh.run.startWhy == ended


def test_a_session_plan_is_for_the_position_it_was_made_at(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    dh.container.state.set_position(2)
    assert not dh.run.canStart and dh.run.startWhy == "This plan is for position 1: run it again from Tests"


def test_opening_a_session_shows_how_it_went_in_place_of_a_waiting_run_once_plan(dh):
    dh.configure()
    dh.choose(PMON)
    dh.tests.runOnce()
    assert dh.run.planShown
    dh.shell.openSession()
    dh.advance(SESSION_OPEN_MS)
    assert not dh.run.planShown and dh.run.title == "Opening the session" and dh.run.outcomeText != "Not started"


def test_the_station_config_chosen_on_setup_is_the_one_the_plan_uses(dh):
    dh.configure()
    dh.setup.setText("station_config", r"  C:\bench\LAB-FAKE-01_StationConfiguration_rf.json ")
    dh.choose(PMON)
    dh.tests.runOnce()
    assert facts(dh)["Station config"] == r"C:\bench\LAB-FAKE-01_StationConfiguration_rf.json"


def test_a_station_config_the_station_does_not_have_stops_the_session_opening(dh):
    dh.configure()
    dh.setup.setText("station_config", r"C:\bench\missing.txt")
    dh.shell.openSession()
    assert dh.fake.facts(1).session is None
    assert r"No station config C:\bench\missing.txt" in dh.shell.statusMessage


def clipboard() -> str:
    return QGuiApplication.clipboard().text()


def test_copy_puts_a_failed_steps_failure_on_the_clipboard(dh):
    dh.fake.script_failure(SWEEP, "gain too low")
    dh.open_session()
    dh.choose(SWEEP)
    dh.tests.runTest()
    dh.run.start()
    dh.advance(RUN_MS)
    step = dh.run.steps.get(0)
    # a test failing isn't the run failing, but the run bar's copy has the failure, as the console does
    assert step["failed"] and dh.run.pillText == "Finished with failures"
    assert dh.run.outcomeError.startswith(f"Step 1 of Run of RxLpwAgcSweepTest: {SWEEP}")
    dh.run.copyOutcome()
    copied = clipboard()
    assert copied.startswith(f"Step 1 of Run of RxLpwAgcSweepTest: {SWEEP} (RxLpwAgcSweepTest)\n")
    assert "AssertionError: gain too low\nPhase: measure\nTraceback: run.log:1183" in copied
    assert "\nRun log: " in copied


def test_copy_puts_the_runs_error_on_the_clipboard(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    dh.run.start()
    dh.advance(100)
    dh.fake.set_fault(1, "runner_crashed")
    assert dh.run.outcomeError.startswith("Run of GpPmonTest: Interrupted: runner_crashed")
    dh.run.copyOutcome()
    assert clipboard() == dh.run.outcomeError


def test_copy_puts_the_plans_problems_on_the_clipboard(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.fake.edit_on_disk(PMON, dh.tests.text.replace('value="20"', 'value="x"'))
    dh.tests.runTest()
    dh.run.copyProblems()
    issue = dh.run.issues.get(0)
    assert clipboard().startswith(f"Error: {issue['message']} ({issue['path']})")


def test_a_session_that_ends_while_the_plan_is_being_made_makes_it_stale(dh):
    dh.open_session()
    dh.choose(PMON)
    pending = []
    real_resolve = dh.fake.resolve

    def slow_resolve(*args):
        call = Call()
        pending.append(lambda: real_resolve(*args).then(call.resolve, call.reject))
        return call

    dh.fake.resolve = slow_resolve
    config = dh.container.state.session_config
    dh.tests.runTest()
    dh.fake.close_session(1)                # another client, before the plan comes back
    dh.advance(SESSION_OPEN_MS)
    dh.fake.open_session(config)
    dh.advance(SESSION_OPEN_MS)
    pending.pop()()
    assert dh.run.planShown and not dh.run.canStart
    assert dh.run.startWhy == "The session this plan was made in has ended: run it again from Tests"
