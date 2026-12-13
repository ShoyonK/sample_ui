"""TestsViewModel: the instance tree, the current instance's XML with its problems, and Run Test / Run once
(H-WS-2, H-UI-6, H-RUN-1)."""

from __future__ import annotations

from typing import List, Optional, Set, Tuple

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from bench_kit.qt.shims import pyqtProperty
from bench_kit.qt.highlighter import HighlighterHost, XmlHighlighter
from bench_kit.qt.viewmodel import BaseViewModel, DictListModel, qprop
from debug_harness.core import states, test_tree
from debug_harness.domains.setup.service import ConfigService
from debug_harness.domains.shell.situation import situation
from debug_harness.domains.tests.service import TestsService, has_errors
from debug_harness.state.station import StationState

TREE_ROLES = ["key", "label", "depth", "folder", "expanded", "current", "count"]
PROBLEM_ROLES = ["line", "message", "severity"]


class TestsViewModel(BaseViewModel):
    __test__ = False   # not a pytest test class
    changed = pyqtSignal()

    def __init__(self, tests: TestsService, config: ConfigService, state: StationState,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._tests = tests
        self._config = config
        self._highlighters = HighlighterHost(XmlHighlighter)   # the instance XML, coloured (H-XML-1)
        self._state = state
        self._expanded: Set[str] = set()
        self._tree = DictListModel(TREE_ROLES, self)
        self._problems = DictListModel(PROBLEM_ROLES, self)
        self._root = ""
        self._loading = False
        self._has_current = False
        self._current_name = ""
        self._current_meta = ""
        self._text = ""
        self._edited = False
        self._problem_text = ""
        self._problem_tone = "danger"
        self._error_lines: List[int] = []
        self._warning_lines: List[int] = []
        self._busy = False
        self._condition_text = ""
        self._editable = False
        self._editor_note = ""
        self._conflict = False
        self._missing_note = ""
        self._can_run_test = self._can_run_once = False
        self._run_test_why = self._run_once_why = ""
        for source in (tests.changed, config.changed, state.changed):
            source.connect(self._refresh)
        self._refresh()

    root = qprop(str, "_root", changed)
    loading = qprop(bool, "_loading", changed)
    hasCurrent = qprop(bool, "_has_current", changed)
    missingNote = qprop(str, "_missing_note", changed)    # the remembered instance is gone (H-CFG-6)
    currentName = qprop(str, "_current_name", changed)
    currentMeta = qprop(str, "_current_meta", changed)
    text = qprop(str, "_text", changed)
    edited = qprop(bool, "_edited", changed)
    problemText = qprop(str, "_problem_text", changed)
    problemTone = qprop(str, "_problem_tone", changed)     # danger with an error, warn with only warnings
    errorLines = qprop("QVariantList", "_error_lines", changed)      # marked in the editor's gutter (H-XML-2)
    warningLines = qprop("QVariantList", "_warning_lines", changed)
    editable = qprop(bool, "_editable", changed)
    editorNote = qprop(str, "_editor_note", changed)     # in the empty editor: reading, or why it couldn't
    conflict = qprop(bool, "_conflict", changed)         # the file changed on disk: Reload or Overwrite
    busy = qprop(bool, "_busy", changed)
    conditionText = qprop(str, "_condition_text", changed)
    canRunTest = qprop(bool, "_can_run_test", changed)
    runTestWhy = qprop(str, "_run_test_why", changed)
    canRunOnce = qprop(bool, "_can_run_once", changed)
    runOnceWhy = qprop(str, "_run_once_why", changed)

    @pyqtProperty(QObject, constant=True)
    def tree(self) -> QObject:
        return self._tree

    @pyqtProperty(QObject, constant=True)
    def problems(self) -> QObject:
        return self._problems

    def _refresh(self) -> None:
        t = self._tests
        current = t.current
        self._tree.set_items(test_tree.rows(t.instances, self._expanded, current.name if current else ""))
        self._problems.set_items([{"line": i.line, "message": i.message, "severity": i.severity} for i in t.issues])
        errors = sorted({i.line for i in t.issues if i.severity == "error" and i.line > 0})
        warnings = sorted({i.line for i in t.issues if i.severity != "error" and i.line > 0} - set(errors))
        s = situation(self._state, self._config)
        run_test = self._why(states.can_run_in_session(s))
        run_once = self._why(states.can_run_once(s))
        # Run Test uses the open session's config, pinned when it opened; Run once uses Setup's
        pinned = self._state.session_config
        config = pinned or self._config.config
        chamber = config.chamber if config else None
        source = "from the open session" if pinned else "from Setup"
        condition = ("" if chamber is None else
                     f"At {chamber.temperature_c:g} °C (simulated chamber), {source}" if chamber.simulated else
                     f"At {chamber.temperature_c:g} °C, soak {chamber.soak_min:g} min, {source}")
        count = len(t.issues)
        self._update(
            root=t.root, loading=t.loading, has_current=current is not None,
            missing_note=(f"The last instance, {t.missing}, isn't in the workspace any more. Choose another."
                          if t.missing else ""),
            current_name=current.name if current else "",
            current_meta=(f"{current.test_class} · DUT {current.dut_name} · {current.path}" if current else ""),
            text=t.text, edited=t.edited, busy=t.busy, condition_text=condition,
            editable=t.editable and not t.conflict, conflict=t.conflict,
            editor_note=("Reading the file…" if t.reading else t.read_error),
            problem_text="" if not count else "1 problem" if count == 1 else f"{count} problems",
            problem_tone="danger" if has_errors(t.issues) else "warn", error_lines=errors, warning_lines=warnings,
            can_run_test=run_test[0], run_test_why=run_test[1], can_run_once=run_once[0], run_once_why=run_once[1])

    def _why(self, allowed: states.Allowed) -> Tuple[bool, str]:
        """An action's (enabled, reason) given the instance too: one is needed, without problems."""
        if self._tests.current is None:
            return False, "Choose an instance"
        if self._tests.busy:
            return False, "Saving and checking…"
        if self._tests.reading:
            return False, "Reading the file…"
        if self._tests.read_error:
            return False, self._tests.read_error
        if self._tests.conflict:
            return False, "Reload or overwrite the file first"
        return allowed.ok, allowed.why_not

    @pyqtSlot(str)
    def toggle(self, key: str) -> None:
        """A folder row: open or close it. An instance row: make it current."""
        if any(i.name == key for i in self._tests.instances):
            self._tests.select(key)
            return
        self._expanded ^= {key}
        self._refresh()

    @pyqtSlot(QObject, bool)
    def attachHighlighter(self, document: QObject, dark: bool) -> None:  # noqa: N802
        self._highlighters.attach(document, dark)

    @pyqtSlot()
    def collapseAll(self) -> None:  # noqa: N802
        self._expanded = set()
        self._refresh()

    @pyqtSlot(str)
    def editText(self, text: str) -> None:  # noqa: N802
        self._tests.edit(text)

    @pyqtSlot()
    def revert(self) -> None:
        self._tests.revert()

    @pyqtSlot()
    def runTest(self) -> None:  # noqa: N802
        self._tests.run_test()

    @pyqtSlot()
    def runOnce(self) -> None:  # noqa: N802
        self._tests.run_once()

    @pyqtSlot()
    def reload(self) -> None:
        self._tests.load()

    @pyqtSlot()
    def reloadFile(self) -> None:  # noqa: N802
        """After a conflict: the file as it is now; this instance's edits are dropped."""
        self._tests.reload()

    @pyqtSlot()
    def overwriteFile(self) -> None:  # noqa: N802
        """After a conflict: save the edits over the changed file."""
        self._tests.overwrite()
