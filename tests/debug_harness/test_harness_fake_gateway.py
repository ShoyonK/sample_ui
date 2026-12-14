"""The fake station behaves as HARNESS_API.md says: requires rules, sessions, plans, runs, abort, cleanup."""

from __future__ import annotations

import pytest

from bench_kit.scheduler import ManualScheduler
from debug_harness.core.config_form import default_draft, parse
from debug_harness.core.sequence_doc import condition_table
from debug_harness.gateway.fake import FakeHarnessGateway
from debug_harness.gateway.fake.station import SETUP_MS
from debug_harness.core.instance_check import instance_issues
from debug_harness.models.station import ActivityFinished, ActivityProgress, LogLine
from station_protocol.errors import ErrorCode
from dh_support import PMON, RUN_MS, SESSION_OPEN_MS, SWEEP
from test_sequence import ArrayOfTestSequence, Conditions, EnvPreset, TestGroup, TestInstance, TestSequence

OPT = "T.RxLpwAgcOptimizeTest.01.LPW.0001.0000.0000.0000"


class Station:
    def __init__(self) -> None:
        self.s = ManualScheduler()
        self.fake = FakeHarnessGateway(self.s)
        self.events = []
        self.fake.events.connect(self.events.append)

    def config(self, position=1, **changes):
        layout = self.fake.dut_layout(position, "efr32", "").result
        draft = default_draft(layout)
        draft.update({"output_dir": r"C:\out", "position": position, **changes})
        return parse(draft).config

    def open(self, position=1):
        self.fake.open_session(self.config(position)).result
        self.s.advance(SESSION_OPEN_MS)

    def finished(self):
        return [e for e in self.events if isinstance(e, ActivityFinished)]

    def sequence(self, names, position=1, config=None, groups=None):
        """A sequence as a GUI sends it: `groups` are (name, selected, [instances]); else one group of `names`."""
        groups = groups if groups is not None else ([("G", True, names)] if names else [])
        return ArrayOfTestSequence((TestSequence("t", position, True, tuple(
            TestGroup(group, tuple(TestInstance(group, n, "GpTest", True, "") for n in instances), selected=selected)
            for group, selected, instances in groups),
            Conditions(EnvPreset("c", condition_table(config or self.config(position))), "release")),))

    def resolve(self, names, position=1, config=None, hashes=(), **kw):
        return self.fake.resolve(self.sequence(names, position, config, kw.pop("groups", None)), hashes, position,
                                 config, **kw)

    def run(self, names, position=1, config=None):
        plan = self.resolve(names, position, config).result
        start = self.fake.run if config is None else self.fake.run_once
        start(plan.plan_id).result
        self.s.advance(RUN_MS)
        return self.finished()[-1]


@pytest.fixture
def st():
    return Station()


def error_of(call):
    return call.error


def test_opening_a_session_reports_each_set_up_step_then_opens(st):
    st.fake.open_session(st.config())
    st.s.advance(SESSION_OPEN_MS)
    setup = [e.message for e in st.events if isinstance(e, ActivityProgress) and e.kind == "setup"]
    assert setup[0] == "Checking the configuration" and setup[-1] == "Ready" and len(setup) == 8
    facts = st.fake.facts(1)
    assert facts.session.state == "open" and facts.dut_connected and facts.activity == "idle"
    assert facts.session.connected_by_session and facts.session.powered_by_session


def test_a_session_reuses_a_dut_already_connected_and_leaves_it_connected(st):
    st.fake.connect_dut(1)
    st.open()
    assert not st.fake.facts(1).session.connected_by_session
    st.fake.close_session(1)
    st.s.advance(RUN_MS)
    cleanup = [c.step for c in st.finished()[-1].result.cleanup]
    assert "disconnect_dut" not in cleanup and "power_down" not in cleanup
    assert st.fake.facts(1).dut_connected and st.fake.facts(1).session is None


def test_closing_releases_what_the_session_set_up(st):
    st.open()
    st.fake.close_session(1)
    st.s.advance(RUN_MS)
    assert [c.step for c in st.finished()[-1].result.cleanup] == [
        "save_results", "disconnect_dut", "power_down", "close_results_db"]
    assert not st.fake.facts(1).dut_connected


def test_requires_rules_refuse_with_wrong_state_and_name_what_is_missing(st):
    assert error_of(st.fake.close_session(1)).data == {"missing": ["session"]}
    st.open()
    refused = error_of(st.fake.open_session(st.config()))
    assert refused.code == ErrorCode.WRONG_STATE and refused.data == {"missing": ["no_session"]}
    plan = st.resolve([PMON], 1, st.config()).result
    assert error_of(st.fake.run_once(plan.plan_id)).data == {"missing": ["no_session"]}


