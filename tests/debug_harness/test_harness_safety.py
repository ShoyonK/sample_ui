"""Integration: the second review's fixes, through the ViewModels on the real container and the in-memory fake.

The fake answers at once; a real station answers later. `held` makes one of the fake's calls wait until the test
releases it, which is where the races were.
"""

from __future__ import annotations

import json
from typing import Callable, List

import pytest
from PyQt5.QtGui import QGuiApplication

from bench_kit.call import Call
from debug_harness.core.config_form import default_draft, parse, read_draft
from debug_harness.gateway.activities import ActivityRouter
from debug_harness.models.station import ActivityFinished, ActivityProgress
from debug_harness.models.tests import Issue
from debug_harness.stores.files import NAME_RULE, HarnessFiles, StoreError
from dh_support import PMON, RUN_MS, SESSION_OPEN_MS, SWEEP, DebugHarness
from station_protocol.errors import ApiError, ErrorCode


class Held:
    """Replaces one fake method: each call waits in `pending` until release() or fail()."""

    def __init__(self, fake, name: str) -> None:
        self.real = getattr(fake, name)
        self.pending: List[Callable[[], None]] = []
        self.calls = 0
        setattr(fake, name, self)

    def __call__(self, *args):
        self.calls += 1
        call: Call = Call()
        self.pending.append(lambda: self.real(*args).then(call.resolve, call.reject))
        self._last = call
        return call

    def release(self) -> None:
        self.pending.pop(0)()

    def fail(self, error: ApiError) -> None:
        self.pending.pop(0)
        self._last.reject(error)


# ---- files -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["../draft", "..", ".", " lead", "trail.", "CON", "nul", "com1.cold", "a/b", "a\\b"])
def test_a_profile_name_is_never_a_path_nor_a_device(tmp_path, name):
    files = HarnessFiles(tmp_path)
    with pytest.raises(StoreError, match="starting and ending with a letter or digit"):
        files.save_profile(name, default_draft())
    with pytest.raises(StoreError):
        files.load_profile(name)


def test_loading_a_profile_by_a_path_is_refused(dh):
    dh.setup.openProfiles("load")
    dh.setup.loadProfile("../draft")
    assert dh.setup.profileError == NAME_RULE


def test_json_constants_like_nan_are_refused(tmp_path):
    (tmp_path / "draft.json").write_text('{"schema": 1, "draft": {"rails": [{"max_voltage_v": NaN}]}}')
    with pytest.raises(StoreError, match="NaN"):
        HarnessFiles(tmp_path).load_draft()
    (tmp_path / "draft.json").write_text('{"schema": true, "draft": {}}')
    with pytest.raises(StoreError, match="schema version True"):
        HarnessFiles(tmp_path).load_draft()


def test_a_rail_limit_that_is_not_a_real_number_allows_nothing():
    rail = {"name": "VDD", "supply_channel": "V0", "voltage_v": "3.3", "current_limit_a": "0.1", "enabled": True}
    assert read_draft({"rails": [{**rail, "max_voltage_v": float("nan")}]}) == (None, "rail 1 has no valid "
                                                                                     "max_voltage_v")
    draft = {**default_draft(), "output_dir": "x", "rails": [{**rail, "max_voltage_v": float("inf")}]}
    assert parse(draft).errors == {"rails.0.voltage_v": "Above this rail's limit (0 V)"}


# ---- the router --------------------------------------------------------------------------------------------------

class Source:
    def __init__(self) -> None:
        from bench_kit.observable import Event
        self.events = Event()


def test_a_repeated_finish_is_delivered_once():
    source, seen = Source(), []
    router = ActivityRouter(source)
    finished = ActivityFinished("a1", True, None, None)
    source.events.emit(finished)
    source.events.emit(finished)
    source.events.emit(ActivityProgress("a1", "setup", "late", 1, 1))
    router.follow("a1", lambda p: seen.append(p.message), lambda f: seen.append("done"))
    source.events.emit(finished)
    assert seen == ["done"]


