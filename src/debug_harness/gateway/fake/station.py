"""FakeHarnessGateway: the harness API in memory, behaving as HARNESS_API.md describes.

It enforces the same requires tags the service will (session, no_session, idle, no_fault), runs sessions and runs
as activities on its scheduler (set-up steps, the condition, each step, cleanup, each a progress event), stops on
the first failure, honours abort, and reports the outcomes the spec lists. Results are scripted: every step passes
unless script_failure() names its instance. Tests drive time with a ManualScheduler.
"""

from __future__ import annotations

import itertools
import time
from dataclasses import replace
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from bench_kit.call import Call
from bench_kit.observable import Event
from bench_kit.scheduler import Scheduler
from debug_harness.core.instance_check import instance_issues
from debug_harness.gateway.fake.workspace import ROOT, demo_instances, sha256
from debug_harness.models.config import DutLayout, HarnessConfig, RailLayout
from debug_harness.models.station import (ABORTING, EXECUTING, IDLE, OPEN, ActivityFinished, ActivityProgress,
                                          LogLine, PositionFacts, SessionFacts, StationInfo, StatusChanged)
from debug_harness.models.tests import (CANCELLED, FAILED, INTERRUPTED, PASSED, RUN_CANCELLED, RUN_INTERRUPTED,
                                        SUCCEEDED, UNCHANGED_FILE,
                                        COMPLETED_WITH_FAILURES, CleanupStep, Condition, Failure, InstanceFile, Issue,
                                        Plan, RailValue,
                                        RunResult, Step, StepResult, Workspace)
from station_protocol.errors import ApiError, ErrorCode

STATION = "LAB-FAKE-01"
SETUP_MS = 150           # each set-up and cleanup step
STEP_MS = 1000           # each test step
CHAMBER_MS = 800         # a real chamber reaching a new temperature
SOAK_MS_PER_MIN = 100    # soak, scaled down so a demo doesn't wait minutes

SETUP_STEPS = ("Checking the configuration", "Starting the results database streamer",
               "Checking instrument roles", "Resolving config files and the position",
               "Powering and connecting the DUT", "Opening the framework session",
               "Applying rails and hardware settings", "Ready")

LAYOUTS: Dict[str, Tuple[RailLayout, ...]] = {
    "efr32": (RailLayout("VDD_IO", "V0", 3.8), RailLayout("VDD_DIG", "V1", 3.8), RailLayout("VDD_RF", "V4", 3.8),
              RailLayout("VDD_PA", "V5", 3.8)),
    "efx": (RailLayout("VDD_DIG", "V1", 3.8), RailLayout("VDD_FLASH", "V6", 3.8), RailLayout("VDD_IO", "V0", 3.8),
            RailLayout("VDD_ANA", "V2", 3.8), RailLayout("VDD_DEC", "V3", 3.8), RailLayout("VDD_RF", "V4", 3.8),
            RailLayout("VDD_PA", "V5", 3.8)),
}
DUT_CONFIG_POSITIONS = 4


def _missing(tag: str) -> ApiError:
    return ApiError(ErrorCode.WRONG_STATE, f"needs {tag}", {"missing": [tag]})


class _Run:
    """One activity in flight: a session opening or closing, a run, or a one-shot run."""

    def __init__(self, activity_id: str, kind: str, position: int, plan: Optional[Plan]) -> None:
        self.activity_id = activity_id
        self.kind = kind
        self.position = position
        self.plan = plan
        self.results: List[StepResult] = []
        self.cleanup: List[CleanupStep] = []
        self.aborted = False
        self.bench: Optional[SessionFacts] = None   # a one-shot run: what it powered and connected, for cleanup