def test_nothing_starts_on_a_faulted_position_until_it_recovers(st):
    st.fake.set_fault(1, "tripped")
    assert error_of(st.fake.open_session(st.config())).data == {"missing": ["no_fault"]}
    assert st.fake.recover(1).ok
    assert st.fake.facts(1).fault == ""
    assert error_of(st.fake.recover(1)).data == {"missing": ["fault"]}


def test_a_session_plan_needs_an_open_session(st):
    assert error_of(st.resolve([PMON], 1, None)).data == {"missing": ["session"]}


def test_unknown_instances_and_an_empty_list_make_an_unrunnable_plan(st):
    plan = st.resolve(["T.Nope"], 1, st.config()).result
    assert not plan.runnable and [i.code for i in plan.issues] == ["unknown_instance"]
    assert error_of(st.fake.run_once(plan.plan_id)).code == ErrorCode.INVALID_PARAMS
    assert [i.code for i in st.resolve([], 1, st.config()).result.issues] == ["empty"]


def test_an_unknown_plan_is_not_found(st):
    assert error_of(st.fake.run("plan-404")).code == ErrorCode.NOT_FOUND


def test_a_plan_runs_once_and_asking_again_returns_that_run(st):
    st.open()
    plan = st.resolve([PMON], 1, None).result
    first = st.fake.run(plan.plan_id).result
    assert st.fake.run(plan.plan_id).result == first


def test_a_passing_run_succeeds_with_every_step_passed(st):
    st.open()
    done = st.run([PMON, OPT])
    assert done.ok and done.result.outcome == "succeeded"
    assert [s.status for s in done.result.steps] == ["passed", "passed"]


def test_the_first_failure_stops_the_run_and_cancels_the_rest(st):
    st.fake.script_failure(SWEEP, "too low")
    st.open()
    done = st.run([PMON, SWEEP, OPT])
    assert not done.ok and done.result.outcome == "completed_with_failures"
    assert [s.status for s in done.result.steps] == ["passed", "failed", "cancelled"]
    failure = done.result.steps[1].failure
    assert failure.message == "too low" and failure.exception_type == "AssertionError"
    assert any(isinstance(e, LogLine) and e.stream == "stderr" and "too low" in e.text for e in st.events)


def test_abort_cancels_the_run(st):
    st.open()
    plan = st.resolve([PMON, OPT], 1, None).result
    activity = st.fake.run(plan.plan_id).result
    st.s.advance(100)
    st.fake.abort(activity)
    assert st.fake.facts(1).activity == "aborting"
    st.s.advance(RUN_MS)
    done = st.finished()[-1]
    assert done.result.outcome == "cancelled" and done.error.code == ErrorCode.ABORTED
    assert [s.status for s in done.result.steps] == ["cancelled", "cancelled"]
    assert st.fake.facts(1).activity == "idle"


def test_a_one_shot_run_sets_up_runs_and_cleans_up_without_a_session(st):
    done = st.run([PMON], config=st.config())
    kinds = [e.kind for e in st.events if isinstance(e, ActivityProgress)]
    assert kinds.index("setup") < kinds.index("condition") < kinds.index("step_started") < kinds.index("cleanup")
    assert done.ok and [c.step for c in done.result.cleanup][0] == "save_results"
    assert st.fake.facts(1).session is None and st.fake.facts(1).activity == "idle"


def test_a_real_chamber_soaks_and_returns_to_room_after_a_one_shot_run(st):
    config = st.config(**{"chamber.simulated": False, "chamber.temperature_c": "-20", "chamber.soak_min": "10"})
    plan = st.resolve([PMON], 1, config).result
    assert plan.condition.soak_s == 600 and not plan.condition.simulated
    done = st.run([PMON], config=config)
    assert "chamber_to_room" in [c.step for c in done.result.cleanup]
    message = next(e.message for e in st.events if isinstance(e, ActivityProgress) and e.kind == "condition")
    assert message == "Chamber to -20 °C, soak 10 min"


def test_a_simulated_chamber_has_no_soak(st):
    plan = st.resolve([PMON], 1, st.config(**{"chamber.soak_min": "10"})).result
    assert plan.condition.simulated and plan.condition.soak_s == 0


def test_rails_that_do_not_match_the_dut_config_are_refused(st):
    config = st.config()
    layout = st.fake.dut_layout(1, "efx", "").result
    bad = config.__class__(**{**config.__dict__, "dut_kind": "efx"})
    assert layout.rails and st.fake.check(bad).result[0].code == "bad_rails"
    assert error_of(st.fake.open_session(bad)).code == ErrorCode.INVALID_PARAMS


