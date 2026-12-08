"""Sessions (req 34): Save Session dialog, Load Session browser (list, preview, Load, Delete), auto-save status."""

from __future__ import annotations

import datetime as dt
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from sibench_ui.core.naming import count
from sibench_ui.domains.sessions.service import SessionInfo, SessionService, size
from sibench_ui.models.dialogs import ConfirmAnswer, ConfirmRequest, PromptField, PromptRequest
from sibench_ui.models.dumps import parse_iso
from sibench_ui.shared.interactions import InteractionService
from sibench_ui.shared.qt import pyqtProperty
from sibench_ui.shared.viewmodel import BaseViewModel, DictListModel, qprop


def _when(iso: str) -> str:
    try:
        return parse_iso(iso).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        return iso or "—"


def _listing(names: List[str]) -> str:
    """"3: a, b, c" with at most six names, or "none"."""
    if not names:
        return "none"
    return f"{len(names)}: " + ", ".join(names[:6]) + (" …" if len(names) > 6 else "")


class SessionsViewModel(BaseViewModel):
    """Save session (a named prompt), the Load session browser with its preview, and the auto-save status."""

    changed = pyqtSignal()

    def __init__(self, service: SessionService, interactions: InteractionService,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._service = service
        self._interactions = interactions
        self._model = DictListModel(["name", "modified", "summary", "selected"], self)
        self._browser_open = False
        self._selected = ""
        self._preview: List[Dict[str, str]] = []
        self._autosave_text = ""
        self._sessions: List[SessionInfo] = []
        self._seen_autosave = service.last_autosave
        service.changed.connect(self._on_saved)
        self._rebuild()

    browserOpen = qprop(bool, "_browser_open", changed)
    selectedName = qprop(str, "_selected", changed)
    preview = qprop("QVariantList", "_preview", changed)
    autosaveText = qprop(str, "_autosave_text", changed)

    @pyqtProperty(QObject, constant=True)
    def model(self) -> DictListModel:
        return self._model

    def _on_saved(self) -> None:
        """A save, delete or autosave. The autosave file isn't one of the listed sessions, so an autosave only
        changes the "Auto-saved at" text: the session files aren't read again every 5 minutes for it."""
        autosaved = self._service.last_autosave != self._seen_autosave
        self._seen_autosave = self._service.last_autosave
        self._show() if autosaved else self._rebuild()

    def _rebuild(self) -> None:
        """Reads the session files again (each one is parsed) and shows them."""
        self._sessions = self._service.list()
        self._show()

    def _show(self) -> None:
        sessions = self._sessions
        names = [s.name for s in sessions]
        if self._selected not in names:
            self._selected = names[0] if names else ""
        self._model.set_items([{"name": s.name, "modified": _when(s.modified), "summary": s.summary,
                                "selected": s.name == self._selected} for s in sessions])
        last = self._service.last_autosave
        self._update_always(autosave_text=f"Auto-saved at {last:%H:%M}" if last else "Auto-saves every 5 minutes",
                     preview=self._preview_rows(self._selected))

    def _preview_rows(self, name: str) -> List[Dict[str, str]]:
        if not name:
            return []
        data: Dict[str, Any] = self._service.preview(name)
        favorites = [str(f) for f in data.get("favorites") or []] if isinstance(data.get("favorites"), list) else []
        actions = list(data["actions"]) if isinstance(data.get("actions"), dict) else []
        return [
            {"key": "Name", "value": str(data.get("session_name", name))},
            {"key": "Created", "value": _when(str(data.get("created", "")))},
            {"key": "Modified", "value": _when(str(data.get("modified", "")))},
            {"key": "Actions", "value": _listing(actions)},
            {"key": "Favorites", "value": _listing(favorites)},
            {"key": "Notes", "value": str(size(data.get("field_notes")))},
            {"key": "Formulas", "value": str(size(data.get("formulas")))},
            {"key": "History", "value": count(size(data.get("history")), "entry", "entries")},
            {"key": "Dumps", "value": str(size(data.get("dumps")))},
        ]

    # ---- Save Session ----------------------------------------------------------------------------

    @pyqtSlot()
    def saveSession(self) -> None:  # noqa: N802
        current = self._service.snapshot("preview")
        summary = (f"Saves {count(len(current['actions']), 'action')}, "
                   f"{count(len(current['favorites']), 'favorite')}, {count(len(current['field_notes']), 'note')}, "
                   f"{count(len(current['formulas']), 'formula')}, "
                   f"{count(len(current['dumps']), 'dump')} and "
                   f"{count(len(current['history']), 'history entry', 'history entries')}.")
        default = f"Session_{dt.datetime.now():%Y%m%d_%H%M%S}"

        def answered(values: Optional[Dict[str, Any]]) -> None:
            name = (values or {}).get("name", "").strip()
            if not name:
                return
            if self._service.exists(name):
                request = ConfirmRequest(f"Replace session {name}?",
                                         "A session with this name exists. Saving replaces it.",
                                         confirm_text="Replace", tone="danger")
                self._interactions.confirm(request).then(lambda a: save(name) if a.accepted else None)
            else:
                save(name)

        def save(name: str) -> None:
            try:
                self._service.save(name)
                self._interactions.toast("success", f"Saved session {name}")
            except OSError as exc:
                self._interactions.toast("error", f"Couldn't save the session: {exc}")

        self._interactions.prompt(PromptRequest("Save session", [PromptField("name", "Session name", default)],
                                                message=summary, confirm_text="Save")).then(answered)

    # ---- Load Session browser --------------------------------------------------------------------

    @pyqtSlot()
    def openBrowser(self) -> None:  # noqa: N802
        self._update(browser_open=True)
        self._rebuild()

    @pyqtSlot()
    def closeBrowser(self) -> None:  # noqa: N802
        self._update(browser_open=False)

    @pyqtSlot(int)
    def select(self, row: int) -> None:
        name = self._model.get(row).get("name")
        if name:
            self._selected = name
            self._show()   # only the selection moved: no need to read every session again

    @pyqtSlot()
    def loadSelected(self) -> None:  # noqa: N802
        name = self._selected
        if not name:
            return
        request = ConfirmRequest(f"Load session {name}?",
                                 "This replaces your current notes, formulas, actions, favorites and history "
                                 "with the ones saved in the session.", confirm_text="Load", tone="warning")

        def answered(answer: ConfirmAnswer) -> None:
            if not answer.accepted:
                return
            try:
                info = self._service.load(name)
            except ValueError as exc:
                self._interactions.toast("error", str(exc))
                return
            except OSError as exc:   # a settings file it writes back is locked or read-only
                self._interactions.toast("error", f"Couldn't load session {name}: {exc}")
                return
            self._update(browser_open=False)
            skipped = self._service.last_problems
            if skipped:
                self._interactions.toast("warning", f"Loaded session {name}; skipped {len(skipped)} invalid "
                                                    "entries (details in the log)")
            else:
                self._interactions.toast("success", f"Loaded session {name}: {info.summary}")

        self._interactions.confirm(request).then(answered)

    @pyqtSlot()
    def deleteSelected(self) -> None:  # noqa: N802
        name = self._selected
        if not name:
            return
        request = ConfirmRequest(f"Delete session {name}?", "The session file is removed. You can't undo it.",
                                 confirm_text="Delete", tone="danger")
        def answered(answer: ConfirmAnswer) -> None:
            if not answer.accepted:
                return
            try:
                self._service.delete(name)
            except OSError as exc:   # open in another program, or read-only
                self._interactions.toast("error", f"Couldn't delete session {name}: {exc}")

        self._interactions.confirm(request).then(answered)