class FakeHarnessGateway:
    """Implements HarnessGateway (gateway/port.py) in memory."""

    def __init__(self, scheduler: Scheduler, clock: Callable[[], float] = time.time) -> None:
        self.events = Event()
        self._scheduler = scheduler
        self._clock = clock
        self._ids = itertools.count(1)
        self._facts: Dict[int, PositionFacts] = {p: PositionFacts(p) for p in range(1, 5)}
        self._configs: Dict[int, HarnessConfig] = {}
        summaries, texts = demo_instances()
        self._summaries = {s.name: s for s in summaries}
        self._texts = texts
        self._plans: Dict[str, Plan] = {}
        self._plan_configs: Dict[str, HarnessConfig] = {}
        self._sessions: Dict[int, int] = {}            # position -> its open session's number
        self._plan_sessions: Dict[str, int] = {}       # session plan id -> the session it was resolved in
        self._session_numbers = itertools.count(1)
        self._started: Dict[str, str] = {}             # plan id -> the activity that ran it
        self._runs: Dict[str, _Run] = {}
        self._failures: Dict[str, Failure] = {}
        self.workspace_ok = True
        self.saves: List[str] = []                     # instance files written, oldest first

    # ---- scripting (tests and the demo) ------------------------------------------------------------------

    def script_failure(self, instance: str, message: str = "Measured value outside its limits") -> None:
        """Makes every step of this instance fail, with this message."""
        self._failures[instance] = Failure("measure", "AssertionError", message, "run.log:1183")

    def set_fault(self, position: int, cause: str) -> None:
        """The position faults (H-RUN-9): its activity ends, interrupted, and its session with it."""
        for run in [r for r in self._runs.values() if r.position == position]:
            self._runs.pop(run.activity_id)        # its timers find it gone and stop
            result = None
            if run.plan is not None:
                done = {r.step_id for r in run.results}
                steps = tuple(run.results) + tuple(StepResult(s.step_id, INTERRUPTED if i == len(done) else CANCELLED)
                                                   for i, s in enumerate(
                                                       s for s in run.plan.steps if s.step_id not in done))
                result = RunResult(run.plan.plan_id, RUN_INTERRUPTED, steps, tuple(run.cleanup))
            self.events.emit(ActivityFinished(run.activity_id, False, result,
                                              ApiError(ErrorCode.HARDWARE_ERROR, cause)))
        self._set(position, fault=cause, session=None, activity=IDLE, activity_id="", activity_kind="")
        self._configs.pop(position, None)
        self._sessions.pop(position, None)

    def connect_dut(self, position: int) -> None:
        """A DUT already connected before the session (by SiBench, say): the session reuses it."""
        self._set(position, dut_connected=True)

    def facts(self, position: int) -> PositionFacts:
        return self._facts[position]

    def instance_text(self, name: str) -> str:
        return self._texts[name]

    # ---- system ------------------------------------------------------------------------------------------

    def hello(self) -> Call[StationInfo]:
        return Call.succeeded(StationInfo(STATION, "2.4.1", 3))

    def status(self) -> Call[Tuple[PositionFacts, ...]]:
        return Call.succeeded(tuple(self._facts.values()))

    def recover(self, position: int) -> Call[None]:
        if not self._facts[position].fault:
            return Call.failed(_missing("fault"))
        self._set(position, fault="", dut_connected=False)
        return Call.succeeded(None)

    # ---- workspace ---------------------------------------------------------------------------------------

    def list_tests(self) -> Call[Workspace]:
        issues = () if self.workspace_ok else (Issue("workspace", "missing_folder", "No tests folder under the root"),)
        return Call.succeeded(Workspace(ROOT, self.workspace_ok, tuple(self._summaries.values()), issues))

    def read_instance(self, name: str) -> Call[InstanceFile]:
        if name not in self._texts:
            return Call.failed(ApiError(ErrorCode.NOT_FOUND, f"no instance {name}"))
        text = self._texts[name]
        return Call.succeeded(InstanceFile(name, text, instance_issues(name, text), sha256(text)))

    def save_instance(self, name: str, text: str, base_sha256: str) -> Call[InstanceFile]:
        if name not in self._texts:
            return Call.failed(ApiError(ErrorCode.NOT_FOUND, f"no instance {name}"))
        on_disk = sha256(self._texts[name])
        if base_sha256 != on_disk:
            return Call.failed(ApiError(ErrorCode.WRONG_STATE, f"{name} changed on disk",
                                        {"missing": [UNCHANGED_FILE], "sha256": on_disk}))
        self._texts[name] = text
        self.saves.append(name)
        return Call.succeeded(InstanceFile(name, text, instance_issues(name, text), sha256(text)))

    def edit_on_disk(self, name: str, text: str) -> None:
        """Someone else (the Sequence Editor, a text editor) changes an instance file."""
        self._texts[name] = text

    # ---- sessions ----------------------------------------------------------------------------------------

    def dut_layout(self, position: int, dut_kind: str, dut_config: str) -> Call[DutLayout]:
        if dut_kind not in LAYOUTS:
            return Call.failed(ApiError(ErrorCode.INVALID_PARAMS, f"unknown DUT kind {dut_kind}"))
        if dut_config and not dut_config.lower().endswith(".json"):
            return Call.failed(ApiError(ErrorCode.NOT_FOUND, f"no DUT config {dut_config}"))
        source = dut_config or self._default_dut_config(dut_kind)
        return Call.succeeded(DutLayout(source, LAYOUTS[dut_kind]))

    @staticmethod
    def _default_dut_config(dut_kind: str) -> str:
        return f"Station default ({STATION}_DUTConfiguration_{dut_kind.upper()}.json)"

    def check(self, config: HarnessConfig) -> Call[Tuple[Issue, ...]]:
        return Call.succeeded(tuple(self._check(config)))

    def _check(self, config: HarnessConfig) -> List[Issue]:
        issues = []
        if config.position > DUT_CONFIG_POSITIONS:
            issues.append(Issue("config.position", "bad_position",
                                f"The DUT config lists positions 1 to {DUT_CONFIG_POSITIONS}"))
        if config.station_config and not config.station_config.lower().endswith(".json"):
            issues.append(Issue("config.station_config", "not_found", f"No station config {config.station_config}"))
        names = [r.name for r in LAYOUTS.get(config.dut_kind, ())]
        if [r.name for r in config.rails] != names:
            issues.append(Issue("config.rails", "bad_rails", "The rails don't match the DUT config: reload it"))
        return issues

    def open_session(self, config: HarnessConfig) -> Call[str]:
        position = config.position
        refused = self._refuse(position, ("no_session", "idle", "no_fault"))
        if refused:
            return Call.failed(refused)
        issues = self._check(config)
        if issues:
            return Call.failed(ApiError(ErrorCode.INVALID_PARAMS, issues[0].message, {"issues": len(issues)}))
        run = self._start("session_open", position, None)
        self._configs[position] = config
        self._set(position, session=SessionFacts("opening"))
        self._steps_then(run, list(SETUP_STEPS), "setup", lambda: self._opened(run, config))
        return Call.succeeded(run.activity_id)

    def _opened(self, run: _Run, config: HarnessConfig) -> None:
        facts = self._facts[run.position]
        connected_now = not facts.dut_connected
        self._set(run.position, dut_connected=True, session=SessionFacts(
            OPEN, powered_by_session=connected_now and config.power_up_dut, connected_by_session=connected_now))
        self._sessions[run.position] = next(self._session_numbers)
        self._finish(run, True, None)

    def close_session(self, position: int) -> Call[str]:
        refused = self._refuse(position, ("session", "idle"))
        if refused:
            return Call.failed(refused)
        run = self._start("session_close", position, None)
        session = self._facts[position].session
        self._set(position, session=replace(session, state="closing") if session else None)
        config = self._configs.get(position)
        self._cleanup_then(run, config, session, lambda: self._closed(run))
        return Call.succeeded(run.activity_id)

    def _closed(self, run: _Run) -> None:
        session = self._facts[run.position].session
        disconnect = session is not None and session.connected_by_session
        self._set(run.position, session=None, dut_connected=self._facts[run.position].dut_connected and not disconnect)
        self._configs.pop(run.position, None)
        self._sessions.pop(run.position, None)
        self._finish(run, True, RunResult("", SUCCEEDED, (), tuple(run.cleanup)))

    # ---- plans and runs ----------------------------------------------------------------------------------

    def resolve(self, instances: Sequence[str], position: int, config: Optional[HarnessConfig]) -> Call[Plan]:
        if config is None:
            session_config = self._configs.get(position)
            facts = self._facts[position]
            if session_config is None or facts.session is None or facts.session.state != OPEN:
                return Call.failed(_missing("session"))
            config, kind = session_config, "session"
        else:
            kind = "one_shot"
            if config.position != position:
                return Call.failed(ApiError(ErrorCode.INVALID_PARAMS,
                                            f"the config is for position {config.position}, not {position}"))
        issues = [Issue(f"sequence.instances[{i}]", "unknown_instance", f"No instance {name} in the workspace")
                  for i, name in enumerate(instances) if name not in self._summaries]
        if not instances:
            issues.append(Issue("sequence", "empty", "Nothing to run"))
        for name in instances:     # the service reads each file at resolve, with the library's check
            if name in self._texts:
                issues += [i for i in instance_issues(name, self._texts[name]) if i.severity == "error"]
        if kind == "one_shot":
            issues += self._check(config)
        steps = tuple(Step(f"s{i + 1}", i + 1, name, self._summaries[name].test_class if name in self._summaries
                           else "") for i, name in enumerate(instances))
        chamber = config.chamber
        rails = tuple(RailValue(r.name, r.voltage_v, r.current_limit_a) for r in config.rails if r.enabled)
        plan = Plan(f"plan-{next(self._ids)}", kind, position,
                    Condition(chamber.temperature_c, 0.0 if chamber.simulated else chamber.soak_min * 60,
                              chamber.simulated, rails),
                    steps, stop_on_failure=True, rails_applied=False, simulated_dut=False, issues=tuple(issues),
                    dut_config=config.dut_config or self._default_dut_config(config.dut_kind),
                    station_config=config.station_config or f"Station default ({STATION}_StationConfiguration.json)")
        self._plans[plan.plan_id] = plan
        self._plan_configs[plan.plan_id] = config
        if kind == "session":
            self._plan_sessions[plan.plan_id] = self._sessions[position]
        return Call.succeeded(plan)

    def run(self, plan_id: str) -> Call[str]:
        return self._run_plan(plan_id, "session")

    def run_once(self, plan_id: str) -> Call[str]:
        return self._run_plan(plan_id, "one_shot")

    def _run_plan(self, plan_id: str, kind: str) -> Call[str]:
        plan = self._plans.get(plan_id)
        if plan is None:
            return Call.failed(ApiError(ErrorCode.NOT_FOUND, f"no plan {plan_id}"))
        if plan.kind != kind:
            return Call.failed(ApiError(ErrorCode.INVALID_PARAMS, f"{plan_id} is a {plan.kind} plan"))
        if kind == "session" and self._plan_sessions.get(plan_id) != self._sessions.get(plan.position):
            return Call.failed(ApiError(ErrorCode.INVALID_PARAMS,
                                        f"{plan_id} was resolved in another session: resolve it again"))
        if plan_id in self._started:            # a plan runs at most once; asking again returns that run
            return Call.succeeded(self._started[plan_id])
        if not plan.runnable:
            return Call.failed(ApiError(ErrorCode.INVALID_PARAMS, "the plan has errors"))
        needs = ("session", "idle", "no_fault") if kind == "session" else ("no_session", "idle", "no_fault")
        refused = self._refuse(plan.position, needs)
        if refused:
            return Call.failed(refused)
        run = self._start("run" if kind == "session" else "run_once", plan.position, plan)
        self._started[plan_id] = run.activity_id
        if kind == "one_shot":
            config = self._plan_configs[plan_id]
            connected_now = not self._facts[plan.position].dut_connected
            run.bench = SessionFacts(OPEN, powered_by_session=connected_now and config.power_up_dut,
                                     connected_by_session=connected_now)
        if kind == "session":
            self._condition(run)
        else:
            self._steps_then(run, list(SETUP_STEPS[:-1]), "setup", lambda: self._condition(run))
        return Call.succeeded(run.activity_id)

    def abort(self, activity_id: str) -> Call[None]:
        run = self._runs.get(activity_id)
        if run is None:
            return Call.failed(ApiError(ErrorCode.NOT_FOUND, f"no activity {activity_id}"))
        if run.plan is None:     # opening or closing a session: only runs can be cancelled
            return Call.failed(_missing("running"))
        run.aborted = True
        self._set(run.position, activity=ABORTING)
        return Call.succeeded(None)

    def _condition(self, run: _Run) -> None:
        plan = run.plan
        assert plan is not None
        condition = plan.condition
        if condition.simulated:
            message = f"{condition.temperature_c:g} °C (simulated chamber: no physical change)"
            wait = 0
        else:
            message = f"Chamber to {condition.temperature_c:g} °C, soak {condition.soak_s / 60:g} min"
            wait = CHAMBER_MS + int(condition.soak_s / 60 * SOAK_MS_PER_MIN)
        if run.aborted or not self._alive(run):      # cancelled during set-up: no chamber change, straight to cleanup
            self._next_step(run, 0)
            return
        self._progress(run, "condition", message, 0, len(plan.steps))
        self._log(run, message, "harness")
        self._scheduler.later(wait, lambda: self._next_step(run, 0))

    def _next_step(self, run: _Run, index: int) -> None:
        plan = run.plan
        assert plan is not None
        if not self._alive(run):
            return
        if run.aborted or index >= len(plan.steps) or self._stopped(run):
            self._end_run(run)
            return
        step = plan.steps[index]
        started = self._clock()
        self._progress(run, "step_started", step.instance, index + 1, len(plan.steps), step.step_id)
        self._log(run, f"▶ {step.instance}", "harness")

        def finish() -> None:
            if not self._alive(run):
                return
            failure = self._failures.get(step.instance)
            status = CANCELLED if run.aborted else (FAILED if failure else PASSED)
            if status == FAILED and failure is not None:
                self._log(run, f"{failure.exception_type}: {failure.message}", "stderr")
            elif status == PASSED:
                self._log(run, f"{step.test_class}: all measurements within limits", "stdout")
            result = StepResult(step.step_id, status, started, self._clock(),
                                failure if status == FAILED else None)
            run.results.append(result)
            self._progress(run, "step_finished", status, index + 1, len(plan.steps), step.step_id, result)
            self._next_step(run, index + 1)

        self._scheduler.later(STEP_MS, finish)

    def _stopped(self, run: _Run) -> bool:
        plan = run.plan
        return bool(plan and plan.stop_on_failure and any(r.status == FAILED for r in run.results))

    def _end_run(self, run: _Run) -> None:
        plan = run.plan
        assert plan is not None
        done = {r.step_id for r in run.results}
        run.results += [StepResult(s.step_id, CANCELLED) for s in plan.steps if s.step_id not in done]
        if run.aborted:
            outcome = RUN_CANCELLED
        elif all(r.status == PASSED for r in run.results):
            outcome = SUCCEEDED
        else:   # a step failed; with stop_on_failure the rest were cancelled (HARNESS_API.md A-11)
            outcome = COMPLETED_WITH_FAILURES
        if run.kind == "run_once":
            config = self._plan_configs.get(plan.plan_id)
            self._cleanup_then(run, config, run.bench, lambda: self._finish_run(run, outcome))
        else:
            self._finish_run(run, outcome)

    def _finish_run(self, run: _Run, outcome: str) -> None:
        plan = run.plan
        assert plan is not None
        result = RunResult(plan.plan_id, outcome, tuple(run.results), tuple(run.cleanup),
                           log_path=f"C:\\bench\\runs\\{run.activity_id}.log")
        error = ApiError(ErrorCode.ABORTED, "aborted") if outcome == RUN_CANCELLED else None
        self._finish(run, outcome == SUCCEEDED, result, error)

    # ---- plumbing ----------------------------------------------------------------------------------------

    def _refuse(self, position: int, needs: Tuple[str, ...]) -> Optional[ApiError]:
        facts = self._facts.get(position)
        if facts is None:
            return ApiError(ErrorCode.INVALID_PARAMS, f"no position {position}")
        has_session = facts.session is not None and facts.session.state == OPEN
        for need in needs:
            if (need == "session" and not has_session) or (need == "no_session" and facts.session is not None) \
                    or (need == "idle" and facts.activity != IDLE) or (need == "no_fault" and facts.fault):
                return _missing(need)
        return None

    def _alive(self, run: _Run) -> bool:
        """Still running: not ended by a fault (set_fault), whose timers would otherwise carry on."""
        return run.activity_id in self._runs

    def _start(self, kind: str, position: int, plan: Optional[Plan]) -> _Run:
        run = _Run(f"act-{next(self._ids)}", kind, position, plan)
        self._runs[run.activity_id] = run
        self._set(position, activity=EXECUTING, activity_id=run.activity_id, activity_kind=kind)
        return run

    def _steps_then(self, run: _Run, messages: List[str], kind: str, then: Callable[[], None]) -> None:
        def step(i: int) -> None:
            if not self._alive(run):
                return
            if i == len(messages) or run.aborted:      # cancelled during set-up: the rest is skipped
                then()
                return
            self._progress(run, kind, messages[i], i + 1, len(messages))
            self._log(run, messages[i], "harness")
            self._scheduler.later(SETUP_MS, lambda: step(i + 1))
        step(0)

    def _cleanup_then(self, run: _Run, config: Optional[HarnessConfig], session: Optional[SessionFacts],
                      then: Callable[[], None]) -> None:
        """HARNESS_API.md §8 / H-RUN-7: room temperature only after normal completion (not after a cancel), and only
        the DUT connection and rails this session (or one-shot run) made itself."""
        steps = [("save_results", "Results saved")]
        if (config is not None and not config.chamber.simulated and config.chamber.return_to_room
                and not run.aborted):
            steps.append(("chamber_to_room", "Chamber back to room temperature"))
        if session is None or session.connected_by_session:
            steps.append(("disconnect_dut", "DUT disconnected"))
        if session is None or session.powered_by_session:
            steps.append(("power_down", "Rails this session powered are off"))
        steps.append(("close_results_db", "Results streamer closed"))

        def step(i: int) -> None:
            if not self._alive(run):
                return
            if i == len(steps):
                then()
                return
            name, message = steps[i]
            run.cleanup.append(CleanupStep(name, True, message))
            self._progress(run, "cleanup", message, i + 1, len(steps))
            self._scheduler.later(SETUP_MS, lambda: step(i + 1))
        step(0)

    def _finish(self, run: _Run, ok: bool, result: Optional[RunResult], error: Optional[ApiError] = None) -> None:
        self._runs.pop(run.activity_id, None)
        self._set(run.position, activity=IDLE, activity_id="", activity_kind="")
        self.events.emit(ActivityFinished(run.activity_id, ok, result, error))

    def _progress(self, run: _Run, kind: str, message: str, step: int, total: int, step_id: str = "",
                  result: Optional[StepResult] = None) -> None:
        self.events.emit(ActivityProgress(run.activity_id, kind, message, step, total, step_id, result))

    def _log(self, run: _Run, text: str, stream: str) -> None:
        self.events.emit(LogLine(text, stream, run.activity_id))

    def _set(self, position: int, **changes: object) -> None:
        self._facts[position] = replace(self._facts[position], **changes)  # type: ignore[arg-type]
        self.events.emit(StatusChanged(tuple(self._facts.values())))