def test_an_unknown_dut_config_or_kind_is_refused(st):
    assert error_of(st.fake.dut_layout(1, "efr32", "missing.txt")).code == ErrorCode.NOT_FOUND
    assert error_of(st.fake.dut_layout(1, "nope", "")).code == ErrorCode.INVALID_PARAMS


def test_instance_files_report_bad_values_at_their_line(st):
    file = st.fake.read_instance(PMON).result
    saved = st.fake.save_instance(PMON, file.text.replace('value="20"', 'value="1e3"'), file.sha256).result
    assert [(i.line, i.message) for i in saved.issues] == [(7, "DC_meas_AvgNum: '1e3' isn't a whole number")]
    assert st.fake.save_instance(PMON, "<Root>", saved.sha256).result.issues[0].code == "bad_instance"
    assert st.fake.saves == [PMON, PMON]
    assert error_of(st.fake.read_instance("T.Nope")).code == ErrorCode.NOT_FOUND


def test_positions_are_independent(st):
    st.open(1)
    st.fake.open_session(st.config(2))
    st.s.advance(SESSION_OPEN_MS)
    assert st.fake.facts(2).session.state == "open"
    st.fake.close_session(1)
    st.s.advance(RUN_MS)
    assert st.fake.facts(1).session is None and st.fake.facts(2).session.state == "open"


# ---- the second review: the fake keeps to the spec ----------------------------------------------------------------

def test_a_fault_ends_the_running_activity_interrupted_and_nothing_runs_on(st):
    """H-RUN-9: the activity ends with the fault; its timers don't carry on and can't reopen the session."""
    st.open()
    plan = st.resolve([PMON, OPT], 1, None).result
    st.fake.run(plan.plan_id).result
    st.s.advance(100)
    st.fake.set_fault(1, "runner_crashed")
    done = st.finished()[-1]
    assert not done.ok and done.result.outcome == "interrupted" and done.error.message == "runner_crashed"
    assert [s.status for s in done.result.steps] == ["interrupted", "cancelled"]
    count = len(st.events)
    st.s.advance(RUN_MS)
    assert len(st.events) == count and st.fake.facts(1).session is None


def test_a_fault_while_opening_ends_the_opening(st):
    st.fake.open_session(st.config()).result
    st.s.advance(SETUP_MS)
    st.fake.set_fault(1, "tripped")
    st.s.advance(SESSION_OPEN_MS)
    assert not st.finished()[-1].ok and st.fake.facts(1).session is None


def test_only_runs_can_be_cancelled(st):
    activity = st.fake.open_session(st.config()).result
    assert error_of(st.fake.abort(activity)).code == ErrorCode.WRONG_STATE
    st.s.advance(SESSION_OPEN_MS)
    assert st.finished()[-1].ok


def test_a_cancelled_one_shot_run_skips_the_chamber_and_does_not_soak(st):
    """HARNESS_API.md §8: back to room temperature after normal completion only."""
    config = st.config(**{"chamber.simulated": False, "chamber.soak_min": "10"})
    plan = st.resolve([PMON], 1, config).result
    activity = st.fake.run_once(plan.plan_id).result
    st.fake.abort(activity)
    st.s.advance(RUN_MS)
    done = st.finished()[-1]
    assert done.result.outcome == "cancelled"
    assert "chamber_to_room" not in [c.step for c in done.result.cleanup]
    assert not any(isinstance(e, ActivityProgress) and e.kind == "condition" for e in st.events)


def test_a_one_shot_run_powers_down_only_what_it_powered(st):
    done = st.run([PMON], config=st.config(power_up_dut=False))
    assert "power_down" not in [c.step for c in done.result.cleanup]
    st.fake.connect_dut(1)
    done = st.run([PMON], config=st.config())
    assert {"power_down", "disconnect_dut"}.isdisjoint(c.step for c in done.result.cleanup)


def test_a_session_plan_belongs_to_its_session(st):
    st.open()
    plan = st.resolve([PMON], 1, None).result
    st.fake.close_session(1).result
    st.s.advance(RUN_MS)
    st.open()
    error = error_of(st.fake.run(plan.plan_id))
    assert error.code == ErrorCode.WRONG_STATE and error.data == {"session_id": plan.session_id}


def test_a_plan_of_the_other_kind_is_invalid_not_missing(st):
    plan = st.resolve([PMON], 1, st.config()).result
    assert error_of(st.fake.run(plan.plan_id)).code == ErrorCode.INVALID_PARAMS


def test_a_one_shot_config_for_another_position_is_refused(st):
    assert error_of(st.resolve([PMON], 2, st.config(position=1))).code == ErrorCode.INVALID_PARAMS


