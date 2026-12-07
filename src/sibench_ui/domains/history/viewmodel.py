"""Operation history panel (req 9): filter, Ctrl/Shift selection, re-run, actions, JSON export, code."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from sibench_ui.core import codegen
from sibench_ui.domains.automation.recorder import ActionRecorder
from sibench_ui.domains.history.service import READ, WRITE, HistoryEntry, HistoryLog, code_ops, export_json
from sibench_ui.domains.registers.catalog import RegisterCatalog
from sibench_ui.domains.registers.service import RegisterService
from sibench_ui.gateway.call import Call
from sibench_ui.models.dialogs import PromptField, PromptRequest
from sibench_ui.shared.interactions import InteractionService, save_text
from sibench_ui.shared.qt import pyqtProperty
from sibench_ui.shared.selection import RowSelection
from sibench_ui.shared.viewmodel import BaseViewModel, DictListModel, clock_text, copy_to_clipboard, qprop


class HistoryViewModel(BaseViewModel):
    """The History panel: newest first, read/write filters, selection, re-run, actions, save, code."""

    changed = pyqtSignal()

    def __init__(self, history: HistoryLog, catalog: RegisterCatalog, registers: RegisterService,
                 actions: ActionRecorder, interactions: InteractionService, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._history = history
        self._catalog = catalog
        self._registers = registers
        self._actions = actions
        self._interactions = interactions
        self._model = DictListModel(["entryId", "time", "operation", "kind", "target", "valueText", "selected"], self)
        self._show_reads = True
        self._show_writes = True
        self._selection = RowSelection()
        history.changed.connect(self._rebuild)

    showReads = qprop(bool, "_show_reads", changed)
    showWrites = qprop(bool, "_show_writes", changed)

    @pyqtProperty(int, notify=changed)
    def selectedCount(self) -> int:  # noqa: N802
        return len(self._selection.selected)

    @pyqtProperty(QObject, constant=True)
    def model(self) -> DictListModel:
        return self._model

    def _rebuild(self) -> None:
        rows = []
        for e in reversed(self._history.entries):
            if (e.operation == READ and not self._show_reads) or (e.operation == WRITE and not self._show_writes):
                continue
            if e.field is None:
                kind, value = e.operation.lower(), f"0x{e.value:08X}"
            else:  # req 9: field writes show the field value and the full register value
                kind = "field_write"
                value = f"0x{e.value:X}" + (f"  (register 0x{e.register_value:08X})" if e.register_value is not None else "")
            rows.append({"entryId": e.id, "time": clock_text(e.ts), "operation": e.operation, "kind": kind,
                         "target": e.target, "valueText": value, "selected": e.id in self._selection})
        self._selection.keep_only(e.id for e in self._history.entries)
        self._model.set_items(rows)
        self.changed.emit()

    # ---- filter and selection ------------------------------------------------------------------

    @pyqtSlot()
    def toggleReads(self) -> None:  # noqa: N802
        self._update(show_reads=not self._show_reads)
        self._rebuild()

    @pyqtSlot()
    def toggleWrites(self) -> None:  # noqa: N802
        self._update(show_writes=not self._show_writes)
        self._rebuild()

    @pyqtSlot(int, str)
    def select(self, row: int, mode: str) -> None:
        """mode: "single" (click), "toggle" (Ctrl+click), "range" (Shift+click)."""
        entry_id = self._model.get(row).get("entryId")
        if entry_id is not None:
            keys = [r["entryId"] for r in self._model.items]
            self._selection.select(keys, entry_id, mode)
            self._rebuild()

    def _selected_entries(self) -> List[HistoryEntry]:
        """The selection, oldest first; with nothing selected, the most recent entry."""
        entries = self._history.by_ids(self._selection.selected)
        return entries or self._history.entries[-1:]

    # ---- actions on the selection ----------------------------------------------------------------

    @pyqtSlot()
    def runSelected(self) -> None:  # noqa: N802
        """Runs the entries oldest first, each once the one before has finished, and stops at one that fails or is
        cancelled. Started all at once, later writes went out before an earlier critical write's confirmation was
        answered (or after it was refused), so the order the user recorded wasn't the order the chip saw."""
        steps: List[Callable[[], Call]] = []
        skipped: List[str] = []
        for entry in self._selected_entries():
            reg = self._catalog.register(entry.register)
            if reg is None:
                skipped.append(f"{entry.register} isn't on it")
                continue
            if entry.operation == READ:
                steps.append(lambda reg=reg: self._registers.read(reg))
            elif entry.field:
                fdef = reg.field(entry.field)
                if fdef is None:   # never fall back to writing the field's value over the whole register
                    skipped.append(f"{entry.register} has no field {entry.field}")
                    continue
                steps.append(lambda reg=reg, fdef=fdef, value=entry.value: self._registers.write_field(reg, fdef, value))
            else:
                steps.append(lambda reg=reg, value=entry.value: self._registers.write(reg, value))
        if skipped:   # said, not silently left out
            self._interactions.toast("error", f"Skipped, this chip differs: {'; '.join(skipped)}")

        def run(index: int) -> None:
            if index < len(steps):
                steps[index]().then(lambda _: run(index + 1), lambda _: stopped(index))

        def stopped(index: int) -> None:
            if index + 1 < len(steps):
                self._interactions.toast("error", f"Stopped at entry {index + 1} of {len(steps)}; the rest weren't run")

        run(0)

    @pyqtSlot()
    def createAction(self) -> None:  # noqa: N802
        ops = [e.as_op() for e in self._selected_entries() if e.operation == WRITE]
        if not ops:
            self._interactions.toast("error", "Select at least one write to create an action")
            return

        def answered(values: Optional[Dict[str, Any]]) -> None:
            if values and values.get("name", "").strip():
                action = self._actions.add(values["name"], ops)
                self._selection.clear()
                self._rebuild()
                self._interactions.toast("success", f"Created action {action.name} ({len(ops)} ops)")

        self._interactions.prompt(PromptRequest("Create action from history", [
            PromptField("name", "Action name", "", "my_action")])).then(answered)

    @pyqtSlot()
    def saveSelected(self) -> None:  # noqa: N802
        """Req 9 context menu "Save Selected...": the selected entries as JSON in the req 9 format."""
        entries = self._history.by_ids(self._selection.selected)
        if not entries:
            self._interactions.toast("error", "Select the history entries to save")
            return
        save_text(self._interactions, "Save history", "sibench_history.json", "JSON files (*.json)",
                  lambda: export_json(entries), lambda path: f"Saved {len(entries)} entries to {path}")

    @pyqtSlot()
    def generateCode(self) -> None:  # noqa: N802
        """Req 16: code from history. Uses the selection, or everything when nothing is selected."""
        entries = self._history.by_ids(self._selection.selected) or list(self._history.entries)
        if not entries:
            self._interactions.toast("error", "History is empty")
            return
        self._interactions.show_code("Code from history", codegen.generate_from_ops(code_ops(entries)))

    @pyqtSlot()
    def copyAll(self) -> None:  # noqa: N802
        copy_to_clipboard(self._history.as_text())
        self._interactions.toast("info", "History copied")

    @pyqtSlot()
    def clear(self) -> None:
        self._selection.clear()
        self._history.clear()
