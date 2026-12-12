"""RunViewModel: the Run page (H-RUN-5..10): what's running, its set-up and cleanup, each step's status, the
failure of a failed step, and Cancel."""

from __future__ import annotations

from typing import List, Optional

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from bench_kit.qt.shims import pyqtProperty
from bench_kit.qt.viewmodel import BaseViewModel, DictListModel, qprop
from debug_harness.core import states
from debug_harness.domains.run.service import PENDING, RUNNING, Activity, RunService
from debug_harness.domains.setup.service import ConfigService
from debug_harness.domains.shell.situation import situation
from debug_harness.models.tests import (CANCELLED, COMPLETED_WITH_FAILURES, ERROR, FAILED, INTERRUPTED, PASSED,
                                        RUN_CANCELLED, RUN_FAILED, RUN_INTERRUPTED, SKIPPED, SUCCEEDED)
from debug_harness.state.station import StationState

STEP_ROLES = ["stepId", "ordinal", "instance", "testClass", "status", "statusText", "tone", "duration", "failure"]
PHASE_ROLES = ["kind", "message"]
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


class RunViewModel(BaseViewModel):
    changed = pyqtSignal()

    def __init__(self, runs: RunService, config: ConfigService, state: StationState,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._runs = runs
        self._config = config
        self._state = state
        self._steps = DictListModel(STEP_ROLES, self)
        self._phases = DictListModel(PHASE_ROLES, self)
        self._has_activity = False
        self._title = ""
        self._outcome_text = ""
        self._outcome_level = "busy"
        self._running = False
        self._condition_text = ""
        self._summary_text = ""
        self._log_path = ""
        self._can_abort = False
        self._abort_why = ""
        for source in (runs.changed, state.changed, config.changed):
            source.connect(self._refresh)
        self._refresh()

    hasActivity = qprop(bool, "_has_activity", changed)
    title = qprop(str, "_title", changed)
    outcomeText = qprop(str, "_outcome_text", changed)
    outcomeLevel = qprop(str, "_outcome_level", changed)
    running = qprop(bool, "_running", changed)
    conditionText = qprop(str, "_condition_text", changed)
    summaryText = qprop(str, "_summary_text", changed)
    logPath = qprop(str, "_log_path", changed)
    canAbort = qprop(bool, "_can_abort", changed)
    abortWhy = qprop(str, "_abort_why", changed)

    @pyqtProperty(QObject, constant=True)
    def steps(self) -> QObject:
        return self._steps

    @pyqtProperty(QObject, constant=True)
    def phases(self) -> QObject:
        return self._phases

    def _refresh(self) -> None:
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
            rows.append({"stepId": step.step_id, "ordinal": step.ordinal, "instance": step.instance,
                         "testClass": step.test_class, "status": status, "statusText": STATUS_TEXT.get(status, status),
                         "tone": STATUS_TONE.get(status, "mute"), "duration": duration, "failure": failure})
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
        self._update(has_activity=True, title=a.title, outcome_text=a.outcome_text, outcome_level=level,
                     running=not a.done, condition_text=condition, summary_text=summary,
                     log_path=a.result.log_path if a.result else "",
                     can_abort=abort.ok and own_run and not a.abort_requested,
                     abort_why="Cancelling…" if a.abort_requested else abort.why_not)

    @pyqtSlot()
    def abort(self) -> None:
        self._runs.abort()
