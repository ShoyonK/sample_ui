"""DiagnosticsViewModel: the snapshot as Information / Value rows with Take Snapshot, Copy All and Export…; the
firmware with Refresh; the modules the last run imported (H-DIAG-1..4)."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from bench_kit.qt.file_dialogs import SaveChooser, choose_save_file
from bench_kit.qt.shims import pyqtProperty
from bench_kit.qt.viewmodel import BaseViewModel, DictListModel, clock_text, copy_to_clipboard, qprop
from debug_harness.domains.diagnostics.service import DiagnosticsService
from debug_harness.domains.run.service import RunService
from debug_harness.state.station import StationState
from debug_harness.state.status import StatusLine

ROW_ROLES = ["kind", "label", "value"]          # kind: section | row | note
MODULE_ROLES = ["name", "source", "inReload"]
EXPORT_FILTERS = "JSON files (*.json);;Text files (*.txt)"


class DiagnosticsViewModel(BaseViewModel):
    __test__ = False
    changed = pyqtSignal()

    def __init__(self, diagnostics: DiagnosticsService, runs: RunService, state: StationState, status: StatusLine,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._diagnostics = diagnostics
        self._runs = runs
        self._state = state
        self._status = status
        self.chooser: SaveChooser = choose_save_file     # tests answer it at once
        self._rows = DictListModel(ROW_ROLES, self)
        self._modules = DictListModel(MODULE_ROLES, self)
        self._has_snapshot = False
        self._taking = False
        self._taken_text = ""
        self._firmware_rows: List[Dict[str, str]] = []
        self._firmware_note = ""
        self._changed_files: List[str] = []
        self._firmware_status = ""
        self._can_refresh = False
        self._refresh_why = ""
        self._refreshing = False
        self._refresh_message = ""
        self._target = ""
        self._modules_title = ""
        self._modules_note = ""
        self._modules_summary = ""
        for source in (diagnostics.changed, runs.changed, state.changed):
            source.connect(self._refresh)
        self._refresh()

    hasSnapshot = qprop(bool, "_has_snapshot", changed)
    taking = qprop(bool, "_taking", changed)
    takenText = qprop(str, "_taken_text", changed)
    firmwareRows = qprop("QVariantList", "_firmware_rows", changed)
    firmwareNote = qprop(str, "_firmware_note", changed)
    changedFiles = qprop("QVariantList", "_changed_files", changed)
    firmwareStatus = qprop(str, "_firmware_status", changed)
    canRefresh = qprop(bool, "_can_refresh", changed)
    refreshWhy = qprop(str, "_refresh_why", changed)
    refreshing = qprop(bool, "_refreshing", changed)
    refreshMessage = qprop(str, "_refresh_message", changed)
    target = qprop(str, "_target", changed)                  # the station, position and DUT a refresh acts on
    modulesTitle = qprop(str, "_modules_title", changed)
    modulesNote = qprop(str, "_modules_note", changed)
    modulesSummary = qprop(str, "_modules_summary", changed)

    @pyqtProperty(QObject, constant=True)
    def rows(self) -> QObject:
        return self._rows

    @pyqtProperty(QObject, constant=True)
    def modules(self) -> QObject:
        return self._modules

    def _refresh(self) -> None:
        d = self._diagnostics
        rows: List[Dict[str, Any]] = []
        if d.snapshot is not None:
            for section in d.snapshot.sections:
                rows.append({"kind": "section", "label": section.title, "value": ""})
                rows += [{"kind": "row", "label": label, "value": value} for label, value in section.rows]
                if section.note:
                    rows.append({"kind": "note", "label": section.note, "value": ""})
        self._rows.set_items(rows)
        self._modules.set_items([{"name": m.name, "source": m.source, "inReload": m.in_reload_dirs}
                                 for m in d.modules])
        firmware = d.firmware
        allowed = d.can_refresh
        current = self._runs.current
        info, facts = self._state.info, self._state.facts
        config = self._state.session_config
        target = [info.name if info else "", f"position {self._state.position}",
                  config.dut_kind.upper() if config else ""]
        in_reload = sum(m.in_reload_dirs for m in d.modules)
        self._update(
            has_snapshot=d.snapshot is not None, taking=d.taking,
            taken_text=f"Taken at {clock_text(d.snapshot.taken)}" if d.snapshot is not None else "Not taken yet",
            firmware_rows=[] if firmware is None else [
                {"label": "Platform", "value": firmware.platform}, {"label": "Version", "value": firmware.version},
                {"label": "Fingerprint", "value": firmware.sha256}],
            firmware_note=d.firmware_note, changed_files=list(firmware.changed_files) if firmware else [],
            firmware_status="" if firmware is None else (
                "Unchanged since the session loaded it" if not firmware.changed_files else
                f"{_count(len(firmware.changed_files), 'file')} changed since the session loaded it: "
                "refresh to use them"),
            can_refresh=allowed.ok and not d.refreshing, refresh_why=allowed.why_not,
            refreshing=d.refreshing,
            refresh_message=current.message if d.refreshing and current is not None else "",
            target=" · ".join(t for t in target if t) if facts is not None else "",
            modules_title=f"Imported by {d.modules_run}" if d.modules_run else "Imported modules",
            modules_note=d.modules_note,
            modules_summary="" if not d.modules else
            f"{_count(len(d.modules), 'module')}, {in_reload} in the reload folders",
        )

    @pyqtSlot()
    def take(self) -> None:
        self._diagnostics.take()

    @pyqtSlot()
    def copyAll(self) -> None:  # noqa: N802
        text = self._diagnostics.text()
        if text:
            copy_to_clipboard(text)
            self._status.set("Copied the snapshot")

    @pyqtSlot()
    def export(self) -> None:
        if self._diagnostics.snapshot is None:
            return
        path = self.chooser("Export snapshot", "debug_harness_snapshot.json", EXPORT_FILTERS)
        if path:
            self._status.set(self._diagnostics.export(path))

    @pyqtSlot()
    def refreshFirmware(self) -> None:  # noqa: N802
        self._diagnostics.refresh_firmware()


def _count(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"
