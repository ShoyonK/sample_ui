"""RunViewModel: the run, wherever the user is (H-RUN-5..10), exposed as app.run. Before a run: the plan the station
resolved, what it will do and any problems, with Start and Discard, in a popup over the page (PlanDialog). Then, in
the run bar above the console: what's running, what it's doing now or how it went, and Cancel. Each step's result
and failure is written to the console (RunService)."""

from __future__ import annotations

from typing import Dict, List, Optional

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from bench_kit.qt.shims import pyqtProperty
from bench_kit.qt.viewmodel import BaseViewModel, DictListModel, copy_to_clipboard, qprop
from debug_harness.core import states
from debug_harness.domains.run.service import PENDING, RUNNING, Activity, RunService
from debug_harness.domains.sequences.service import SequencesService
from debug_harness.domains.setup.service import ConfigService
from debug_harness.domains.shell.situation import situation
from debug_harness.domains.tests.service import TestsService
from debug_harness.models.tests import (AS_LISTED, CANCELLED, COMPLETED_WITH_FAILURES, ERROR, FAILED, INTERRUPTED, PASSED,
                                        RUN_CANCELLED, RUN_FAILED, RUN_INTERRUPTED, SKIPPED, SUCCEEDED, Plan, Step)
from debug_harness.state.station import StationState

STEP_ROLES = ["stepId", "ordinal", "instance", "testClass", "note", "status", "statusText", "tone", "duration", "failure",
              "failed"]
PHASE_ROLES = ["kind", "message"]
FACT_ROLES = ["label", "value"]
ISSUE_ROLES = ["severity", "message", "path"]
ORDER_TEXT = {AS_LISTED: "As listed"}
BUSY_PILL = {"session_open": "Opening", "session_close": "Closing", "firmware_refresh": "Refreshing"}
STATUS_TEXT = {PENDING: "Pending", RUNNING: "Running", PASSED: "Passed", FAILED: "Failed", ERROR: "Error",
               SKIPPED: "Skipped", CANCELLED: "Cancelled", INTERRUPTED: "Interrupted"}
STATUS_TONE = {PENDING: "mute", RUNNING: "info", PASSED: "ok", FAILED: "danger", ERROR: "danger",
               SKIPPED: "mute", CANCELLED: "warn", INTERRUPTED: "warn"}
OUTCOME_LEVEL = {SUCCEEDED: "ok", COMPLETED_WITH_FAILURES: "danger", RUN_FAILED: "danger", RUN_CANCELLED: "warn",
                 RUN_INTERRUPTED: "warn"}


def run_summary(a: Activity, statuses: List[str]) -> str:
    """Passed, failed and cancelled always, other statuses when there are some; then what else the result reports: the
    set-up step that failed, cleanup steps that failed, output lines dropped."""
    parts = []
    if statuses:
        counts = {s: statuses.count(s) for s in (PASSED, FAILED, ERROR, SKIPPED, CANCELLED, INTERRUPTED)}
        parts = [f"{counts[s]} {STATUS_TEXT[s].lower()}" for s in counts
                 if s in (PASSED, FAILED, CANCELLED) or counts[s]]
    result = a.result
    if result is not None:
        if result.setup_failure:
            parts.append(f"set-up failed at {result.setup_failure}")
        failed = [c.step.replace("_", " ") for c in result.cleanup if not c.ok]
        if failed:
            parts.append("cleanup failed: " + ", ".join(failed))
        if result.dropped_output_lines:
            parts.append(f"{result.dropped_output_lines} output lines dropped")
    return " · ".join(parts)


def plan_facts(plan: Plan) -> List[Dict[str, str]]:
    """What the plan will do, as label and value rows (H-RUN-5)."""
    c = plan.condition
    temperature = (f"{c.temperature_c:g} °C, simulated chamber: no physical temperature change" if c.simulated
                   else f"{c.temperature_c:g} °C, soak {c.soak_s / 60:g} min")
    rails = ", ".join(f"{r.name} {r.voltage_v:g} V ({r.current_limit_a:g} A limit)" for r in c.rails) or "None"
    rails += (" · applied to the supplies" if plan.rails_applied
              else " · recorded only, not applied to the supplies")
    rows = [("Position", str(plan.position)),
            ("DUT config", plan.dut_config),
            ("Station config", plan.station_config),
            ("Temperature", temperature),
            ("Rails", rails),
            ("DUT", "Simulated" if plan.simulated_dut else "Real"),
            ("Order", ORDER_TEXT.get(plan.order, plan.order.replace("_", " ").capitalize())),
            ("Stops", "At the first failure" if plan.stop_on_failure else "Runs every step")]
    return [{"label": label, "value": value} for label, value in rows if value]


