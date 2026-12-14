"""RunService: the activity this window started last, as it happens (H-RUN-5..10).

Opening or closing a session, a run in the session, and a one-shot run are all activities: each has set-up or
cleanup lines, and runs also have a plan whose steps move from pending to passed, failed or cancelled. The run bar
above the console and the status bar show this. The station logs the set-up lines and the tests' own output to the
console; this adds what started, each step's result and the outcome (`report`). The window doesn't change page for
any of it.

A run is shown before it starts (H-RUN-5): whoever resolved the plan proposes it, a popup over the page shows it,
and the user starts it from there or discards it. What runs is exactly what was shown (H-RUN-6): the proposer says when
the plan no longer matches what the user has (an edit, another configuration), and such a plan can't be started.

One activity at a time (H-RUN-8): start() refuses while the last one hasn't ended, so a double click never sends
the same action twice. Cancel asked before the start call has answered is sent as soon as the activity id
arrives; an abort refused because the activity has just ended changes nothing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

Report = Callable[[str, str], None]       # (level, text) for the console: info | success | warning | error

from bench_kit.call import Call
from bench_kit.observable import Event
from debug_harness.gateway.activities import ActivityRouter
from debug_harness.gateway.port import TestsPort
from debug_harness.models.station import ActivityFinished, ActivityProgress
from debug_harness.models.tests import (COMPLETED_WITH_FAILURES, RUN_CANCELLED, RUN_FAILED, RUN_INTERRUPTED,
                                        SUCCEEDED, Plan, RunResult, StepResult)
from debug_harness.state.status import StatusLine
from station_protocol.errors import ApiError

PENDING, RUNNING = "pending", "running"
OUTCOME_TEXT = {SUCCEEDED: "Passed", COMPLETED_WITH_FAILURES: "Finished with failures", RUN_FAILED: "Failed",
                RUN_CANCELLED: "Cancelled", RUN_INTERRUPTED: "Interrupted"}


@dataclass
class PhaseLine:
    kind: str          # setup | condition | cleanup
    message: str


@dataclass
class Activity:
    kind: str                      # session_open | session_close | run | run_once | firmware_refresh
    title: str                     # "Opening the session", "Run of 3 instances"
    plan: Optional[Plan] = None
    activity_id: str = ""
    statuses: Dict[str, str] = field(default_factory=dict)        # step id -> status
    results: Dict[str, StepResult] = field(default_factory=dict)
    phases: List[PhaseLine] = field(default_factory=list)
    message: str = "Starting…"
    done: bool = False
    ok: bool = False
    result: Optional[RunResult] = None
    error: str = ""
    abort_requested: bool = False

    @property
    def outcome_text(self) -> str:
        if not self.done:
            return "Cancelling…" if self.abort_requested else self.message
        if self.kind in ("run", "run_once") and self.result is not None and self.result.outcome in OUTCOME_TEXT:
            text = OUTCOME_TEXT[self.result.outcome]
            # the error says why a run failed or was interrupted; "aborted" only repeats "Cancelled"
            if self.error and self.result.outcome in (RUN_FAILED, RUN_INTERRUPTED):
                return f"{text}: {self.error}"
            return text
        if self.ok:
            return {"session_open": "Session open", "session_close": "Session closed",
                    "firmware_refresh": "Firmware refreshed"}.get(self.kind, "Done")
        return f"Failed: {self.error}" if self.error else "Failed"


@dataclass
class Proposal:
    """A resolved plan waiting for the user's Start."""
    activity: Activity                    # what Start shows, its plan included
    call: Callable[[], Call[str]]         # sends the start call
    stale: Callable[[], str]              # why the plan no longer matches what the user has, or ""
    where: str = "Tests"                  # the page it's run again from


