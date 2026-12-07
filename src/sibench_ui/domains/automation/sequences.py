"""Sequences (req 14): ordered lists of action names, run as one batch on the station.

Execution rules from req 14: disabled actions are skipped, actions that no longer exist are skipped
with a warning, and the action currently executing is highlighted. Steps are therefore one per
*action*; progress events (one per operation) are mapped back to the action that owns the operation.
"""

from __future__ import annotations

import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from sibench_ui.core.actions import main_kind, summarize_ops
from sibench_ui.core.naming import unique_name
from sibench_ui.core.observable import Event
from sibench_ui.core.ops import WireError
from sibench_ui.domains.automation.actions import ActionService
from sibench_ui.domains.logs.service import LogService
from sibench_ui.gateway.activities import ActivityTracker
from sibench_ui.gateway.call import Call
from sibench_ui.gateway.errors import ApiError, ErrorCode
from sibench_ui.gateway.port import AutomationPort
from sibench_ui.models.station import ActivityFinished, ActivityProgress
from sibench_ui.shared.error_presenter import ErrorPresenter
from sibench_ui.state.station import StationState
from sibench_ui.stores.formats import SequenceRecord, read_sequences, write_sequences
from sibench_ui.stores.json_store import JsonStore

PENDING = "pending"


@dataclass
class Step:
    """One action in a sequence."""
    title: str                # action name
    kind: str                 # main operation kind, for the colored chip
    detail: str               # "4 ops · load_phy, rf_switch", or why it's skipped
    state: str = PENDING      # pending | running | done | failed | skipped | missing
    first_op: int = -1        # index of this action's first operation in the batch
    op_count: int = 0
    started: Optional[float] = None
    duration: Optional[float] = None

    @property
    def runnable(self) -> bool:
        return self.op_count > 0

    def owns(self, op_index: int) -> bool:
        return self.runnable and self.first_op <= op_index < self.first_op + self.op_count


@dataclass
class SequenceRun:
    """The current or last run of a sequence, as the page shows it."""
    name: str
    steps: List[Step] = field(default_factory=list)
    activity_id: Optional[str] = None
    running: bool = False
    message: str = ""
    ok: Optional[bool] = None
    abort_requested: bool = False   # Abort pressed before the start reply gave the run its activity id


