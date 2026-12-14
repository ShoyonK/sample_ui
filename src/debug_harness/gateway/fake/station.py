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
from debug_harness.gateway.fake.plans import expand_sequence
from debug_harness.gateway.fake.workspace import ROOT, demo_instances, sha256
from debug_harness.models.config import DutLayout, HarnessConfig, RailLayout
from debug_harness.models.diagnostics import DutInfo, Firmware, ImportedModule, Instrument, SessionInfo
from debug_harness.models.station import (ABORTING, EXECUTING, IDLE, OPEN, ActivityFinished, ActivityProgress,
                                          LogLine, PositionFacts, SessionFacts, StationInfo, StatusChanged)
from debug_harness.models.tests import (AS_LISTED, CANCELLED, FAILED, INTERRUPTED, PASSED, RUN_CANCELLED, RUN_INTERRUPTED,
                                        SUCCEEDED, UNCHANGED_FILE,
                                        COMPLETED_WITH_FAILURES, CleanupStep, Condition, Failure, InstanceFile,
                                        InstanceHash, Issue, Plan, RailValue, RunResult, StepResult, Workspace)
from station_protocol.errors import ApiError, ErrorCode
from test_sequence import ArrayOfTestSequence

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

# the station's instruments, by role: a session uses the roles its configuration lists, or all of them
INSTRUMENTS: Dict[str, Tuple[str, str]] = {
    "power_supply": ("Keysight E36313A", "TCPIP0::10.20.0.21::INSTR"),
    "dmm": ("Keysight 34465A", "TCPIP0::10.20.0.22::INSTR"),
    "signal_analyzer": ("R&S FSV3030", "TCPIP0::10.20.0.31::INSTR"),
    "signal_generator": ("R&S SMBV100B", "TCPIP0::10.20.0.32::INSTR"),
    "chamber": ("Espec SU-262", "ASRL3::INSTR"),
}
PARTS = {"efr32": "EFR32MG24B220F1536IM48", "efx": "EFX32BG27C140F768IM40"}
PLATFORMS = {"efr32": "EFR32xG24", "efx": "EFX32xG27"}
FIRMWARE_STEPS = ("Reloading the firmware and bindings", "Reconfiguring the DUT")
FRAMEWORK = r"C:\bench\framework\rf_six"
FRAMEWORK_MODULES = ("rf_six.framework.measure", "rf_six.instruments.power_supply")