def step_note(step: Step) -> str:
    """What the plan says about a step beyond its instance: a simulated substitute, the sequence's overrides."""
    notes = []
    if step.substituted_by:
        notes.append(f"Simulated: runs {step.substituted_by} instead")
    if step.overrides:
        notes.append("Overrides: " + ", ".join(f"{name} = {value}" for name, value in step.overrides))
    return " · ".join(notes)


class RunViewModel(BaseViewModel):
    changed = pyqtSignal()

    def __init__(self, runs: RunService, config: ConfigService, state: StationState, tests: TestsService,
                 sequences: SequencesService, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._runs = runs
        self._config = config
        self._state = state
        self._steps = DictListModel(STEP_ROLES, self)
        self._phases = DictListModel(PHASE_ROLES, self)
        self._facts = DictListModel(FACT_ROLES, self)
        self._issues = DictListModel(ISSUE_ROLES, self)
        self._plan_shown = False
        self._can_start = False
        self._start_why = ""
        self._outcome_error = ""        # the run's error, to copy (H-OUT-5); "" when it has none
        self._failures: Dict[str, str] = {}   # step id -> its failure as copied
        self._has_activity = False
        self._title = ""
        self._outcome_text = ""
        self._outcome_level = "busy"
        self._running = False
        self._condition_text = ""
        self._summary_text = ""
        self._message_text = ""
        self._pill_text = ""
        self._log_path = ""
        self._can_abort = False
        self._abort_why = ""
        # a plan goes stale when any of these changes what it was made from
        for source in (runs.changed, state.changed, config.changed, tests.changed, sequences.changed):
            source.connect(self._refresh)
        self._refresh()

    hasActivity = qprop(bool, "_has_activity", changed)
    title = qprop(str, "_title", changed)
    outcomeText = qprop(str, "_outcome_text", changed)
    outcomeLevel = qprop(str, "_outcome_level", changed)
    running = qprop(bool, "_running", changed)
    conditionText = qprop(str, "_condition_text", changed)
    summaryText = qprop(str, "_summary_text", changed)
    messageText = qprop(str, "_message_text", changed)    # the run bar: what it's doing now, or how it went
    pillText = qprop(str, "_pill_text", changed)          # the run bar's pill: short, the message has the rest
    logPath = qprop(str, "_log_path", changed)
    canAbort = qprop(bool, "_can_abort", changed)
    abortWhy = qprop(str, "_abort_why", changed)
    planShown = qprop(bool, "_plan_shown", changed)
    canStart = qprop(bool, "_can_start", changed)
    startWhy = qprop(str, "_start_why", changed)
    outcomeError = qprop(str, "_outcome_error", changed)

    @pyqtProperty(QObject, constant=True)
    def facts(self) -> QObject:
        return self._facts

    @pyqtProperty(QObject, constant=True)
    def issues(self) -> QObject:
        return self._issues

    @pyqtProperty(QObject, constant=True)
    def steps(self) -> QObject:
        return self._steps

    @pyqtProperty(QObject, constant=True)
    def phases(self) -> QObject:
        return self._phases

    def _refresh(self) -> None:
        proposal = self._runs.proposal
        if proposal is not None and not self._runs.active and proposal.activity.plan is not None:
            self._show_plan(proposal.activity, proposal.activity.plan, proposal.stale(), proposal.where)
            return
        self._facts.set_items([])
        self._issues.set_items([])
        self._failures = {}
        self._update(plan_shown=False, can_start=False, start_why="", outcome_error="")
        a = self._runs.current
        abort = states.can_abort(situation(self._state, self._config))
        if a is None:
            self._steps.set_items([])
            self._phases.set_items([])
            self._update(has_activity=False, can_abort=False, abort_why=abort.why_not)
            return
        rows = []
        plan_steps = a.plan.steps if a.plan else ()
        for step in plan_steps:
            status = a.statuses.get(step.step_id, PENDING)
            result = a.results.get(step.step_id)
            duration = ""
            if result is not None and result.started and result.finished:
                duration = f"{result.finished - result.started:.1f} s"
            failure = ""
            if result is not None and result.failure is not None:
                f = result.failure
                failure = f"{f.exception_type}: {f.message} ({f.phase}, {f.traceback_ref})"
                self._failures[step.step_id] = (
                    f"Step {step.ordinal} of {a.title}: {step.instance} ({step.test_class})\n"
                    f"{f.exception_type}: {f.message}\nPhase: {f.phase}\nTraceback: {f.traceback_ref}"
                    + (f"\nRun log: {a.result.log_path}" if a.result and a.result.log_path else ""))
            rows.append({"stepId": step.step_id, "ordinal": step.ordinal, "instance": step.instance,
                         "testClass": step.test_class, "note": step_note(step), "status": status, "statusText": STATUS_TEXT.get(status, status),
                         "tone": STATUS_TONE.get(status, "mute"), "duration": duration, "failure": failure,
                         "failed": failure != ""})
        self._steps.set_items(rows)
        self._phases.set_items([{"kind": p.kind, "message": p.message} for p in a.phases])
        summary = run_summary(a, [str(r["status"]) for r in rows]) if a.done else ""
        outcome = a.result.outcome if a.result else ""
        level = OUTCOME_LEVEL.get(outcome, "ok" if a.ok else "danger") if a.done else "busy"
        condition = ""
        if a.plan is not None:
            c = a.plan.condition
            condition = (f"{c.temperature_c:g} °C, simulated chamber" if c.simulated
                         else f"{c.temperature_c:g} °C, soak {c.soak_s / 60:g} min")
        own_run = a.kind in states.RUN_KINDS and not a.done
        error = ""
        if a.done and a.error:
            error = f"{a.title}: {a.outcome_text}" + (f"\nRun log: {a.result.log_path}"
                                                      if a.result and a.result.log_path else "")
        elif a.done and self._failures:     # the run bar's copy button: the failed steps, as the console has them
            error = "\n\n".join(self._failures.values())
        head, _, why = a.outcome_text.partition(": ")
        if a.done:
            message = " · ".join(part for part in (why, summary) if part)
        elif a.plan is not None and a.plan.steps:
            finished = sum(1 for s in a.plan.steps if a.statuses.get(s.step_id, PENDING) not in (PENDING, RUNNING))
            message = f"{a.message} · {finished} of {len(a.plan.steps)} done"
        else:
            message = a.message
        pill = head if a.done else "Cancelling…" if a.abort_requested else BUSY_PILL.get(a.kind, "Running")
        self._update(pill_text=pill, has_activity=True, title=a.title, outcome_text=a.outcome_text, outcome_level=level,
                     running=not a.done, condition_text=condition, summary_text=summary, message_text=message,
                     log_path=a.result.log_path if a.result else "",
                     can_abort=abort.ok and own_run and not a.abort_requested, outcome_error=error,
                     abort_why="Cancelling…" if a.abort_requested else abort.why_not)

    def _show_plan(self, a: Activity, plan: Plan, stale: str, where: str) -> None:
        self._steps.set_items([{"stepId": s.step_id, "ordinal": s.ordinal, "instance": s.instance,
                                "testClass": s.test_class, "note": step_note(s), "status": PENDING,
                                "statusText": "Planned", "tone": "mute", "duration": "", "failure": "",
                                "failed": False}
                               for s in plan.steps])
        self._phases.set_items([])
        self._facts.set_items(plan_facts(plan))
        order = {"error": 0, "warning": 1, "info": 2}
        self._issues.set_items([{"severity": i.severity, "message": i.message, "path": i.path}
                                for i in sorted(plan.issues, key=lambda i: order.get(i.severity, 3))])
        s = situation(self._state, self._config)
        allowed = states.can_run_in_session(s) if a.kind == "run" else states.can_run_once(s)
        if not plan.runnable:
            why = f"Fix the problems below, then run it again from {where}"
        elif stale:
            why = stale
        else:
            why = allowed.why_not
        count = len(plan.steps)
        summary = f"{count} step" + ("" if count == 1 else "s")
        self._update(pill_text="", plan_shown=True, has_activity=True, title=a.title, outcome_error="",
                     outcome_text="Not started" if plan.runnable else "Has problems",
                     outcome_level="info" if plan.runnable else "danger", running=False,
                     condition_text="", summary_text=summary, message_text="", log_path="", can_abort=False,
                     abort_why="",
                     can_start=plan.runnable and not stale and allowed.ok, start_why=why)

    @pyqtSlot(str)
    def copyFailure(self, step_id: str) -> None:  # noqa: N802
        if step_id in self._failures:
            copy_to_clipboard(self._failures[step_id])

    @pyqtSlot()
    def copyOutcome(self) -> None:  # noqa: N802
        if self._outcome_error:
            copy_to_clipboard(self._outcome_error)

    @pyqtSlot()
    def copyProblems(self) -> None:  # noqa: N802
        """The plan's problems, one per line, with where each is."""
        rows = self._issues.items
        if rows:
            copy_to_clipboard("\n".join(f"{r['severity'].capitalize()}: {r['message']} ({r['path']})" for r in rows))

    @pyqtSlot()
    def start(self) -> None:
        self._runs.start_proposal()

    @pyqtSlot()
    def discard(self) -> None:
        self._runs.discard()

    @pyqtSlot()
    def abort(self) -> None:
        self._runs.abort()