class SequenceService:
    """Sequences (~/.sibench/sequences.json) and running them.

    `sequences` (name -> action names) is what the UI edits; `_records` keeps each sequence's description too, so
    a save writes descriptions back unchanged.
    """

    def __init__(self, store: JsonStore, actions: ActionService, gateway: AutomationPort, state: StationState,
                 activities: ActivityTracker, errors: ErrorPresenter, log: LogService,
                 clock: Callable[[], float] = time.time) -> None:
        self._store = store
        self._actions = actions
        self._gateway = gateway
        self._state = state
        self._activities = activities
        self._errors = errors
        self._log = log
        self._clock = clock
        self._records: OrderedDict[str, SequenceRecord] = OrderedDict()
        self.sequences: OrderedDict[str, List[str]] = OrderedDict()
        self._load()
        self.last_run: Dict[str, float] = {}
        self.current: Optional[SequenceRun] = None
        self.changed = Event()
        self.progress = Event()
        self.console = Event()  # (level, text): run output for the Sequences console (req 14)

    # ---- editing ---------------------------------------------------------------------------------

    def _load(self) -> None:
        self._records = read_sequences(self._store.load())
        self.sequences = OrderedDict((name, record.action_names) for name, record in self._records.items())

    def reload(self) -> None:
        self._load()
        self.changed.emit()

    def description(self, name: str) -> str:
        record = self._records.get(name)
        return record.description if record else ""

    def create(self, name: str, action_names: List[str]) -> str:
        candidate = unique_name(name, self.sequences, "sequence")
        self.sequences[candidate] = list(action_names)
        self._save()
        return candidate

    def rename(self, old: str, new: str) -> str:
        """Renames a sequence and returns the name it has now (old when nothing changed).

        Raises:
            ValueError: Another sequence already has the new name.
        """
        new = new.strip()
        if old not in self.sequences or not new or new == old:
            return old
        self._refuse_while_running(old, "renamed")
        if new in self.sequences:
            raise ValueError(f"A sequence named {new} already exists")
        self.sequences = OrderedDict((new if n == old else n, steps) for n, steps in self.sequences.items())
        if old in self._records:
            self._records[new] = self._records.pop(old)
        self._edited(old)
        self._save()
        return new

    def add_steps(self, name: str, action_names: List[str]) -> None:
        """Appends actions to a sequence (req 14: from the Actions panel or the Add action picker)."""
        if name in self.sequences:
            self.sequences[name].extend(action_names)
            self._edited(name)
            self._save()

    def to_action(self, name: str) -> str:
        """Req 14 "Add to Actions Panel": a sequence operation that runs this sequence's actions."""
        op = {"type": "sequence", "sequence_name": name, "action_names": list(self.sequences.get(name, []))}
        return self._actions.add(name, [op]).name

    def delete(self, name: str) -> None:
        """Raises ValueError while that sequence is running."""
        self._refuse_while_running(name, "deleted")
        self.sequences.pop(name, None)
        self._edited(name)
        self._save()

    def move_step(self, name: str, index: int, delta: int) -> None:
        steps = self.sequences.get(name)
        if not steps or not 0 <= index < len(steps):
            return
        j = max(0, min(len(steps) - 1, index + delta))
        steps[index], steps[j] = steps[j], steps[index]
        self._edited(name)
        self._save()

    def remove_step(self, name: str, index: int) -> None:
        steps = self.sequences.get(name)
        if steps and 0 <= index < len(steps):
            steps.pop(index)
            self._edited(name)
            self._save()

    # ---- running ---------------------------------------------------------------------------------

    def plan(self, name: str, wire: bool = False) -> Tuple[List[Step], List[Dict[str, Any]]]:
        """Steps (one per action) and the operations, with req 14's skip rules applied. wire=True gives the ops as
        sent (core/wire_ops.py: tagged with the action, custom-function code copied in) and may raise WireError."""
        steps: List[Step] = []
        ops: List[Dict[str, Any]] = []
        for action_name in self.sequences.get(name, []):
            action = self._actions.get(action_name)
            if action is None:
                steps.append(Step(action_name, "missing", "Action not found · skipped", "missing"))
            elif not action.enabled:
                steps.append(Step(action_name, main_kind(action.operations),
                                  "Disabled · skipped", "skipped"))
            else:
                action_ops = self._actions.wire_ops(action_name) if wire else action.operations
                steps.append(Step(action_name, main_kind(action.operations), summarize_ops(action.operations),
                                  first_op=len(ops), op_count=len(action_ops)))
                ops.extend(action_ops)
        return steps, ops

    def preview(self, name: str) -> List[Step]:
        return self.plan(name)[0]

    def run(self, name: str) -> Call:
        """Runs the sequence's enabled actions as one batch. Refused (BUSY) while a sequence runs."""
        if self.current is not None and self.current.running:   # e.g. Run double-clicked
            return Call.failed(ApiError(ErrorCode.BUSY, f"Sequence {self.current.name} is already running"))
        try:
            steps, ops = self.plan(name, wire=True)
        except WireError as exc:
            error = ApiError(ErrorCode.INVALID_PARAMS, str(exc))
            self.console.emit("error", f"✗ {exc}")
            self._errors.present(error, f"Sequence {name}")
            return Call.failed(error)
        self.console.emit("info", f"▶ Sequence {name}")
        for step in steps:
            if step.state == "missing":
                self._log.warning(f"Sequence {name}: action '{step.title}' not found, skipped")
                self.console.emit("warning", f"  ! {step.title}: not found, skipped")
            elif step.state == "skipped":
                self._log.info(f"Sequence {name}: action '{step.title}' is disabled, skipped")
                self.console.emit("info", f"  – {step.title}: disabled, skipped")
        if not ops:
            self.console.emit("error", "✗ No enabled actions to run")
            error = ApiError(ErrorCode.INVALID_PARAMS, "No enabled actions to run")
            self._errors.present(error, f"Sequence {name}")
            return Call.failed(error)

        self.current = SequenceRun(name, steps, running=True, message="Starting…")
        self.progress.emit()
        position = self._state.position

        def started(activity_id: str) -> None:
            if self.current:
                self.current.activity_id = activity_id
                self._activities.follow(activity_id, self._progress, self._finished, position=position)
                if self.current.abort_requested:   # the user pressed Abort while this reply was on its way
                    self._gateway.abort_activity(activity_id)

        def failed(error: ApiError) -> None:
            if self.current:
                self.current.running = False
                self.current.message = "Couldn't start"
            self._errors.present(error, f"Run {name}")
            self.progress.emit()

        return self._gateway.run_sequence(position, ops, True).then(started, failed)

    def abort(self) -> None:
        """Aborts the running sequence. Before the station has given it an id, the abort is remembered and sent as
        soon as it does (it was dropped before)."""
        run = self.current
        if run is None or not run.running:
            return
        run.message = "Aborting…"
        if run.activity_id:
            self._gateway.abort_activity(run.activity_id)
        else:
            run.abort_requested = True
        self.progress.emit()

    def generate_code(self, name: str) -> str:
        enabled = [n for n in self.sequences.get(name, []) if (a := self._actions.get(n)) and a.enabled]
        return self._actions.generate_code(enabled)

    def _progress(self, event: ActivityProgress) -> None:
        """Progress is per operation; the step that owns the operation becomes the running one."""
        run = self.current
        if run is None:
            return
        now, op_index = self._clock(), event.step - 1
        for step in run.steps:
            if step.owns(op_index):
                if step.state != "running":
                    step.state, step.started = "running", now
                    self.console.emit("info", f"  → {step.title}")
                run.message = f"{step.title}: {event.message}…"
            elif step.runnable and step.first_op + step.op_count <= op_index and step.state == "running":
                step.state, step.duration = "done", now - (step.started or now)
        self.progress.emit()

    def _finished(self, event: ActivityFinished) -> None:
        run = self.current
        if run is None:
            return
        now = self._clock()
        for step in run.steps:
            if step.state == "running":
                step.state = "done" if event.ok else "failed"
                step.duration = now - (step.started or now)
        run.running, run.ok = False, event.ok
        self.last_run[run.name] = now
        summary = self._summary(run)
        if not event.ok and event.error:
            run.message = event.error.message
            self.console.emit("error", f"✗ {run.name}: {event.error.message}")
            self._errors.present(event.error, f"Sequence {run.name}")
        elif not event.ok:   # failed without saying why
            run.message = "Failed"
            self.console.emit("error", f"✗ {run.name} failed · {summary}")
            self._log.error(f"Sequence {run.name} failed · {summary}")
        else:
            run.message = f"Finished · {summary}"
            self.console.emit("success", f"✓ {run.name} finished · {summary}")
            self._log.success(f"Sequence {run.name} finished · {summary}")
        self.progress.emit()

    @staticmethod
    def _summary(run: SequenceRun) -> str:
        ran = sum(1 for s in run.steps if s.state == "done")
        skipped = sum(1 for s in run.steps if s.state in ("skipped", "missing"))
        return f"{ran} action(s) done" + (f", {skipped} skipped" if skipped else "")

    def _refuse_while_running(self, name: str, done: str) -> None:
        """The page finds a run's progress and its Abort button by the sequence's name, so renaming or deleting
        the running sequence hid both while it went on running on the DUT."""
        if self.current is not None and self.current.running and self.current.name == name:
            raise ValueError(f"Sequence {name} is running; it can be {done} once it has finished or been aborted")

    def _edited(self, name: str) -> None:
        """A finished run of this sequence no longer matches its steps: show the edited steps instead."""
        if self.current is not None and self.current.name == name and not self.current.running:
            self.current = None

    def _save(self) -> None:
        self._records = OrderedDict(
            (name, SequenceRecord(list(steps), self._records.get(name, SequenceRecord()).description))
            for name, steps in self.sequences.items())
        self._store.save(write_sequences(self._records))
        self.changed.emit()
