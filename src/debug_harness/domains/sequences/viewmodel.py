"""SequencesViewModel: the saved sequences, the instance tree to add from, the open sequence's run order, and Run
Sequence / Run once (H-SEQ-2, H-RUN-1). The selected entry's XML is the Tests page's editor (app.tests): one
instance is current in both pages."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set, Tuple

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from bench_kit.qt.shims import pyqtProperty
from bench_kit.qt.viewmodel import BaseViewModel, DictListModel, qprop
from debug_harness.core import states, test_tree
from debug_harness.core.sequence_doc import CONDITION_PRESET, file_conditions
from debug_harness.domains.sequences.service import SequencesService
from debug_harness.domains.setup.service import ConfigService
from debug_harness.domains.shell.situation import situation
from debug_harness.domains.tests.service import TestsService
from debug_harness.state.station import StationState

TREE_ROLES = ["key", "label", "depth", "folder", "expanded", "current", "count", "picked"]
ENTRY_ROLES = ["number", "test", "instance", "description", "runs", "problem", "selected"]


class SequencesViewModel(BaseViewModel):
    __test__ = False
    changed = pyqtSignal()

    def __init__(self, sequences: SequencesService, tests: TestsService, config: ConfigService, state: StationState,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._sequences = sequences
        self._tests = tests
        self._config = config
        self._state = state
        self._expanded: Set[str] = set()
        self._picked: List[str] = []
        self._tree = DictListModel(TREE_ROLES, self)
        self._entries = DictListModel(ENTRY_ROLES, self)
        self._names: List[str] = []
        self._current_name = ""
        self._has_sequence = False
        self._picked_count = 0
        self._selected_index = -1
        self._selected_instance = ""
        self._selected_missing = False
        self._can_remove = self._can_move_up = self._can_move_down = self._can_clear = False
        self._count_text = ""
        self._problem_text = ""
        self._file_problems = ""
        self._condition_text = ""
        self._file_condition = ""
        self._can_run_sequence = self._can_run_once = False
        self._xml_popped_out = False
        self._run_sequence_why = self._run_once_why = ""
        self._busy = False
        self._dialog = ""          # new | saveAs | delete | ""
        self._dialog_error = ""
        for source in (sequences.changed, tests.changed, config.changed, state.changed):
            source.connect(self._refresh)
        self._refresh()

    names = qprop("QVariantList", "_names", changed)
    currentName = qprop(str, "_current_name", changed)
    hasSequence = qprop(bool, "_has_sequence", changed)
    pickedCount = qprop(int, "_picked_count", changed)
    selectedIndex = qprop(int, "_selected_index", changed)
    selectedInstance = qprop(str, "_selected_instance", changed)   # the selected entry's instance, "" for none
    selectedMissing = qprop(bool, "_selected_missing", changed)    # the workspace (as listed) doesn't have it
    canRemove = qprop(bool, "_can_remove", changed)
    canMoveUp = qprop(bool, "_can_move_up", changed)
    canMoveDown = qprop(bool, "_can_move_down", changed)
    canClear = qprop(bool, "_can_clear", changed)
    countText = qprop(str, "_count_text", changed)            # "3 instances · 2 run"
    problemText = qprop(str, "_problem_text", changed)        # "1 problem"
    fileProblems = qprop(str, "_file_problems", changed)      # problems that aren't one entry's
    conditionText = qprop(str, "_condition_text", changed)    # the condition a run uses: the configuration's
    fileCondition = qprop(str, "_file_condition", changed)    # the file's own, kept but not used (Q-24)
    canRunSequence = qprop(bool, "_can_run_sequence", changed)
    runSequenceWhy = qprop(str, "_run_sequence_why", changed)
    canRunOnce = qprop(bool, "_can_run_once", changed)
    xmlPoppedOut = qprop(bool, "_xml_popped_out", changed)    # the XML is in its own window
    runOnceWhy = qprop(str, "_run_once_why", changed)
    busy = qprop(bool, "_busy", changed)
    dialog = qprop(str, "_dialog", changed)
    dialogError = qprop(str, "_dialog_error", changed)

    @pyqtProperty(QObject, constant=True)
    def tree(self) -> QObject:
        return self._tree

    @pyqtProperty(QObject, constant=True)
    def entries(self) -> QObject:
        return self._entries

    def _refresh(self) -> None:
        q = self._sequences
        known = {i.name for i in self._tests.instances}
        self._picked = [n for n in self._picked if n in known]
        rows: List[Dict[str, Any]] = test_tree.rows(self._tests.instances, self._expanded, "")
        for row in rows:
            row["picked"] = not row["folder"] and row["key"] in self._picked
        self._tree.set_items(rows)
        entries = []
        for number, entry in enumerate(q.entries):
            problems = q.problems.get(number, [])
            entries.append({
                "number": number + 1, "test": entry.instance.test_class or entry.instance.test_type,
                "instance": entry.instance.name, "description": entry.instance.description,
                "runs": q.runs(entry), "problem": "; ".join(problems), "selected": number == q.selected})
        self._entries.set_items(entries)
        count = sum(len(p) for p in q.problems.values()) + len(q.file_problems)
        running = len(q.to_run)
        runs_text = "" if running == len(q.entries) else f" · {running} run"
        s = situation(self._state, self._config)
        in_session, once = self._why(states.can_run_in_session(s)), self._why(states.can_run_once(s))
        config = self._state.session_config or self._config.config
        chamber = config.chamber if config else None
        condition = ("" if chamber is None else
                     f"Runs at {chamber.temperature_c:g} °C (simulated chamber), from the configuration"
                     if chamber.simulated else
                     f"Runs at {chamber.temperature_c:g} °C, soak {chamber.soak_min:g} min, from the configuration")
        table, preset = file_conditions(q.model, q.index) if q.model is not None else ("", "")
        rows_in_file = max(0, len(table.splitlines()) - 1)
        selected = q.selected
        self._update(
            names=list(q.names), current_name=q.name, has_sequence=q.model is not None,
            picked_count=len(self._picked), selected_index=selected,
            selected_instance=q.entries[selected].instance.name if selected >= 0 else "",
            selected_missing=(selected >= 0 and bool(known) and not self._tests.loading
                              and q.entries[selected].instance.name not in known),
            can_remove=selected >= 0, can_move_up=selected > 0,
            can_move_down=0 <= selected < len(q.entries) - 1, can_clear=bool(q.entries),
            count_text=("" if q.model is None else
                        "No instances yet: it's saved once it has one" if not q.entries else
                        f"{len(q.entries)} instance{'s' if len(q.entries) != 1 else ''}{runs_text}"),
            problem_text="" if not count else "1 problem" if count == 1 else f"{count} problems",
            file_problems="\n".join(q.file_problems), condition_text=condition,
            file_condition=(f"The file also has its own conditions ({preset or 'unnamed'}, {rows_in_file} "
                            f"row{'s' if rows_in_file != 1 else ''}). They're kept, but a run here uses the "
                            "configuration's condition." if rows_in_file and preset != CONDITION_PRESET else ""),
            can_run_sequence=in_session[0], run_sequence_why=in_session[1],
            can_run_once=once[0], run_once_why=once[1], busy=self._tests.busy)

    def _why(self, allowed: states.Allowed) -> Tuple[bool, str]:
        q = self._sequences
        if q.model is None:
            return False, "Make or open a sequence first"
        if not q.to_run:
            return False, "Add instances first" if not q.entries else "None of its instances is selected to run"
        if q.problems or q.file_problems:
            return False, "Fix the sequence's problems first"
        current = self._tests.current
        if self._tests.conflict and current is not None and current.name in q.to_run:
            return False, f"{current.name} changed on disk since it was opened: reload or overwrite it on Tests"
        if self._tests.busy:
            return False, "Saving and checking…"
        return allowed.ok, allowed.why_not

    # ---- the saved sequences ------------------------------------------------------------------------------

    @pyqtSlot(str)
    def openSequence(self, name: str) -> None:  # noqa: N802
        self._sequences.open(name)

    @pyqtSlot()
    def startNew(self) -> None:  # noqa: N802
        self._update(dialog="new", dialog_error="")

    @pyqtSlot()
    def startSaveAs(self) -> None:  # noqa: N802
        if self._sequences.model is not None:
            self._update(dialog="saveAs", dialog_error="")

    @pyqtSlot()
    def startDelete(self) -> None:  # noqa: N802
        if self._sequences.model is not None:
            self._update(dialog="delete", dialog_error="")

    @pyqtSlot(str)
    def confirmDialog(self, text: str) -> None:  # noqa: N802
        if self._dialog == "delete":
            self._sequences.delete()
            why = ""
        elif self._dialog == "new":
            why = self._sequences.new(text)
        elif self._dialog == "saveAs":
            why = self._sequences.save_as(text)
        else:
            return
        self._update(dialog="" if not why else self._dialog, dialog_error=why)

    @pyqtSlot()
    def cancelDialog(self) -> None:  # noqa: N802
        self._update(dialog="", dialog_error="")

    # ---- the tree -----------------------------------------------------------------------------------------

    @pyqtSlot(str)
    def toggle(self, key: str) -> None:
        """A folder row opens or closes; an instance row is picked for Add Selected, or unpicked."""
        if any(i.name == key for i in self._tests.instances):
            self._picked = [n for n in self._picked if n != key] if key in self._picked else self._picked + [key]
        else:
            self._expanded ^= {key}
        self._refresh()

    @pyqtSlot()
    def collapseAll(self) -> None:  # noqa: N802
        self._expanded = set()
        self._refresh()

    @pyqtSlot()
    def addPicked(self) -> None:  # noqa: N802
        """Adds the picked instances in the tree's order, after the selected entry."""
        order = [i.name for i in self._tests.instances if i.name in self._picked]
        if self._sequences.add(order):
            self._picked = []          # kept when they couldn't be added, to try again
        self._refresh()

    # ---- the run order ------------------------------------------------------------------------------------

    @pyqtSlot(int)
    def select(self, index: int) -> None:
        self._sequences.select(index)

    @pyqtSlot()
    def reselect(self) -> None:
        self._sequences.reselect()

    @pyqtSlot()
    def remove(self) -> None:
        self._sequences.remove(self._sequences.selected)

    @pyqtSlot()
    def moveUp(self) -> None:  # noqa: N802
        self._sequences.move(self._sequences.selected, -1)

    @pyqtSlot()
    def moveDown(self) -> None:  # noqa: N802
        self._sequences.move(self._sequences.selected, 1)

    @pyqtSlot()
    def clear(self) -> None:
        self._sequences.clear()

    @pyqtSlot()
    def runSequence(self) -> None:  # noqa: N802
        self._sequences.run(once=False)

    @pyqtSlot()
    def runOnce(self) -> None:  # noqa: N802
        self._sequences.run(once=True)

    @pyqtSlot()
    def popOutXml(self) -> None:  # noqa: N802
        self._update(xml_popped_out=True)

    @pyqtSlot()
    def dockXml(self) -> None:  # noqa: N802
        """The window closed: the XML is back on the page."""
        self._update(xml_popped_out=False)