def test_resolve_checks_the_instance_files(st):
    st.open()
    file = st.fake.read_instance(PMON).result
    st.fake.edit_on_disk(PMON, file.text.replace('value="20"', 'value="x"'))
    plan = st.resolve([PMON], 1, None).result
    assert not plan.runnable and plan.issues[0].code == "bad_instance"


def test_a_save_over_a_file_that_changed_on_disk_is_refused_with_its_hash(st):
    file = st.fake.read_instance(PMON).result
    st.fake.edit_on_disk(PMON, file.text + "\n")
    error = error_of(st.fake.save_instance(PMON, file.text.replace("20", "21"), file.sha256))
    assert error.code == ErrorCode.WRONG_STATE and error.data["missing"] == ["unchanged_file"]
    assert error.data["sha256"] == st.fake.read_instance(PMON).result.sha256 != file.sha256


@pytest.mark.parametrize("prop, message", [
    ("<prop name='Limit' value='NaN' type='System.Double' />", "Limit: 'NaN' isn't a number"),
    ('<prop\n  value="inf" type="System.Double" name="Limit" />', "Limit: 'inf' isn't a number"),
    ("<prop type='System.Int32' name='N' value='1.5' />", "N: '1.5' isn't a whole number"),
])
def test_instance_values_are_checked_by_the_library_at_their_start_line(prop, message):
    text = f"<Root>\n<TESTS>\n<TEST test_name='T.X.01' test_class='X'>\n<S>\n{prop}\n</S>\n</TEST>\n</TESTS>\n</Root>"
    issues = [i for i in instance_issues("T.X.01", text) if i.severity == "error"]
    assert [(i.line, i.message, i.code) for i in issues] == [(5, message, "bad_instance")]


def test_a_fault_in_a_later_step_interrupts_that_step(st):
    st.open()
    plan = st.resolve([PMON, OPT], 1, None).result
    st.fake.run(plan.plan_id).result
    while not any(isinstance(e, ActivityProgress) and e.kind == "step_finished" for e in st.events):
        st.s.advance(10)             # the second step starts as the first finishes
    st.fake.set_fault(1, "runner_crashed")
    assert [s.status for s in st.finished()[-1].result.steps] == ["passed", "interrupted"]


def test_a_one_shot_run_connects_the_dut_while_it_runs_and_its_cleanup_disconnects_it(st):
    plan = st.resolve([PMON], 1, st.config()).result
    st.fake.run_once(plan.plan_id).result
    st.s.advance(SESSION_OPEN_MS)
    assert st.fake.facts(1).dut_connected
    st.s.advance(RUN_MS * 2)
    assert st.finished()[-1].result.outcome == "succeeded" and not st.fake.facts(1).dut_connected


def test_a_run_stopped_before_its_first_step_has_imported_nothing(st):
    plan = st.resolve([PMON], 1, st.config()).result
    activity = st.fake.run_once(plan.plan_id).result
    st.fake.abort(activity)
    st.s.advance(RUN_MS)
    assert st.fake.modules(activity).result == ()


def test_the_station_decides_what_runs_from_the_sequence(st):
    st.open()
    plan = st.resolve([], groups=[("On", True, [PMON, SWEEP]), ("Off", False, [OPT])]).result
    assert [s.instance for s in plan.steps] == [PMON, SWEEP]          # a group that isn't selected doesn't run


def test_an_instance_file_changed_since_the_gui_read_it_is_refused(st):
    from debug_harness.models.tests import InstanceHash
    st.open()
    file = st.fake.read_instance(PMON).result
    st.fake.edit_on_disk(PMON, file.text + "\n")
    plan = st.resolve([PMON], hashes=[InstanceHash(PMON, file.sha256)]).result
    assert not plan.runnable and [i.code for i in plan.issues] == ["hash_mismatch"]
    assert st.resolve([PMON], hashes=[InstanceHash(PMON, st.fake.read_instance(PMON).result.sha256)]).result.runnable


def test_each_session_has_its_own_id_and_its_plans_carry_it(st):
    st.fake.open_session(st.config())
    opening = st.fake.status().result[0].session
    assert opening.state == "opening" and opening.session_id
    st.s.advance(SESSION_OPEN_MS)
    first = st.fake.status().result[0].session.session_id
    assert first == opening.session_id
    assert st.resolve([PMON]).result.session_id == first
    st.fake.close_session(1).result
    st.s.advance(RUN_MS)
    st.open()
    assert st.fake.status().result[0].session.session_id not in ("", first)


def test_the_order_is_the_wire_name(st):
    plan = st.resolve([PMON], 1, st.config(), order="minimize_states_ascending").result
    assert plan.runnable and plan.order == "minimize_states_ascending"