# ---- one activity at a time (H-RUN-8) and cancel -----------------------------------------------------------------

def test_a_double_click_opens_one_session(dh):
    dh.configure()
    held = Held(dh.fake, "open_session")
    dh.shell.openSession()
    dh.shell.openSession()
    assert held.calls == 1 and dh.shell.statusMessage == "Wait until opening the session ends"
    held.release()
    dh.advance(SESSION_OPEN_MS)
    assert dh.shell.sessionOpen and dh.run.outcomeText == "Session open"


def test_cancel_before_the_start_reply_is_sent_once_the_id_arrives(dh):
    dh.open_session()
    dh.choose(PMON)
    held = Held(dh.fake, "run")
    dh.tests.runTest()
    dh.run.start()
    dh.run.abort()
    assert dh.run.outcomeText == "Cancelling…"
    held.release()
    dh.advance(RUN_MS)
    assert dh.run.outcomeText == "Cancelled"


def test_an_abort_refused_because_the_run_just_ended_keeps_its_result(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    dh.run.start()
    held = Held(dh.fake, "abort")
    dh.run.abort()
    dh.advance(RUN_MS)          # the run ends before the abort is answered
    held.fail(ApiError(ErrorCode.NOT_FOUND, "no activity"))
    assert dh.run.outcomeText == "Passed" and "Couldn't cancel" not in dh.shell.statusMessage


def test_a_run_never_changes_the_page(dh):
    dh.open_session()
    dh.shell.navigate("tests")
    dh.choose(PMON)
    good = dh.tests.text
    dh.tests.editText(good.replace('value="20"', 'value="x"'))
    dh.tests.runTest()
    assert dh.shell.page == "tests" and dh.tests.problemText == "1 problem" and not dh.run.planShown
    dh.tests.editText(good)
    dh.tests.runTest()
    dh.run.start()
    dh.advance(RUN_MS)
    assert dh.shell.page == "tests" and dh.run.outcomeText == "Passed"


def test_opening_a_session_never_changes_the_page(dh):
    dh.shell.openSession()          # not configured
    assert dh.shell.page == "setup"
    dh.shell.navigate("sequences")
    dh.open_session()
    assert dh.shell.page == "sequences" and dh.run.pillText == "Session open"


# ---- the Tests page ----------------------------------------------------------------------------------------------

def test_nothing_is_typed_or_run_before_the_file_has_been_read(dh):
    dh.open_session()
    held = Held(dh.fake, "read_instance")
    dh.choose(PMON)
    assert dh.tests.editorNote == "Reading the file…" and not dh.tests.editable
    assert not dh.tests.canRunTest and dh.tests.runTestWhy == "Reading the file…"
    dh.tests.editText("typed too early")
    held.release()
    assert dh.tests.editable and not dh.tests.edited and "typed too early" not in dh.tests.text


def test_a_file_that_cannot_be_read_can_not_be_saved_over(dh):
    dh.open_session()
    held = Held(dh.fake, "read_instance")
    dh.choose(PMON)
    held.fail(ApiError(ErrorCode.NOT_FOUND, "gone"))
    assert dh.tests.editorNote == f"Couldn't read {PMON}: gone" and not dh.tests.editable
    assert not dh.tests.canRunTest
    dh.tests.runTest()
    assert dh.fake.saves == []


def test_edits_are_kept_when_another_instance_is_chosen(dh):
    """H-XML-4: never dropped silently."""
    dh.choose(PMON)
    edited = dh.tests.text.replace('value="20"', 'value="21"')
    dh.tests.editText(edited)
    dh.choose(SWEEP)
    assert not dh.tests.edited
    dh.choose(PMON)
    assert dh.tests.text == edited and dh.tests.edited


def test_a_file_changed_on_disk_asks_reload_or_overwrite(dh):
    dh.open_session()
    dh.choose(PMON)
    original = dh.tests.text
    mine = original.replace('value="20"', 'value="21"')
    dh.tests.editText(mine)
    theirs = original.replace('value="20"', 'value="22"')
    dh.fake.edit_on_disk(PMON, theirs)
    dh.tests.runTest()
    assert dh.tests.conflict and not dh.tests.editable and dh.fake.saves == []
    assert dh.shell.statusMessage == f"{PMON} changed on disk since it was opened: reload it or overwrite it"
    assert not dh.tests.canRunTest and dh.tests.runTestWhy == "Reload or overwrite the file first"
    dh.tests.overwriteFile()
    assert not dh.tests.conflict and dh.fake.instance_text(PMON) == mine and not dh.tests.edited


def test_reload_after_a_conflict_drops_the_edits(dh):
    dh.choose(PMON)
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="21"'))
    theirs = dh.tests.text.replace('value="21"', 'value="22"')
    dh.fake.edit_on_disk(PMON, theirs)
    dh.configure()
    dh.tests.runOnce()
    assert dh.tests.conflict
    dh.tests.reloadFile()
    assert dh.tests.text == theirs and not dh.tests.edited and not dh.tests.conflict


def test_edits_kept_across_instances_still_notice_a_change_on_disk(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="21"'))
    dh.choose(SWEEP)
    dh.fake.edit_on_disk(PMON, dh.fake.instance_text(PMON) + "\n")
    dh.choose(PMON)
    dh.tests.runTest()
    assert dh.tests.conflict


def test_warnings_do_not_stop_a_run(dh):
    dh.open_session()
    real = dh.fake.read_instance

    def with_warning(name):
        return real(name).map(lambda f: type(f)(f.name, f.text, (Issue(name, "slow", "Takes long", "warning", 3),),
                                                f.sha256))

    dh.fake.read_instance = with_warning
    dh.choose(PMON)
    assert dh.tests.problemText == "1 problem"
    dh.tests.runTest()
    dh.run.start()
    dh.advance(RUN_MS)
    assert dh.run.outcomeText == "Passed"


def test_a_one_shot_run_is_for_the_position_it_was_configured_for(dh):
    dh.configure()
    dh.choose(PMON)
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="21"'))
    held = Held(dh.fake, "save_instance")
    dh.tests.runOnce()
    dh.setup.setChoice("position", "2")      # while the save is on its way
    dh.advance(0)
    held.release()
    # the plan is for position 1, as configured when Run once was pressed; Setup has changed since, so it
    # can't start as shown (H-RUN-6)
    assert dh.run.planShown and dh.run.facts.get(0) == {"label": "Position", "value": "1"}
    assert not dh.run.canStart
    assert dh.run.startWhy == "The configuration changed since this plan was made: run it again from Tests"
    dh.run.start()
    assert dh.fake.facts(1).activity == "idle" and dh.fake.facts(2).activity == "idle"


def test_the_condition_shown_is_the_open_sessions_not_setups(dh):
    dh.open_session()
    dh.setup.setText("chamber.temperature_c", "-20")
    assert dh.tests.conditionText == "At 25 °C (simulated chamber), from the open session"
    dh.shell.closeSession()
    dh.advance(RUN_MS)
    assert dh.tests.conditionText == "At -20 °C (simulated chamber), from Setup"


# ---- recovery, the position, start-up ----------------------------------------------------------------------------

def test_the_position_is_locked_while_recovering(dh):
    dh.configure()
    dh.fake.set_fault(1, "tripped")
    held = Held(dh.fake, "recover")
    dh.shell.recover()
    dh.shell.confirm()
    assert dh.setup.positionLocked == "Wait until position 1 has recovered"
    dh.shell.recover()
    dh.shell.confirm()
    assert held.calls == 1
    held.release()
    assert dh.setup.positionLocked == ""


def test_a_startup_warning_is_not_overwritten_by_the_workspace_loading(qapp, tmp_path):
    (tmp_path / "draft.json").write_text(json.dumps({"schema": 1, "draft": {"position": "x"}}))
    h = DebugHarness(tmp_path)
    assert h.shell.statusMessage.startswith("The saved configuration was set aside")
    assert h.tests.tree.count > 0


def test_a_failed_first_status_is_tried_again(qapp, tmp_path):
    h = DebugHarness(tmp_path, start=False)
    real, failures = h.fake.status, [1]

    def status():
        if failures:
            failures.pop()
            return Call.failed(ApiError(ErrorCode.INTERNAL, "busy"))
        return real()

    h.fake.status = status
    h.container.start()
    assert h.shell.statusMessage.startswith("Can't reach the station: busy")
    h.advance(1000)
    assert h.setup.positionLocked == "" and h.tests.tree.count > 0


def test_after_stop_a_late_hello_changes_nothing(qapp, tmp_path):
    h = DebugHarness(tmp_path, start=False)
    held = Held(h.fake, "hello")
    h.container.start()
    h.container.stop()
    held.release()
    assert h.shell.stationText == "Not connected" and h.tests.tree.count == 0


# ---- quitting with a session open (H-RUN-13) ---------------------------------------------------------------------

def quit_now(dh) -> List[str]:
    quits: List[str] = []
    dh.shell.quitReady.connect(lambda: quits.append("quit"))
    return quits


def test_quitting_without_a_session_closes_at_once(dh):
    assert dh.shell.requestQuit()


def test_quitting_with_a_session_closes_it_first(dh):
    dh.open_session()
    quits = quit_now(dh)
    assert not dh.shell.requestQuit() and dh.shell.confirmKind == "quit"
    dh.shell.confirm()
    assert dh.shell.confirmBusy and quits == []
    dh.advance(RUN_MS)
    assert quits == ["quit"] and dh.fake.facts(1).session is None and dh.shell.requestQuit()


def test_quitting_during_a_run_cancels_it_then_closes(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    dh.run.start()
    quits = quit_now(dh)
    dh.shell.requestQuit()
    dh.shell.confirm()
    dh.advance(RUN_MS)
    assert dh.run.title == "Closing the session" and quits == ["quit"]
    assert dh.fake.facts(1).session is None


def test_keep_open_stops_quitting(dh):
    dh.open_session()
    quits = quit_now(dh)
    dh.shell.requestQuit()
    dh.shell.cancelConfirm()
    dh.advance(RUN_MS)
    assert quits == [] and dh.shell.sessionOpen and dh.shell.confirmKind == ""


def test_a_close_that_fails_keeps_the_window_open_and_says_why(dh):
    dh.open_session()
    quits = quit_now(dh)
    dh.fake.close_session = lambda position: Call.failed(ApiError(ErrorCode.HARDWARE_ERROR, "supply not answering"))
    dh.shell.requestQuit()
    dh.shell.confirm()
    assert quits == [] and not dh.shell.confirmBusy
    assert dh.shell.confirmError == "Couldn't close the session: supply not answering"
    dh.shell.copyConfirmError()
    assert QGuiApplication.clipboard().text() == ("Close the session before quitting?\n"
                                                  "Couldn't close the session: supply not answering")


# ---- the Run page ------------------------------------------------------------------------------------------------

def test_an_interrupted_run_says_why_and_counts_the_interrupted_step(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    dh.run.start()
    dh.advance(100)
    dh.fake.set_fault(1, "runner_crashed")
    assert dh.run.outcomeText == "Interrupted: runner_crashed"
    assert dh.run.summaryText == "0 passed · 0 failed · 0 cancelled · 1 interrupted"


def _edit_pmon(dh) -> None:
    dh.choose(PMON)
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="40"'))


def test_quitting_with_unsaved_edits_asks_first(dh):
    """H-XML-4: edits are never dropped silently, quitting included."""
    _edit_pmon(dh)
    quits = quit_now(dh)
    assert not dh.shell.requestQuit() and dh.shell.confirmKind == "edits"
    assert PMON in dh.shell.confirmText and dh.shell.confirmCancel == "Keep open"
    dh.shell.confirm()
    assert quits == ["quit"] and dh.shell.requestQuit()


def test_keeping_the_window_open_for_edits_asks_again_next_time(dh):
    _edit_pmon(dh)
    dh.shell.requestQuit()
    dh.shell.cancelConfirm()
    assert not dh.shell.requestQuit() and dh.shell.confirmKind == "edits"


def test_edits_then_an_open_session_are_both_asked_about(dh):
    dh.open_session()
    _edit_pmon(dh)
    dh.shell.requestQuit()
    kinds: List[str] = []
    dh.shell.changed.connect(lambda: kinds.append(dh.shell.confirmKind))
    dh.shell.confirm()
    assert dh.shell.confirmKind == "quit"
    assert "" not in kinds          # the dialog asks the next question in place, without closing between


def test_a_session_that_ends_elsewhere_takes_its_configuration_with_it(dh):
    from dataclasses import replace
    dh.open_session()
    config = dh.container.state.session_config
    assert config is not None
    dh.fake.close_session(1)
    dh.advance(RUN_MS)
    theirs = replace(config, chamber=replace(config.chamber, temperature_c=85.0))
    dh.fake.open_session(theirs)             # another client's session, with whatever it set
    dh.advance(SESSION_OPEN_MS)
    # not the ended session's configuration: the new session's, as the station says (session.info)
    assert dh.fake.facts(1).session.state == "open" and dh.container.state.session_config == theirs


def test_a_plan_isnt_shown_over_an_activity_started_while_its_edits_were_saved(dh):
    dh.open_session()
    _edit_pmon(dh)
    saves = Held(dh.fake, "save_instance")
    dh.tests.runTest()
    dh.diagnostics.refreshFirmware()              # another activity, started while the save is on its way
    assert dh.container.runs.current is not None
    saves.release()
    dh.advance(0)
    assert dh.container.runs.proposal is None
    assert dh.shell.statusMessage == "The plan wasn't shown: another activity started while it was made"



def test_a_session_reopened_while_the_harness_wasnt_looking_isnt_taken_for_its_own(dh):
    from dataclasses import replace
    dh.open_session()
    assert dh.container.state.session_config is not None
    facts = dh.container.state.facts
    # what the harness sees after a reconnect: a session is open, but the station gave it another id
    asked: List[int] = []
    held = dh.fake.session_info
    dh.fake.session_info = lambda position: (asked.append(position), Call())[1]    # not answered yet
    dh.container.state.set_facts((replace(facts, session=replace(facts.session, session_id="session-99")),))
    assert dh.container.state.session_config is None and asked == [1]   # the station is asked what it has
    dh.fake.session_info = held


def test_a_run_in_a_session_opened_elsewhere_uses_that_sessions_condition_whatever_setup_has(dh):
    """Found in review: Run Test in a session this window didn't open needed a valid configuration on Setup, and
    would have sent Setup's condition rather than the session's."""
    from dataclasses import replace
    from dh_support import PMON
    dh.configure()
    dh.advance(0)
    theirs = replace(dh.container.config.config, chamber=replace(dh.container.config.config.chamber,
                                                                 temperature_c=85.0))
    dh.setup.setText("output_dir", "")       # Setup's configuration has an error now
    dh.advance(0)
    assert dh.container.config.config is None
    dh.fake.open_session(theirs)             # another client's session
    dh.advance(SESSION_OPEN_MS)
    assert dh.container.state.session_config == theirs
    dh.choose(PMON)
    dh.tests.runTest()
    dh.advance(0)
    proposal = dh.container.runs.proposal
    assert proposal is not None, dh.shell.statusMessage
    assert proposal.activity.plan.condition.temperature_c == 85.0


def test_a_session_whose_configuration_wasnt_pinned_at_open_gets_it_from_the_station(dh):
    """Found in review: the configuration was pinned only if the status naming the session had arrived by the time
    the open finished; otherwise it was forgotten for good."""
    dh.open_session()
    config = dh.container.state.session_config
    dh.container.state.set_session_config(1, None)     # what a late status left: nothing pinned
    assert dh.container.state.session_config == config
