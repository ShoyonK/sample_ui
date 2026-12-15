"""The slice through its ViewModels, against the fake: configure, open a session, run, read the result."""

from __future__ import annotations

from dataclasses import replace

from bench_kit.call import Call
from debug_harness.domains.shell.connection import RETRY_MAX_MS, RETRY_MS
from debug_harness.domains.tests.service import ANSWER_TIMEOUT_MS, CHECK_PAUSE_MS
from station_protocol.errors import ApiError, ErrorCode
from dh_support import PMON, RUN_MS, SESSION_OPEN_MS, SWEEP, DebugHarness
from debug_harness.gateway.fake.station import STEP_MS


# ---- shell -----------------------------------------------------------------------------------------------------

def test_a_new_harness_is_unconfigured_and_says_why_it_cannot_open(dh):
    assert dh.shell.stateText == "Unconfigured" and dh.shell.stateLevel == "warn"
    assert not dh.shell.canOpenSession and dh.shell.openSessionWhy == "Fix the configuration on Setup first"
    assert dh.shell.stationText == "LAB-FAKE-01 · release 2.4.1 · protocol 3"


def test_a_valid_configuration_makes_it_ready(dh):
    dh.configure()
    assert dh.shell.stateText == "Ready" and dh.shell.canOpenSession


def test_opening_a_session_goes_initializing_then_initialized_in_the_run_bar(dh):
    dh.configure()
    dh.shell.openSession()
    assert dh.shell.page == "setup" and dh.run.pillText == "Opening"
    dh.advance(200)
    assert dh.shell.stateText == "Initializing" and dh.run.running
    dh.advance(SESSION_OPEN_MS)
    assert dh.shell.stateText == "Initialized" and dh.shell.sessionOpen
    assert dh.run.outcomeText == "Session open" and dh.run.phases.count == 8
    assert not dh.shell.canOpenSession and dh.shell.canCloseSession


def test_closing_the_session_returns_to_ready(dh):
    dh.open_session()
    dh.shell.closeSession()
    dh.advance(200)
    assert dh.shell.stateText == "Shutting down"
    dh.advance(RUN_MS)
    assert dh.shell.stateText == "Ready" and not dh.shell.sessionOpen
    assert dh.run.outcomeText == "Session closed"


def test_a_fault_shows_failed_and_recover_clears_it(dh):
    dh.configure()
    dh.fake.set_fault(1, "tripped")
    assert dh.shell.stateText == "Failed" and dh.shell.showRecover and dh.shell.canRecover
    assert "recover it first" in dh.shell.openSessionWhy
    dh.shell.recover()       # H-RUN-11: asks first, saying the bench state is unknown
    assert dh.shell.confirmKind == "recover" and "bench state is unknown" in dh.shell.confirmText
    # it names what it acts on (section 9.3)
    assert dh.shell.confirmTitle == "Recover position 1 on LAB-FAKE-01?" and "the EFR32 DUT" in dh.shell.confirmText
    assert dh.shell.stateText == "Failed"
    dh.shell.confirm()
    assert dh.shell.confirmKind == ""
    assert dh.shell.stateText == "Ready" and not dh.shell.showRecover
    assert dh.shell.statusMessage == "Recovered: open a session to continue"


def test_navigation_ignores_unknown_pages(dh):
    dh.shell.navigate("tests")
    dh.shell.navigate("nowhere")
    assert dh.shell.page == "tests"


def test_zoom_steps_within_limits_and_dark_mode_toggles(dh):
    for _ in range(10):
        dh.shell.zoomIn()
    assert dh.shell.zoomText == "150%" and not dh.shell.canZoomIn
    dh.shell.resetZoom()
    dh.shell.zoomOut()
    assert dh.shell.zoomText == "90%"
    dh.shell.toggleDarkMode()
    assert dh.shell.darkMode


# ---- setup -----------------------------------------------------------------------------------------------------

def test_setup_shows_values_as_typed_with_the_problem_under_the_field(dh):
    dh.configure()
    dh.setup.setText("chamber.temperature_c", "hot")
    assert dh.setup.values["chamber.temperature_c"] == "hot"
    assert dh.setup.errors == {"chamber.temperature_c": "Enter a number"} and dh.setup.problemCount == 1
    assert dh.shell.stateText == "Unconfigured"


