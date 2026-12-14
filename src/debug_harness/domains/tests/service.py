"""TestsService: the workspace's instances, the one being looked at, its XML as edited, and running it.

Run Test runs the current instance in the open session; Run once runs it with the Setup configuration in a
session of its own (set-up, run, cleanup). Either way the edited XML is saved first ("Changes are saved
automatically before execution"); a file with problems isn't run. The station then resolves it into a plan,
which a popup over the page shows for the user to start (H-RUN-5). Editing the instance, or the configuration of a
one-shot plan, after that means it has to be resolved again (H-RUN-6).

The XML is checked with the shared library a moment after the user stops typing, and again before it's saved
(H-XML-2): a file with errors isn't saved or run, and its edits stay in the editor.

The editor works in "\n" line endings, whatever the file has; saving writes the file's own line endings back
(H-XML-3), so a Windows file isn't shown as edited when it's opened, nor rewritten when it's saved.

Saving and resolving are station calls: if no answer comes within ANSWER_TIMEOUT_MS (the link dropped and no
error reached us), the attempt is given up, so Run Test doesn't stay disabled for good. A late answer to a
given-up attempt is ignored.
"""

from __future__ import annotations

import hashlib

from typing import Callable, Dict, List, Optional, Tuple

from bench_kit.observable import Event
from bench_kit.scheduler import Scheduler
from debug_harness.core import sequence_doc
from debug_harness.core.instance_check import instance_issues
from debug_harness.domains.run.service import Activity, Proposal, RunService
from debug_harness.domains.setup.service import ConfigService
from debug_harness.gateway.port import TestsPort, WorkspacePort
from debug_harness.models.config import HarnessConfig
from debug_harness.models.tests import (UNCHANGED_FILE, InstanceFile, InstanceHash, InstanceSummary, Issue, Plan,
                                        Workspace)
from debug_harness.state.station import StationState
from debug_harness.state.status import StatusLine
from station_client.timers import Handle
from station_protocol.errors import ApiError
from test_sequence import ArrayOfTestSequence

ANSWER_TIMEOUT_MS = 30_000
# why a run can't be made without a configuration for its condition: Run once uses Setup's; a run in the session
# uses the session's, which the station is asked for when this window didn't open it (SessionService)
NO_CONDITION = {True: "Fix the configuration on Setup first",
                False: "The open session's configuration hasn't arrived from the station yet: try again in a moment"}
CHECK_PAUSE_MS = 300       # check the XML once typing pauses this long