class RunService:
    def __init__(self, port: TestsPort, router: ActivityRouter, status: StatusLine,
                 report: Report = lambda level, text: None) -> None:
        self.changed = Event()
        self._report = report
        self._port = port
        self._router = router
        self._status = status
        self.current: Optional[Activity] = None
        self.proposal: Optional[Proposal] = None

    def propose(self, proposal: Proposal) -> None:
        """Shows a resolved plan for the user to start or discard; it replaces any plan shown before."""
        self.proposal = proposal
        self.changed.emit()

    def start_proposal(self) -> None:
        proposal = self.proposal
        if proposal is None or proposal.activity.plan is None or not proposal.activity.plan.runnable:
            return
        why = proposal.stale()
        if why:
            self._status.set(why)
            self.changed.emit()      # the page shows why too, in case it hadn't noticed
            return
        if self.start(proposal.activity, proposal.call):
            self.proposal = None
            self.changed.emit()

    def discard(self) -> None:
        if self.proposal is not None:
            self.proposal = None
            self.changed.emit()

    @property
    def active(self) -> bool:
        """An activity this window started hasn't ended (its start call may not have answered yet)."""
        return self.current is not None and not self.current.done

    def start(self, activity: Activity, call: Callable[[], Call[str]],
              on_done: Optional[Callable[[Activity], None]] = None) -> bool:
        """Shows this activity from now on, in place of any plan waiting to be started; `call` sends the start
        call, which resolves with the activity id. Returns False, sending nothing, while the last activity hasn't
        ended."""
        if self.active:
            assert self.current is not None
            self._status.set(f"Wait until {self.current.title[0].lower() + self.current.title[1:]} ends")
            return False
        if activity.plan is not None:
            activity.statuses = {s.step_id: PENDING for s in activity.plan.steps}
        # whatever starts now (a session opening or closing too) is shown, and how it went stays shown: a plan
        # waiting to be started was made before it, so it goes
        self.proposal = None
        self.current = activity
        self._status.set(activity.title + "…")
        self._report("info", activity.title + "…")
        self.changed.emit()

        def started(activity_id: str) -> None:
            activity.activity_id = activity_id
            if activity.abort_requested:
                self._send_abort(activity)
            self._router.follow(activity_id, lambda p: self._progress(activity, p),
                                lambda f: self._finished(activity, f, on_done))

        def refused(error: ApiError) -> None:
            activity.done, activity.error = True, error.message
            self._status.set(f"{activity.title} didn't start: {error.message}")
            self._report("error", f"{activity.title} didn't start: {error.message}")
            self.changed.emit()

        call().then(started, refused)
        return True

    def abort(self) -> None:
        current = self.current
        if current is None or current.done or current.abort_requested:
            return
        current.abort_requested = True
        self.changed.emit()
        if current.activity_id:
            self._send_abort(current)      # otherwise started() sends it

    def _send_abort(self, activity: Activity) -> None:
        def refused(error: ApiError) -> None:
            if activity.done:
                return      # it ended meanwhile: its own result stands
            activity.abort_requested = False
            self._status.set(f"Couldn't cancel: {error.message}")
            self.changed.emit()

        self._port.abort(activity.activity_id).then(lambda _: None, refused)

    def _progress(self, activity: Activity, event: ActivityProgress) -> None:
        if event.kind in ("setup", "condition", "cleanup"):
            activity.phases.append(PhaseLine(event.kind, event.message))
            activity.message = event.message      # the station logs these lines itself
        elif event.kind == "step_started":
            activity.statuses[event.step_id] = RUNNING
            activity.message = f"Step {event.step} of {event.total}: {event.message}"
        elif event.kind == "step_finished" and event.result is not None:
            activity.statuses[event.step_id] = event.result.status
            activity.results[event.step_id] = event.result
            self._report(*step_line(activity, event.result))
        self.changed.emit()

    def _finished(self, activity: Activity, event: ActivityFinished,
                  on_done: Optional[Callable[[Activity], None]]) -> None:
        activity.done, activity.ok, activity.result = True, event.ok, event.result
        activity.error = event.error.message if event.error is not None else ""
        if event.result is not None:
            for step in event.result.steps:
                activity.statuses[step.step_id] = step.status
                activity.results[step.step_id] = step
        self._status.set(f"{activity.title}: {activity.outcome_text}")
        level = "success" if activity.ok and (activity.result is None or activity.result.outcome == SUCCEEDED) \
            else "warning" if activity.result is not None and activity.result.outcome == RUN_CANCELLED else "error"
        self._report(level, f"{activity.title}: {activity.outcome_text}")
        if on_done is not None:
            on_done(activity)
        self.changed.emit()


STEP_WORD = {"passed": "passed", "failed": "failed", "error": "errored", "skipped": "skipped",
             "cancelled": "cancelled", "interrupted": "interrupted"}


def step_line(activity: Activity, result: StepResult) -> Tuple[str, str]:
    """A finished step as a console line: which step, how it went, and where a failure is in the run log."""
    steps = activity.plan.steps if activity.plan is not None else ()
    step = next((s for s in steps if s.step_id == result.step_id), None)
    name = f"Step {step.ordinal} of {len(steps)}, {step.instance}" if step is not None else result.step_id
    text = f"{name}: {STEP_WORD.get(result.status, result.status)}"
    if result.started and result.finished:
        text += f" ({result.finished - result.started:.1f} s)"
    if result.failure is not None:       # the failure itself is in the test's own output, just above
        text += f", {result.failure.phase}, {result.failure.traceback_ref}"
    level = {"passed": "success", "failed": "error", "error": "error"}.get(result.status, "warning")
    return level, text