def test_the_rails_come_from_the_dut_config_and_follow_the_kind(dh):
    assert [r["name"] for r in dh.setup.rails.items] == ["VDD_IO", "VDD_DIG", "VDD_RF", "VDD_PA"]
    assert "EFR32" in dh.setup.dutConfigSource
    dh.setup.setRailVoltage(3, "3.3")
    dh.setup.setChoice("dut_kind", "efx")
    rails = {r["name"]: r["voltage"] for r in dh.setup.rails.items}
    assert len(rails) == 7 and rails["VDD_PA"] == "3.3"


def test_a_rail_problem_shows_on_its_row(dh):
    dh.configure()
    dh.setup.setRailVoltage(0, "4.2")
    row = dh.setup.rails.get(0)
    assert row["voltageError"] == "Above this rail's limit (3.8 V)" and row["currentError"] == ""
    dh.setup.setRailEnabled(0, False)
    assert dh.setup.rails.get(0)["enabled"] is False


def test_a_dut_config_the_station_cannot_find_is_a_problem(dh):
    dh.configure()
    dh.setup.setText("dut_config", "missing.txt")
    assert dh.setup.errors["dut_config"] == "no DUT config missing.txt"
    assert not dh.shell.canOpenSession


def test_changing_the_position_moves_the_window_to_it(dh):
    dh.setup.setChoice("position", "3")
    assert dh.shell.benchText == "LAB-FAKE-01 · Pos 3 · EFR32"
    dh.setup.setChoice("position", "9")
    assert dh.shell.benchText == "LAB-FAKE-01 · Pos 3 · EFR32"


def test_profiles_save_and_load_the_whole_draft(dh):
    dh.configure()
    dh.setup.setText("chamber.temperature_c", "-20")
    dh.setup.setText("station_config", r"C:\bench\cold_station.json")
    dh.setup.openProfiles("save")
    dh.setup.saveProfile("cold")
    assert dh.setup.profileMode == "" and dh.shell.statusMessage == "Profile cold saved"
    dh.setup.setText("chamber.temperature_c", "85")
    dh.setup.openProfiles("load")
    assert dh.setup.profileNames == ["cold"]
    dh.setup.loadProfile("cold")
    assert dh.setup.values["chamber.temperature_c"] == "-20" and dh.setup.profileMode == ""
    assert dh.setup.values["station_config"] == r"C:\bench\cold_station.json"


def test_a_bad_profile_name_keeps_the_dialog_open_with_the_reason(dh):
    dh.setup.openProfiles("save")
    dh.setup.saveProfile("a/b")
    assert dh.setup.profileMode == "save" and "letters, digits" in dh.setup.profileError
    dh.setup.closeProfiles()
    assert dh.setup.profileMode == "" and dh.setup.profileError == ""


# ---- tests page ------------------------------------------------------------------------------------------------

def test_the_tree_starts_closed_and_collapse_all_closes_it_again(dh):
    assert [r["label"] for r in dh.tests.tree.items] == ["gp_test_suite", "rx_block_test_suite", "tx_test_suite"]
    dh.tests.toggle("rx_block_test_suite")
    dh.tests.toggle("rx_block_test_suite/lpw")
    assert dh.tests.tree.count == 8
    dh.tests.collapseAll()
    assert dh.tests.tree.count == 3


def test_choosing_an_instance_shows_its_xml(dh):
    assert not dh.tests.hasCurrent
    dh.choose(PMON)
    assert dh.tests.currentName == PMON and "GpPmonTest · DUT LPW" in dh.tests.currentMeta
    assert 'name="DC_meas_AvgNum"' in dh.tests.text and not dh.tests.edited


def test_run_test_needs_a_session_and_run_once_does_not(dh):
    dh.configure()
    dh.choose(PMON)
    assert not dh.tests.canRunTest and dh.tests.runTestWhy == "Needs an open session"
    assert dh.tests.canRunOnce
    assert dh.tests.conditionText == "At 25 °C (simulated chamber), from Setup"


def test_the_run_buttons_need_an_instance(dh):
    dh.open_session()
    assert not dh.tests.canRunTest and dh.tests.runTestWhy == "Choose an instance"