class TestsService:
    __test__ = False   # not a pytest test class

    def __init__(self, workspace: WorkspacePort, tests: TestsPort, config: ConfigService, runs: RunService,
                 state: StationState, status: StatusLine, scheduler: Scheduler) -> None:
        self.changed = Event()
        self._scheduler = scheduler
        self._attempt = 0                  # which save-and-run is current; answers to older ones are dropped
        self._watchdog: Optional[Handle] = None
        self._pending_check: Optional[Handle] = None
        self._workspace = workspace
        self._tests = tests
        self._config = config
        self._runs = runs
        self._state = state
        self._status = status
        self.root = ""
        self.workspace_issues: Tuple[Issue, ...] = ()
        self.instances: List[InstanceSummary] = []
        self.loading = False
        self.current: Optional[InstanceSummary] = None
        self.saved_text = ""           # the file as last read or saved
        self.text = ""                 # as edited
        self.saved_sha = ""            # the SHA-256 of the file the edits are based on (H-XML-4)
        self.newline = "\n"            # the file's line ending, written back on save (H-XML-3)
        self.issues: Tuple[Issue, ...] = ()
        self.reading = ""              # the instance whose file is being read, or ""
        self.read_error = ""
        self.conflict = False          # the file changed on disk since it was read: reload or overwrite
        self.disk_sha = ""             # the file's SHA-256 on disk, when there's a conflict
        self._drafts: Dict[str, Tuple[str, str]] = {}    # unsaved edits of other instances: name -> (text, base SHA)
        self.busy = False              # saving or resolving before a run
        self.missing = ""              # a remembered instance the workspace no longer has (H-CFG-6)
        config.instance_loaded.connect(self._select_remembered)

    @property
    def edited(self) -> bool:
        return self.text != self.saved_text

    def unsaved_names(self) -> List[str]:
        """The instances with edits that aren't saved: the one shown and any left with edits."""
        shown = [self.current.name] if self.current is not None and self.editable and self.edited else []
        return shown + sorted(n for n in self._drafts if n not in shown)

    def load(self) -> None:
        self.loading = True
        self.changed.emit()

        def got(workspace: Workspace) -> None:
            self.loading, self.root, self.workspace_issues = False, workspace.root, workspace.issues
            self.instances = sorted(workspace.instances, key=lambda i: (i.suite, i.group, i.test_class, i.name))
            self.changed.emit()     # the Tests page shows the root and the instances: no status message
            if self.current is None and self._config.last_instance:
                self._select_remembered(self._config.last_instance)

        def failed(error: ApiError) -> None:
            self.loading = False
            self._status.set(f"Couldn't list the tests: {error.message}")
            self.changed.emit()

        self._workspace.list_tests().then(got, failed)

    def select(self, name: str) -> None:
        """Shows another instance. Unsaved edits to the one left are kept, not dropped (H-XML-4): coming back shows
        them again, still based on the file as it was read then."""
        found = next((i for i in self.instances if i.name == name), None)
        if found is None or found == self.current:
            return
        self.missing = ""
        self._config.remember_instance(name)
        self._keep_edits()
        self._cancel_check()
        self.current, self.text, self.saved_text, self.saved_sha, self.issues = found, "", "", "", ()
        self.conflict = False
        self._read(found)

    def _select_remembered(self, name: str) -> None:
        """Shows the remembered instance if the workspace still has it; otherwise says it's missing, and shows
        nothing as selected (H-CFG-6)."""
        if any(i.name == name for i in self.instances):
            self.select(name)
        elif self.instances or not self.loading:
            self.missing = name
            self._status.set(f"The last instance, {name}, isn't in the workspace any more")
            self.changed.emit()

    def reload(self) -> None:
        """The file as it is now, dropping this instance's edits (chosen after a conflict)."""
        current = self.current
        if current is None or self.busy:
            return
        self._drafts.pop(current.name, None)
        self._cancel_check()
        self.text, self.saved_text, self.saved_sha, self.conflict = "", "", "", False
        self._read(current)

    def _keep_edits(self) -> None:
        current = self.current
        if current is not None and self.reading == "" and self.read_error == "":
            if self.edited:
                self._drafts[current.name] = (self.text, self.saved_sha)
            else:
                self._drafts.pop(current.name, None)

    def _read(self, found: InstanceSummary) -> None:
        self.reading, self.read_error = found.name, ""
        self.changed.emit()

        def got(file: InstanceFile) -> None:
            if self.current is not found:
                return
            self.reading = ""
            self.newline = line_ending(file.text)
            self.saved_text, self.saved_sha, self.issues = as_lf(file.text), file.sha256, file.issues
            self.text = self.saved_text
            draft = self._drafts.pop(found.name, None)
            if draft is not None:
                # the edits stay based on the file as first read: if it changed since, saving says so
                self.text, self.saved_sha = draft
                self.issues = instance_issues(found.name, self.text)   # the file's problems aren't the edits'
            self.changed.emit()

        def failed(error: ApiError) -> None:
            if self.current is not found:
                return
            self.reading, self.read_error = "", f"Couldn't read {found.name}: {error.message}"
            self._status.set(self.read_error)
            self.changed.emit()

        self._workspace.read_instance(found.name).then(got, failed)

    @property
    def editable(self) -> bool:
        """The text shown is the file's (or its edits): not still being read, nor failed to read."""
        return self.current is not None and self.reading == "" and self.read_error == ""

    def edit(self, text: str) -> None:
        if self.editable and not self.conflict and text != self.text:
            self.text = text
            self._cancel_check()
            self._pending_check = self._scheduler.later(CHECK_PAUSE_MS, self._check)
            self.changed.emit()

    def _check(self) -> None:
        """The edited XML's problems, from the library, replacing what was shown (H-XML-2)."""
        self._cancel_check()
        if self.current is not None and self.editable:
            self.issues = instance_issues(self.current.name, self.text)
            self.changed.emit()

    def _cancel_check(self) -> None:
        if self._pending_check is not None:
            self._pending_check.cancel()
            self._pending_check = None

    def revert(self) -> None:
        self.edit(self.saved_text)

    def overwrite(self) -> None:
        """Saves the edits over a file that changed on disk since it was read (chosen after a conflict)."""
        current = self.current
        if current is None or not self.conflict or self.busy:
            return
        self.saved_sha, self.conflict = self.disk_sha, False
        self._save_then(lambda _inst, _text: self._status.set(f"Saved {current.name}"))

    # ---- running -------------------------------------------------------------------------------------------

    def condition_config(self, once: bool) -> Optional[HarnessConfig]:
        """The configuration whose one condition a run sends (H-RUN-3): Setup's for a one-shot run; for a run in
        the session, the one the session was opened with (Setup's for a session another window opened)."""
        return self._config.config if once else (self._state.session_config or self._config.config)

    def run_test(self) -> None:
        """Run Test: the current instance, in the open session, as a sequence of that one instance."""
        self._run_current(once=False)

    def run_once(self) -> None:
        """Run once: the current instance with the Setup configuration, in a session of its own."""
        self._run_current(once=True)

    def _run_current(self, once: bool) -> None:
        config = self.condition_config(once)
        if config is None:
            self._status.set(NO_CONDITION[once])
            return
        position = config.position if once else self._state.position
        shown = self._runs.current     # what the run bar shows at the click
        self._save_then(lambda inst, text: self._resolve_then_propose(
            sequence_doc.single(inst, position, self.root, config), {inst.name: text}, config if once else None,
            inst.test_class, "Tests", shown=shown))

    def run_sequence(self, sequence: ArrayOfTestSequence, label: str, once: bool,
                     also_stale: Optional[Callable[[], str]] = None) -> None:
        """Run Sequence (in the open session) or Run once of a sequence, as sequence_doc.for_run built it with
        condition_config(once). The station decides from it what runs. Edits to its instances are saved first
        (H-XML-5): the one on the editor is saved here; one left with edits on Tests is refused until it's run or
        reverted there. `also_stale` says why the plan no longer matches the sequence, or ""."""
        names = _names(sequence)
        if not names:
            self._status.set("Add instances to the sequence first")
            return
        config = self._config.config if once else None
        if once and config is None:
            self._status.set("Fix the configuration on Setup first")
            return
        unsaved = next((n for n in names if n in self._drafts), None)
        if unsaved is not None:
            self._status.set(f"{unsaved} has edits that aren't saved: run or revert them on Tests first")
            return
        current = self.current
        shown = self._runs.current     # what the run bar shows at the click
        if current is not None and current.name in names and self.editable:
            self._save_then(lambda inst, text: self._resolve_then_propose(
                sequence, {inst.name: text}, config, label, "Sequences", also_stale, shown))
        elif not self.busy:
            self._resolve_then_propose(sequence, {}, config, label, "Sequences", also_stale, shown)

    def _save_then(self, then: Callable[[InstanceSummary, str], None]) -> None:
        """Saves the edited text, then runs `then` with the instance the user asked to run and the text saved. The station answers
        later, and the user may choose another instance meanwhile: everything below uses the instance captured
        here, and the editor's state changes only if it still shows that instance."""
        current = self.current
        if current is not None and self.conflict:
            self._status.set(f"{current.name} changed on disk since it was opened: reload it or overwrite it first")
            return
        if current is None or self.busy or not self.editable:
            return
        if self.edited or self._pending_check is not None:
            self._check()      # what's about to be saved, not what was there a moment ago
        if has_errors(self.issues):
            self._status.set(f"{current.name} has problems: fix them first")
            return
        self._attempt += 1
        attempt = self._attempt
        self.busy = True
        self._watchdog = self._scheduler.later(ANSWER_TIMEOUT_MS, lambda: self._give_up(attempt))
        self.changed.emit()
        if not self.edited:
            self._end_attempt()
            then(current, self.text)
            return
        text = self.text
        on_disk = with_line_ending(text, self.newline)

        def saved(file: InstanceFile) -> None:
            if attempt != self._attempt:
                return    # given up on: the user was told, and may have started again
            if self.current is current:
                self.saved_text, self.saved_sha = text, file.sha256
                if self.text == text:
                    self.issues = file.issues     # otherwise the newer edits' own check stands
            else:
                draft = self._drafts.get(current.name)
                if draft is not None and draft[0] == text:
                    del self._drafts[current.name]
                elif draft is not None:   # edited again before the save landed: keep those, based on this save
                    self._drafts[current.name] = (draft[0], file.sha256)
            if has_errors(file.issues):
                self._stop(f"Saved {current.name}, but it has problems: fix them first")
                return
            self._end_attempt()
            self.changed.emit()
            then(current, text)

        def failed(error: ApiError) -> None:
            if attempt != self._attempt:
                return
            if UNCHANGED_FILE in error.data.get("missing", ()) and self.current is current:
                disk_sha = str(error.data.get("sha256", ""))
                if disk_sha == hashlib.sha256(on_disk.encode("utf-8")).hexdigest():
                    # the file already holds these edits (a save we gave up on landed): nothing to choose; the
                    # instance's problems come with the next read, so run only from a fresh click
                    self.saved_text, self.saved_sha = text, disk_sha
                    self._stop(f"{current.name} was already saved: run it again")
                    return
                self.conflict, self.disk_sha = True, disk_sha
                self._stop(f"{current.name} changed on disk since it was opened: reload it or overwrite it")
                return
            self._stop(f"Couldn't save {current.name}: {error.message}")

        self._workspace.save_instance(current.name, on_disk, self.saved_sha).then(saved, failed)

    def _resolve_then_propose(self, sequence: ArrayOfTestSequence, texts: Dict[str, str],
                              config: Optional[HarnessConfig], label: str, where: str,
                              also_stale: Optional[Callable[[], str]] = None,
                              shown: Optional[Activity] = None) -> None:
        """No config: a plan for the open session. A config: a one-shot plan. `texts` holds an instance as just
        saved; the others had no edits. The plan holds that content, so editing any of them afterwards makes the
        plan stale; `where` is the page to run it again from. `shown` is what the run bar showed at the click
        (before any save): if another activity takes its place meanwhile, the plan isn't shown."""
        kind = "run" if config is None else "run_once"
        # a one-shot run is for the position in its config, even if the window's position changed meanwhile
        position = self._state.position if config is None else config.position
        session = self._state.session_id(position)   # the session asked for, not the one open at the answer
        names = _names(sequence)
        # the file the editor read or saved, if it's in the sequence: the station refuses it if it changed since
        read = self.current
        hashes = ([InstanceHash(read.name, self.saved_sha)]
                  if read is not None and read.name in names and self.saved_sha else [])
        self._attempt += 1
        attempt = self._attempt
        self.busy = True
        self._watchdog = self._scheduler.later(ANSWER_TIMEOUT_MS, lambda: self._give_up(attempt))
        self.changed.emit()

        def resolved(plan: Plan) -> None:
            if attempt != self._attempt:
                return
            self._end_attempt()
            if self._runs.current is not shown:
                # an activity started meanwhile (Close Session, say): its outcome stays in the run bar
                self._status.set("The plan wasn't shown: another activity started while it was made")
                self.changed.emit()
                return
            title = f"Run of {label}" if kind == "run" else f"Run once of {label}"
            start = self._tests.run if kind == "run" else self._tests.run_once

            def stale() -> str:
                return (self._stale(names, texts, config, position, session, where)
                        or (also_stale() if also_stale is not None else ""))

            self._runs.propose(Proposal(Activity(kind, title, plan), lambda: start(plan.plan_id), stale, where))
            self._status.set(f"{title}: check the plan, then start it" if plan.runnable
                             else f"{title} can't start: the plan has problems")
            self.changed.emit()

        self._tests.resolve(sequence, hashes, position, config).then(
            resolved, lambda e: self._stop(f"Can't run: {e.message}", attempt))

    def _stale(self, names: List[str], texts: Dict[str, str], config: Optional[HarnessConfig], position: int,
               session: str, where: str) -> str:
        """Why a plan made from these instances (as `texts`, or unedited) and `config`, for a one-shot plan, or in
        the session open at `position` then, for a session plan, no longer matches what the user has; "" when it
        still does."""
        again = f"run it again from {where}"
        for name in names:
            shown = self.current is not None and self.current.name == name and self.editable
            if name in texts:
                now = self.text if shown else self._drafts.get(name, (texts[name], ""))[0]
                changed = now != texts[name]
            else:
                changed = (shown and self.edited) or name in self._drafts
            if changed:
                return f"{name} changed since this plan was made: {again}"
        if config is None and position != self._state.position:
            return f"This plan is for position {position}: {again}"
        if config is None and self._state.session_id(position) != session:
            return f"The session this plan was made in has ended: {again}"
        if config is not None and self._config.config != config:
            return f"The configuration changed since this plan was made: {again}"
        return ""

    def stop(self) -> None:
        """Shutting down: no answer is waited for any more."""
        self._attempt += 1
        self._end_attempt()
        self._cancel_check()

    def _give_up(self, attempt: int) -> None:
        if attempt == self._attempt and self.busy:
            self._attempt += 1
            self._stop("The station didn't answer: try again")

    def _end_attempt(self) -> None:
        self.busy = False
        if self._watchdog is not None:
            self._watchdog.cancel()
            self._watchdog = None

    def _stop(self, message: str, attempt: Optional[int] = None) -> None:
        if attempt is not None and attempt != self._attempt:
            return
        self._end_attempt()
        self._status.set(message)
        self.changed.emit()


