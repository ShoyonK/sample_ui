"""SequencesService: the user's sequences and the one being edited (H-SEQ-1, H-SEQ-2), and running it (H-RUN-3).

A sequence is a framework sequence file in the harness's sequences folder, read and written through the
test_sequence library. Each change to the list is saved as it's made, as the configuration draft is, so there's
no unsaved sequence to lose. The schema needs at least one instance in a file, so an empty sequence isn't written:
a new one gets its file with its first instance, and one emptied keeps its last file until an instance is added
again. Only the list of one position's instances is edited; the rest of the file is kept.

Running sends the edited TestSequence, with the configuration's condition and without the file's own filters
(sequence_doc.for_run), through the Tests service, which saves the instance being edited first; the station
expands it into the plan (which instances run, in what order, with which overrides). Which entries run is shown
here as the file says it, as a guide: the plan is what runs.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Sequence, Tuple

from bench_kit.observable import Event
from debug_harness.core import sequence_doc
from debug_harness.core.sequence_doc import Entry
from debug_harness.domains.setup.service import ConfigService
from debug_harness.domains.tests.service import TestsService
from debug_harness.state.station import StationState
from debug_harness.state.status import StatusLine
from debug_harness.stores.files import NAME_RULE, HarnessFiles, StoreError, valid_name
from test_sequence import ArrayOfTestSequence, SequenceFileError, check
from test_sequence.model import DEPRECATED_LISTS

# what the file says that a harness run doesn't use: its own conditions and filters (H-RUN-3, Q-24)
_NOT_USED = re.compile(r"env-preset|\.(Include|Exclude|" + "|".join(DEPRECATED_LISTS) + r")\b")
_SEQUENCE = re.compile(r"^TestSequence\[(\d+)\]")
_INSTANCE = re.compile(r"^TestSequence\[(\d+)\]\.TestGroup\[(\d+)\]\.TestInstanceList\[(\d+)\]")


class SequencesService:
    def __init__(self, files: HarnessFiles, tests: TestsService, config: ConfigService, state: StationState,
                 status: StatusLine) -> None:
        self.changed = Event()
        self._files = files
        self._tests = tests
        self._config = config
        self._state = state
        self._status = status
        self.names: List[str] = files.sequence_names()
        self.name = ""                                 # the sequence open, "" for none
        self.model: Optional[ArrayOfTestSequence] = None
        self.index = 0                                 # which TestSequence in the file is edited
        self.entries: List[Entry] = []
        self.selected = -1                             # the entry whose XML is shown
        self.problems: Dict[int, List[str]] = {}       # entry index -> its problems
        self.file_problems: List[str] = []             # problems that aren't any one entry's
        self.unsaved = False                           # empty, so not written (the schema needs an instance)
        self._stamp = ""                               # the file's SHA-256 as last read or written here
        self._position = state.position
        tests.changed.connect(self._recheck_workspace)
        state.changed.connect(self._follow_position)

    # ---- the saved sequences ------------------------------------------------------------------------------

    def refresh(self) -> None:
        self.names = self._files.sequence_names()
        self.changed.emit()

    def open(self, name: str) -> None:
        """Opens a saved sequence; choosing the one open again reads it from disk again (after Clear, say)."""
        try:
            model = self._files.load_sequence(name)
        except StoreError as exc:
            self._status.set(str(exc))
            self.refresh()
            return
        self._show(name, model)

    def new(self, name: str) -> str:
        """Makes an empty sequence and opens it; the reason it can't, or ""."""
        name = name.strip()
        why = self._name_problem(name)
        if why:
            return why
        model = sequence_doc.new_sequence(name, self._state.position, self._tests.root, self._config.config)
        self._show(name, model)
        self.unsaved, self._stamp = True, ""
        self._status.set(f"Made {name}: it's saved once it has an instance")
        self.changed.emit()
        return ""

    def save_as(self, name: str) -> str:
        """Saves the open sequence under another name and opens that; the reason it can't, or ""."""
        name = name.strip()
        if self.model is None:
            return "Open a sequence first"
        if not self.entries:
            return "Add an instance first: a sequence file needs at least one"
        why = self._name_problem(name)
        if why:
            return why
        model = sequence_doc.with_conditions(sequence_doc.renamed(self.model, self.index, name), self.index,
                                             self._config.config)
        return self._save_new(name, model, f"Saved {name}")

    def delete(self) -> None:
        name = self.name
        if not name:
            return
        try:
            self._files.delete_sequence(name)    # nothing to delete for a new one never saved
        except (OSError, StoreError) as exc:
            self._status.set(f"Couldn't delete {name}: {exc}")
            return
        self._status.set(f"Deleted {name}")
        self.name, self.model, self.entries, self.selected, self.unsaved, self._stamp = "", None, [], -1, False, ""
        self.problems, self.file_problems = {}, []
        self.refresh()

    def _name_problem(self, name: str) -> str:
        if not valid_name(name):
            return NAME_RULE
        self.names = self._files.sequence_names()     # one added by another program since counts too
        if name.lower() in (n.lower() for n in [*self.names, self.name] if n):
            return f"There's already a sequence named {name}"
        return ""

    def _save_new(self, name: str, model: ArrayOfTestSequence, done: str) -> str:
        try:
            self._files.save_sequence(name, model)
        except SequenceFileError as exc:
            return f"Couldn't save {name}: {exc.issues[0].message if exc.issues else exc}"
        except (OSError, StoreError) as exc:
            return f"Couldn't save {name}: {exc}"
        self.names = self._files.sequence_names()
        self._show(name, model)
        self._status.set(done)
        return ""

    def _follow_position(self) -> None:
        """The window moved to another position: a file with a TestSequence per position shows that one's."""
        if self._state.position == self._position:
            return
        self._position = self._state.position
        if self.model is None or sequence_doc.sequence_index(self.model, self._position) == self.index:
            return
        if self.unsaved:
            # a list emptied here was never saved: the other position's list is shown as the file has it
            self.open(self.name)
            return
        stamp = self._stamp       # the file as read: a change on disk since is still noticed
        self._show(self.name, self.model)
        self._stamp = stamp

    def _show(self, name: str, model: ArrayOfTestSequence) -> None:
        self.name, self.model, self.unsaved = name, model, False
        self._stamp = self._files.sequence_stamp(name)
        self.index = sequence_doc.sequence_index(model, self._state.position)
        self.entries = sequence_doc.entries(model, self.index)
        self.selected = -1
        self._recheck()
        self.select(0 if self.entries else -1)
        self.changed.emit()

    # ---- editing the list ---------------------------------------------------------------------------------

    def add(self, names: Sequence[str]) -> bool:
        """Adds these instances after the selected entry (or at the end), in the order given; False if they
        couldn't be."""
        if self.model is None:
            self._status.set("Make or open a sequence first")
            return False
        known = {i.name: i for i in self._tests.instances}
        new = [n for n in names if n in known]
        if not new:
            return False
        at = self.selected + 1 if 0 <= self.selected < len(self.entries) else len(self.entries)
        before = self.entries[at - 1] if at > 0 else None
        added = [sequence_doc.new_entry(known[n], before) for n in new]
        return self._commit(self.entries[:at] + added + self.entries[at:], at + len(added) - 1)

    def remove(self, index: int) -> None:
        if 0 <= index < len(self.entries):
            items = self.entries[:index] + self.entries[index + 1:]
            self._commit(items, min(index, len(items) - 1))

    def move(self, index: int, delta: int) -> None:
        to = index + delta
        if 0 <= index < len(self.entries) and 0 <= to < len(self.entries):
            items = list(self.entries)
            items[index], items[to] = items[to], items[index]
            self._commit(items, to)

    def clear(self) -> None:
        if self.entries:
            self._commit([], -1)
            if self.unsaved and not self.entries:
                self._status.set(f"{self.name} isn't saved while it's empty: choose it again to get the saved "
                                 "list back")

    def _commit(self, items: List[Entry], selected: int) -> bool:
        """The list as edited, saved straight away (unless it's empty). If it can't be saved, nothing changes and
        it returns False."""
        assert self.model is not None
        if self._stamp_changed():
            if self._stamp:
                self._status.set(f"{self.name} changed on disk since it was opened: choose it again to read it, "
                                 "then make the change again")
            else:
                self._status.set(f"Another program saved a sequence named {self.name} meanwhile: choose it to "
                                 "read it, or make this one under another name")
                self.refresh()
            return False
        model = sequence_doc.with_entries(self.model, self.index, items)
        if items:
            model = sequence_doc.with_conditions(model, self.index, self._config.config)
        if not items:
            self.model, self.entries, self.unsaved = model, items, True
            self._status.set(f"{self.name} isn't saved while it's empty: a sequence file needs an instance")
            self._recheck()
            self.select(-1)
            self.changed.emit()
            return True
        try:
            self._files.save_sequence(self.name, model)
        except SequenceFileError as exc:
            self._status.set(f"Couldn't save {self.name}: {exc.issues[0].message if exc.issues else exc}")
            return False
        except (OSError, StoreError) as exc:
            self._status.set(f"Couldn't save {self.name}: {exc}")
            return False
        if self.unsaved:
            self._status.set(f"Saved {self.name}")
        self.model, self.entries, self.unsaved = model, items, False
        self._stamp = self._files.sequence_stamp(self.name)
        self.names = self._files.sequence_names()
        self._recheck()
        self.select(selected)
        self.changed.emit()
        return True

    def _stamp_changed(self) -> bool:
        """The file was changed by another program since it was read or written here: emptied here, it's still
        the file as read; a new one has none until another program makes one."""
        return self._files.sequence_stamp(self.name) != self._stamp

    def select(self, index: int) -> None:
        """Shows that entry's instance in the editor (the Tests page's current instance too)."""
        self.selected = index if 0 <= index < len(self.entries) else -1
        if self.selected >= 0:
            self._tests.select(self.entries[self.selected].instance.name)
        self.changed.emit()

    # ---- checking and running -----------------------------------------------------------------------------

    def runs(self, entry: Entry) -> bool:
        """Whether the runner runs it: selected, in a selected group."""
        return entry.instance.selected and entry.group.is_selected

    def reselect(self) -> None:
        """Back on the page: the editor shows the selected entry's instance again (Tests may have shown another)."""
        self.select(self.selected)

    def _recheck_workspace(self) -> None:
        if self.model is not None and not self._tests.loading:
            if 0 <= self.selected < len(self.entries) and self._tests.current is None:
                # opened before the workspace was listed: its instance can be shown now
                self._tests.select(self.entries[self.selected].instance.name)
            before = (self.problems, self.file_problems)
            self._recheck()
            if (self.problems, self.file_problems) != before:
                self.changed.emit()

    def _recheck(self) -> None:
        """The library's check of the file, without what a harness run doesn't use, and instances the workspace
        doesn't have, each on its entry."""
        self.problems, self.file_problems = {}, []
        if self.model is None:
            return
        first: Dict[Tuple[int, int], int] = {}       # (group, instance) in the edited TestSequence -> entry
        groups = self.model.sequences[self.index].groups if self.model.sequences else ()
        number = 0
        for gi, group in enumerate(groups):
            for ii, _ in enumerate(group.instances):
                first[gi, ii] = number
                number += 1
        for issue in check(self.model):
            if issue.severity == "info" or _NOT_USED.search(issue.path):
                continue
            other = _SEQUENCE.match(issue.path)
            if other and int(other.group(1)) != self.index:
                continue        # another position's: it isn't shown here and a run here doesn't send it
            found = _INSTANCE.match(issue.path)
            if found:
                entry = first.get((int(found.group(2)), int(found.group(3))))
                if entry is not None:
                    if self.runs(self.entries[entry]):    # one that doesn't run can't stop the run
                        self.problems.setdefault(entry, []).append(issue.message)
                    continue
            self.file_problems.append(issue.message)
        known = {i.name for i in self._tests.instances}
        if known:
            for number, entry in enumerate(self.entries):
                if self.runs(entry) and entry.instance.name not in known:
                    self.problems.setdefault(number, []).append("Not in the workspace")

    @property
    def to_run(self) -> List[str]:
        return [e.instance.name for e in self.entries if self.runs(e)]

    def run(self, once: bool) -> None:
        """Run Sequence (in the open session) or Run once."""
        if self.model is None:
            self._status.set("Make or open a sequence first")
            return
        if self.problems or self.file_problems:
            self._status.set(f"{self.name} has problems: fix them first")
            return
        sequence = self._for_run(once)
        if sequence is None:
            self._status.set("Fix the configuration on Setup first")
            return
        name = self.name
        self._tests.run_sequence(sequence, name, once, lambda: self._sequence_changed(name, once, sequence))

    def _for_run(self, once: bool) -> Optional[ArrayOfTestSequence]:
        """What a run of the open sequence sends now, or None without a configuration for its condition."""
        config = self._tests.condition_config(once)
        if self.model is None or not self.model.sequences or config is None:
            return None
        position = config.position if once else self._state.position
        return sequence_doc.for_run(self.model, self.index, position, config)

    def _sequence_changed(self, name: str, once: bool, planned: ArrayOfTestSequence) -> str:
        if self.name != name:
            return f"This plan is for {name}, and {self.name or 'no sequence'} is open now: run it again " \
                   "from Sequences"
        if self._for_run(once) != planned:
            return f"{name} changed since this plan was made: run it again from Sequences"
        return ""