def _snake(name: str) -> str:
    return "".join(f"_{c.lower()}" if c.isupper() and i else c.lower() for i, c in enumerate(name))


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
        self.dut_lost = False                       # dut.disconnect was asked for while it ran
        self.running = ""                           # the step running now, "" between steps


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
        self._sessions: Dict[int, str] = {}            # position -> its session's id, from session.open
        self._plan_sessions: Dict[str, str] = {}       # session plan id -> the session it was resolved in
        self._session_numbers = itertools.count(1)
        self._started: Dict[str, str] = {}             # plan id -> the activity that ran it
        self._runs: Dict[str, _Run] = {}
        self._failures: Dict[str, Failure] = {}
        self.workspace_ok = True
        self.saves: List[str] = []                     # instance files written, oldest first
        self._firmware: Dict[int, Firmware] = {}       # each open session's firmware, as loaded
        self._firmware_loads = itertools.count(1)
        self._modules: Dict[str, List[ImportedModule]] = {}   # run activity id -> what its test code imported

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
                steps = tuple(run.results) + tuple(
                    StepResult(s.step_id, INTERRUPTED if s.step_id == run.running else CANCELLED)
                    for s in run.plan.steps if s.step_id not in done)
                result = RunResult(run.plan.plan_id, RUN_INTERRUPTED, steps, tuple(run.cleanup))
            self.events.emit(ActivityFinished(run.activity_id, False, result,
                                              ApiError(ErrorCode.HARDWARE_ERROR, cause)))
        self._set(position, fault=cause, session=None, activity=IDLE, activity_id="", activity_kind="")
        self._configs.pop(position, None)
        self._sessions.pop(position, None)
        self._firmware.pop(position, None)

    def disconnect_dut(self, position: int) -> Call[None]:
        """dut.disconnect: closes the DUT connection. Nothing is powered down; a step running now fails."""
        if position not in self._facts:
            return Call.failed(ApiError(ErrorCode.INVALID_PARAMS, f"no position {position}"))
        for run in self._runs.values():
            if run.position == position:
                run.dut_lost = True
        self._set(position, dut_connected=False)
        return Call.succeeded(None)

    def connect_dut(self, position: int) -> None:
        """A DUT already connected before the session (by SiBench, say): the session reuses it."""
        self._set(position, dut_connected=True)

    def facts(self, position: int) -> PositionFacts:
        return self._facts[position]

    def change_firmware(self, position: int, *files: str) -> None:
        """Firmware or bindings changed on disk since the session loaded them (H-DIAG-4)."""
        firmware = self._firmware[position]
        self._firmware[position] = replace(firmware, changed_files=firmware.changed_files + files)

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
        self._sessions[position] = f"session-{next(self._session_numbers)}"
        self._set(position, session=SessionFacts("opening", self._sessions[position]))
        self._steps_then(run, list(SETUP_STEPS), "setup", lambda: self._opened(run, config))
        return Call.succeeded(run.activity_id)

    def _opened(self, run: _Run, config: HarnessConfig) -> None:
        facts = self._facts[run.position]
        connected_now = not facts.dut_connected
        self._firmware[run.position] = self._load_firmware(config.dut_kind)   # loaded before the session shows open
        self._set(run.position, dut_connected=True, session=SessionFacts(
            OPEN, self._sessions[run.position], powered_by_session=connected_now and config.power_up_dut,
            connected_by_session=connected_now))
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
        self._firmware.pop(run.position, None)
        self._finish(run, True, RunResult("", SUCCEEDED, (), tuple(run.cleanup)))

    # ---- diagnostics (HARNESS_API.md sections 6 and 8) ------------------------------------------------------

    def session_info(self, position: int) -> Call[SessionInfo]:
        refused = self._refuse(position, ("session",))
        if refused:
            return Call.failed(refused)
        config = self._configs[position]
        roles = config.instrument_roles or tuple(INSTRUMENTS)
        instruments = tuple(Instrument(role, *INSTRUMENTS.get(role, ("Not on this station", "")))
                            for role in roles)
        dut = DutInfo(config.dut_kind, PARTS.get(config.dut_kind, ""),
                      f"44{position:02d}A2F3" if config.real_serial_number else "", self._facts[position].dut_connected)
        return Call.succeeded(SessionInfo(config, OPEN, dut, instruments, self._firmware[position]))

    def firmware(self, position: int) -> Call[Firmware]:
        refused = self._refuse(position, ("session",))
        if refused:
            return Call.failed(refused)
        return Call.succeeded(self._firmware[position])

    def refresh_firmware(self, position: int) -> Call[str]:
        refused = self._refuse(position, ("session", "idle"))
        if refused:
            return Call.failed(refused)
        run = self._start("firmware_refresh", position, None)
        kind = self._configs[position].dut_kind

        def refreshed() -> None:
            self._firmware[position] = self._load_firmware(kind)
            self._finish(run, True, None)
        self._steps_then(run, list(FIRMWARE_STEPS), "setup", refreshed)
        return Call.succeeded(run.activity_id)

    def modules(self, activity_id: str) -> Call[Tuple[ImportedModule, ...]]:
        modules = self._modules.get(activity_id)
        if modules is None:
            return Call.failed(ApiError(ErrorCode.NOT_FOUND, f"no run {activity_id}"))
        return Call.succeeded(tuple(modules))

    def _load_firmware(self, dut_kind: str) -> Firmware:
        load = next(self._firmware_loads)
        return Firmware(PLATFORMS.get(dut_kind, dut_kind), "8.1.2", sha256(f"{dut_kind} firmware, load {load}"))

    def _imported(self, run: _Run, test_class: str) -> None:
        """What a step's test code imports: its own module, then the framework's, each once per run."""
        modules = self._modules.setdefault(run.activity_id, [])
        summary = next((s for s in self._summaries.values() if s.test_class == test_class), None)
        config = self._plan_configs.get(run.plan.plan_id) if run.plan is not None else None
        reload_dirs = [d.rstrip("\\").lower() + "\\" for d in (config.reload_dirs if config else ())]
        found = [] if summary is None else [(
            ".".join(p for p in ("tests.series_six", summary.suite, summary.group, _snake(test_class)) if p),
            "\\".join(p for p in (ROOT, "tests", "series_six", summary.suite, summary.group,
                                   f"{_snake(test_class)}.py") if p))]
        found += [(name, FRAMEWORK + "\\" + name.split(".", 1)[1].replace(".", "\\") + ".py")
                  for name in FRAMEWORK_MODULES]
        for name, source in found:
            if all(m.name != name for m in modules):
                modules.append(ImportedModule(name, source, any(source.lower().startswith(d) for d in reload_dirs)))

    # ---- plans and runs ----------------------------------------------------------------------------------

    def resolve(self, sequence: ArrayOfTestSequence, instance_hashes: Sequence[InstanceHash], position: int,
                config: Optional[HarnessConfig], order: str = AS_LISTED,
                stop_on_failure: bool = True) -> Call[Plan]:
        """tests.resolve (HARNESS_API.md section 5): checks the sequence with the library, compares the files the
        GUI read, expands the sequence with the library into the steps, and checks what only the station knows."""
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
        other = next((s.dut_position for s in sequence.sequences if s.dut_position != position), None)
        if other is not None:
            return Call.failed(ApiError(ErrorCode.INVALID_PARAMS, f"the sequence names position {other}, and "
                                        f"this plan is for position {position}", {"param": "sequence"}))
        expanded = expand_sequence(sequence, instance_hashes, order, self._summaries, self._texts)
        issues = list(expanded.issues)
        if kind == "one_shot":
            issues += self._check(config)
        chamber = config.chamber
        rails = tuple(RailValue(r.name, r.voltage_v, r.current_limit_a) for r in config.rails if r.enabled)
        first = expanded.condition
        condition = (Condition(first.temperature_c, 0.0 if chamber.simulated else first.soak_s, chamber.simulated,
                               tuple(RailValue(c.name, c.voltage_v, c.current_limit_a or 0.0) for c in first.channels))
                     if first is not None else
                     Condition(chamber.temperature_c, 0.0 if chamber.simulated else chamber.soak_min * 60,
                               chamber.simulated, rails))
        plan = Plan(f"plan-{next(self._ids)}", kind, position, condition, expanded.steps,
                    stop_on_failure=stop_on_failure, rails_applied=False, simulated_dut=False, issues=tuple(issues),
                    dut_config=config.dut_config or self._default_dut_config(config.dut_kind),
                    station_config=config.station_config or f"Station default ({STATION}_StationConfiguration.json)",
                    order=order, session_id=self._sessions[position] if kind == "session" else "")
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
            return Call.failed(ApiError(ErrorCode.WRONG_STATE, f"{plan_id} was resolved in {plan.session_id}, "
                                        "which has ended: resolve it again", {"session_id": plan.session_id}))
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
            self._steps_then(run, list(SETUP_STEPS[:-1]), "setup", lambda: self._set_up_once(run))
        return Call.succeeded(run.activity_id)

    def _set_up_once(self, run: _Run) -> None:
        """A one-shot run's set-up connected the DUT (if it wasn't already); then the condition."""
        if self._alive(run) and not run.aborted:
            self._set(run.position, dut_connected=True)
        self._condition(run)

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
        run.running = step.step_id
        started = self._clock()
        self._imported(run, step.test_class)
        self._progress(run, "step_started", step.instance, index + 1, len(plan.steps), step.step_id)
        self._log(run, f"▶ {step.instance}", "harness")

        def finish() -> None:
            if not self._alive(run):
                return
            run.running = ""
            failure = self._failures.get(step.instance)
            if run.dut_lost or not self._facts[run.position].dut_connected:
                failure = Failure("measure", "ConnectionError", "The DUT was disconnected", "run.log:1")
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
        if run.kind == "run_once" and run.bench is not None and run.bench.connected_by_session:
            self._set(run.position, dut_connected=False)     # its cleanup disconnected the DUT it connected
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
        if plan is not None:
            self._modules[run.activity_id] = []     # a run stopped before its first step imported nothing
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