def test_edits_are_saved_before_the_run(dh):
    dh.open_session()
    dh.choose(PMON)
    edited = dh.tests.text.replace('value="20"', 'value="50"')
    dh.tests.editText(edited)
    assert dh.tests.edited
    dh.tests.runTest()
    dh.run.start()
    assert dh.fake.saves == [PMON] and dh.fake.instance_text(PMON) == edited and not dh.tests.edited
    dh.advance(RUN_MS)
    assert dh.run.outcomeText == "Passed"


def test_typing_is_checked_once_it_pauses_and_problems_show_at_their_line(dh):
    dh.choose(PMON)
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="1e3"'))
    assert dh.tests.problemText == ""                       # not while typing
    dh.advance(CHECK_PAUSE_MS)
    assert dh.tests.problemText == "1 problem" and dh.tests.problemTone == "danger"
    assert dh.tests.problems.get(0) == {"line": 7, "message": "DC_meas_AvgNum: '1e3' isn't a whole number",
                                        "severity": "error"}
    assert dh.tests.errorLines == [7] and dh.tests.warningLines == []
    dh.tests.editText(dh.tests.text.replace('value="1e3"', 'value="30"'))
    dh.advance(CHECK_PAUSE_MS)
    assert dh.tests.problemText == "" and dh.tests.errorLines == []


def test_a_file_with_errors_is_neither_saved_nor_run_and_keeps_its_edits(dh):
    dh.open_session()
    dh.choose(PMON)
    edited = dh.tests.text.replace('value="20"', 'value="1e3"')
    dh.tests.editText(edited)
    dh.tests.runTest()                                      # straight away: checked before saving
    assert dh.tests.problemText == "1 problem"
    assert dh.shell.statusMessage == f"{PMON} has problems: fix them first"
    assert dh.fake.saves == [] and dh.tests.text == edited and dh.tests.edited
    assert dh.run.title == "Opening the session"     # still the last activity: no run started