def has_errors(issues: Tuple[Issue, ...]) -> bool:
    """Warnings and notes don't stop a run: only errors do (as Plan.runnable)."""
    return any(issue.severity == "error" for issue in issues)


def issues_by_line(issues: Tuple[Issue, ...]) -> Dict[int, List[str]]:
    lines: Dict[int, List[str]] = {}
    for issue in issues:
        lines.setdefault(issue.line, []).append(issue.message)
    return lines


def line_ending(text: str) -> str:
    """The file's line ending: Windows' when its first line ends with one."""
    first = text.find("\n")
    return "\r\n" if first > 0 and text[first - 1] == "\r" else "\n"


def as_lf(text: str) -> str:
    return text.replace("\r\n", "\n")


def with_line_ending(text: str, newline: str) -> str:
    return text if newline == "\n" else as_lf(text).replace("\n", newline)


def _names(sequence: ArrayOfTestSequence) -> List[str]:
    """The instances the sequence runs (selected, in a selected group), once each, in order: their edits are saved
    first and make a plan stale. One the file lists but doesn't run can keep unsaved edits: it isn't sent to run.
    (The station still expands the sequence into the plan itself.)"""
    names: List[str] = []
    for test_sequence in sequence.sequences:
        for group in test_sequence.groups:
            if group.is_selected:
                names += [i.name for i in group.instances if i.selected and i.name not in names]
    return names