def test_warnings_show_but_dont_stop_a_run(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.editText(dh.tests.text.replace("<RADIO>", "<RADIO_EXTRA>").replace("</RADIO>", "</RADIO_EXTRA>"))
    dh.advance(CHECK_PAUSE_MS)
    assert dh.tests.problemText == "1 problem" and dh.tests.problemTone == "warn"
    assert dh.tests.warningLines == [10] and dh.tests.problems.get(0)["severity"] == "warning"
    dh.tests.runTest()
    assert dh.fake.saves == [PMON] and dh.run.planShown


def test_coming_back_to_unsaved_edits_shows_their_problems(dh):
    dh.choose(PMON)
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="1e3"'))
    dh.choose(SWEEP)
    assert dh.tests.problemText == ""
    dh.choose(PMON)
    assert dh.tests.problemText == "1 problem" and dh.tests.errorLines == [7]


def test_revert_goes_back_to_the_saved_file(dh):
    dh.choose(PMON)
    saved = dh.tests.text
    dh.tests.editText("junk")
    dh.tests.revert()
    assert dh.tests.text == saved and not dh.tests.edited


# ---- run page --------------------------------------------------------------------------------------------------

def test_a_run_shows_each_step_moving_to_its_result(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    dh.run.start()
    assert dh.shell.stateText == "Running" and dh.run.canAbort
    assert dh.run.conditionText == "25 °C, simulated chamber"
    assert [s["status"] for s in dh.run.steps.items] == ["running"]
    dh.advance(STEP_MS)
    step = dh.run.steps.get(0)
    assert step["statusText"] == "Passed" and step["tone"] == "ok" and step["duration"] == "1.0 s"
    assert dh.run.outcomeText == "Passed" and dh.run.outcomeLevel == "ok"
    assert dh.run.summaryText == "1 passed · 0 failed · 0 cancelled" and dh.run.logPath.endswith(".log")
    assert dh.shell.stateText == "Initialized"


def test_a_failed_step_shows_its_failure(dh):
    dh.fake.script_failure(SWEEP, "gain too low")
    dh.open_session()
    dh.choose(SWEEP)
    dh.tests.runTest()
    dh.run.start()
    dh.advance(RUN_MS)
    step = dh.run.steps.get(0)
    assert step["statusText"] == "Failed" and step["tone"] == "danger"
    assert step["failure"] == "AssertionError: gain too low (measure, run.log:1183)"
    assert dh.run.outcomeText == "Finished with failures" and dh.run.outcomeLevel == "danger"


def test_cancel_stops_the_run(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    dh.run.start()
    dh.run.abort()
    assert dh.shell.stateText == "Cancelling" and not dh.run.canAbort and dh.run.abortWhy == "Cancelling…"
    dh.advance(RUN_MS)
    assert dh.run.outcomeText == "Cancelled" and dh.run.steps.get(0)["statusText"] == "Cancelled"


def test_run_once_sets_up_runs_and_cleans_up(dh):
    dh.configure()
    dh.choose(PMON)
    dh.tests.runOnce()
    dh.run.start()
    assert dh.run.title == "Run once of GpPmonTest"
    dh.advance(RUN_MS)
    phases = [p["kind"] for p in dh.run.phases.items]
    assert phases[0] == "setup" and "condition" in phases and phases[-1] == "cleanup"
    assert dh.run.outcomeText == "Passed" and dh.shell.stateText == "Ready"


def test_the_run_page_is_empty_before_anything_runs(dh):
    assert not dh.run.hasActivity and dh.run.steps.count == 0


# ---- console ---------------------------------------------------------------------------------------------------


def test_the_console_starts_closed_and_toggles(dh):
    assert dh.console.open is False
    dh.console.toggle()
    assert dh.console.open is True
    dh.console.toggle()
    assert dh.console.open is False

def test_the_console_shows_harness_and_test_output_with_levels(dh):
    dh.fake.script_failure(SWEEP, "gain too low")
    dh.open_session()
    dh.choose(SWEEP)
    dh.tests.runTest()
    dh.run.start()
    dh.advance(RUN_MS)
    lines = [(l["level"], l["text"]) for l in dh.console.model.items]
    assert ("info", "Ready") in lines and ("error", "AssertionError: gain too low") in lines
    dh.console.clear()
    assert dh.console.model.count == 0


def test_the_console_is_bounded_and_says_how_much_it_dropped(qapp, tmp_path):
    h = DebugHarness(tmp_path)
    log = h.container.console_log
    log._max = 3
    for i in range(5):
        log.write("info", str(i))
    assert [l["text"] for l in h.console.model.items] == ["2", "3", "4"]
    assert h.console.droppedText == "2 older lines dropped"


# ---- review fixes ----------------------------------------------------------------------------------------------

def test_choosing_another_instance_while_saving_still_runs_the_one_asked_for(dh):
    """The station answers a save later: the run is for the instance clicked, and the editor now showing another
    instance keeps that instance's state."""
    dh.open_session()
    dh.choose(PMON)
    pending = []
    real_save = dh.fake.save_instance

    def slow_save(name, text, base):
        call = Call()
        pending.append(lambda: real_save(name, text, base).then(call.resolve, call.reject))
        return call

    dh.fake.save_instance = slow_save
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="50"'))
    dh.tests.runTest()
    dh.choose(SWEEP)
    sweep_text = dh.tests.text
    pending.pop()()
    dh.run.start()
    dh.advance(RUN_MS)
    assert dh.run.title == "Run of GpPmonTest" and dh.run.steps.get(0)["instance"] == PMON
    assert dh.tests.currentName == SWEEP and dh.tests.text == sweep_text and not dh.tests.edited
    assert dh.tests.problemText == ""


def test_the_position_is_locked_while_a_session_is_open(dh):
    dh.open_session()
    assert dh.setup.positionLocked == "Close the session on position 1 first"
    dh.setup.setChoice("position", "2")
    assert dh.shell.benchText == "LAB-FAKE-01 · Pos 1 · EFR32" and dh.setup.values["position"] == "1"
    assert dh.shell.statusMessage == "Close the session on position 1 first"
    dh.shell.closeSession()
    dh.advance(RUN_MS)
    assert dh.setup.positionLocked == ""
    dh.setup.setChoice("position", "2")
    assert dh.shell.benchText == "LAB-FAKE-01 · Pos 2 · EFR32"


def test_the_position_is_locked_during_a_one_shot_run(dh):
    dh.configure()
    dh.choose(PMON)
    dh.tests.runOnce()
    dh.run.start()
    assert dh.setup.positionLocked == "Wait until the activity on position 1 ends"
    dh.advance(RUN_MS)
    assert dh.setup.positionLocked == ""


def test_a_profile_for_another_position_does_not_load_during_a_session(dh):
    dh.configure()
    dh.setup.setChoice("position", "2")
    dh.setup.saveProfile("pos2")
    dh.setup.setChoice("position", "1")
    dh.open_session()
    dh.setup.openProfiles("load")
    dh.setup.loadProfile("pos2")
    assert dh.setup.profileMode == "load"
    assert dh.setup.profileError == "Profile pos2 is for position 2: close the session on position 1 first"
    assert dh.shell.benchText == "LAB-FAKE-01 · Pos 1 · EFR32"


def test_a_profile_file_that_does_not_fit_is_refused_with_the_reason(dh):
    (dh.home / "profiles").mkdir()
    (dh.home / "profiles" / "bad.json").write_text('{"schema": 1, "draft": {"position": "x"}}')
    dh.setup.openProfiles("load")
    dh.setup.loadProfile("bad")
    assert dh.setup.profileError == "Profile bad can't be used: position isn't one of 1 to 4"


def test_nothing_starts_until_the_dut_config_for_the_choice_has_arrived(dh):
    dh.configure()
    pending = []
    real_layout = dh.fake.dut_layout

    def slow_layout(*args):
        call = Call()
        pending.append(lambda: real_layout(*args).then(call.resolve, call.reject))
        return call

    dh.fake.dut_layout = slow_layout
    dh.setup.setChoice("dut_kind", "efx")
    assert dh.setup.errors == {"dut_config": "Loading the DUT config…"}
    assert not dh.shell.canOpenSession and len(dh.setup.rails.items) == 4
    pending.pop()()
    assert dh.setup.errors == {} and dh.shell.canOpenSession and len(dh.setup.rails.items) == 7


def test_an_older_layout_reply_does_not_unlock_the_config(dh):
    dh.configure()
    pending = []
    real_layout = dh.fake.dut_layout

    def slow_layout(*args):
        call = Call()
        pending.append(lambda: real_layout(*args).then(call.resolve, call.reject))
        return call

    dh.fake.dut_layout = slow_layout
    dh.setup.setChoice("dut_kind", "efx")
    dh.setup.setChoice("dut_kind", "efr32")
    pending.pop(0)()            # the efx reply, now stale
    assert not dh.shell.canOpenSession
    pending.pop(0)()
    assert dh.shell.canOpenSession and len(dh.setup.rails.items) == 4


def test_clearing_the_console_forgets_the_dropped_lines(dh):
    log = dh.container.console_log
    log.dropped = 37
    log.changed.emit()
    assert dh.console.droppedText != ""
    log.clear()
    assert log.dropped == 0 and dh.console.droppedText == ""


def test_a_run_that_gets_no_answer_is_given_up_and_can_be_tried_again(dh):
    dh.open_session()
    dh.choose(PMON)
    pending = []
    real_save = dh.fake.save_instance

    def lost_save(name, text, base):
        call = Call()
        pending.append(lambda: real_save(name, text, base).then(call.resolve, call.reject))
        return call

    dh.fake.save_instance = lost_save
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="50"'))
    dh.tests.runTest()
    assert not dh.tests.canRunTest
    dh.advance(ANSWER_TIMEOUT_MS)
    assert dh.tests.canRunTest and dh.shell.statusMessage == "The station didn't answer: try again"
    pending.pop()()                     # the late answer is ignored: nothing runs
    dh.advance(RUN_MS)
    assert dh.run.steps.count == 0 and dh.tests.edited
    dh.fake.save_instance = real_save
    dh.tests.runTest()      # the late save did land: the file already holds these edits
    assert dh.shell.statusMessage == f"{PMON} was already saved: run it again" and not dh.tests.edited
    dh.tests.runTest()
    dh.run.start()
    dh.advance(RUN_MS)
    assert dh.run.steps.get(0)["instance"] == PMON


def test_a_station_that_is_down_at_start_is_tried_again_until_it_answers(qapp, tmp_path):
    h = DebugHarness(tmp_path, start=False)
    real_hello, tries = h.fake.hello, []

    def down():
        tries.append(h.scheduler.now_ms)
        return Call.failed(ApiError(ErrorCode.INTERNAL, "No route to the station"))

    h.fake.hello = down
    h.container.start()
    assert h.shell.statusMessage == "Can't reach the station: No route to the station. Trying again in 1 s"
    assert h.shell.stationText == "Not connected" and h.tests.tree.count == 0
    h.advance(RETRY_MAX_MS * 3)
    gaps = [b - a for a, b in zip(tries, tries[1:])]
    assert gaps[:3] == [RETRY_MS, RETRY_MS * 2, RETRY_MS * 4] and max(gaps) == RETRY_MAX_MS
    h.fake.hello = real_hello
    h.advance(RETRY_MAX_MS)
    assert h.shell.stationText != "Not connected" and h.tests.tree.count > 0 and len(h.setup.rails.items) == 4
    count = len(tries)
    h.advance(RETRY_MAX_MS * 3)
    assert len(tries) == count       # no more tries once it answered


def test_the_top_bar_names_the_session_dut_not_the_one_being_edited(dh):
    dh.open_session()
    assert dh.shell.benchText == "LAB-FAKE-01 · Pos 1 · EFR32"
    dh.setup.setChoice("dut_kind", "efx")     # Setup is edited for next time; the session keeps its DUT
    assert dh.shell.benchText == "LAB-FAKE-01 · Pos 1 · EFR32"
    dh.shell.closeSession()
    dh.advance(SESSION_OPEN_MS)
    assert dh.shell.benchText == "LAB-FAKE-01 · Pos 1 · EFX"


def _hold_saves(dh):
    """Saves answer only when the returned list's functions are called."""
    pending = []
    real_save = dh.fake.save_instance

    def slow_save(name, text, base):
        call = Call()
        pending.append(lambda: real_save(name, text, base).then(call.resolve, call.reject))
        return call

    dh.fake.save_instance = slow_save
    return pending


def test_a_windows_file_opens_unedited_and_is_saved_with_its_own_line_endings(dh):
    dh.fake.edit_on_disk(PMON, dh.fake.instance_text(PMON).replace("\n", "\r\n"))
    dh.open_session()
    dh.choose(PMON)
    assert not dh.tests.edited and "\r" not in dh.tests.text
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="50"'))
    dh.tests.runTest()
    saved = dh.fake.instance_text(PMON)
    assert 'value="50"' in saved and saved.count("\r\n") == saved.count("\n") and not dh.tests.edited


def test_edits_made_while_a_save_is_on_its_way_keep_their_own_problems(dh):
    dh.open_session()
    dh.choose(PMON)
    pending = _hold_saves(dh)
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="50"'))
    dh.tests.runTest()
    dh.tests.editText(dh.tests.text.replace('value="50"', 'value="5x"'))
    dh.advance(CHECK_PAUSE_MS)
    assert dh.tests.problemText == "1 problem"
    pending.pop()()
    assert dh.tests.problemText == "1 problem" and dh.tests.edited


def test_edits_left_while_a_save_is_on_its_way_are_kept(dh):
    dh.open_session()
    dh.choose(PMON)
    pending = _hold_saves(dh)
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="50"'))
    dh.tests.runTest()
    newer = dh.tests.text.replace('value="50"', 'value="60"')
    dh.tests.editText(newer)
    dh.choose(SWEEP)
    pending.pop()()
    dh.choose(PMON)
    assert dh.tests.text == newer and dh.tests.edited
    dh.tests.runTest()
    pending.pop()()
    assert 'value="60"' in dh.fake.instance_text(PMON)      # based on the save that landed: no false conflict


def test_a_plan_notices_edits_after_the_tests_are_listed_again(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.tests.runTest()
    dh.fake._summaries = {k: replace(v) for k, v in dh.fake._summaries.items()}   # as a real station sends anew
    dh.tests.reload()                     # the instance list again: new summaries for the same instances
    dh.choose(SWEEP)
    dh.choose(PMON)
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="70"'))
    assert not dh.run.canStart and dh.run.startWhy.endswith("changed since this plan was made: run it again from Tests")
