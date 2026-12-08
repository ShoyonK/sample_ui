"""DialogsViewModel: the QML-side implementation of InteractionService.

Services ask; this VM exposes the request as properties; DialogHost.qml shows it and answers via slots.
"""

from __future__ import annotations

import itertools
from collections import deque
from pathlib import Path
from typing import Any, Callable, Deque, Dict, Optional, Tuple

from PyQt5.QtCore import QObject, QTimer, pyqtSignal, pyqtSlot

from sibench_ui.core.highlight import highlight_python
from sibench_ui.gateway.call import Call
from sibench_ui.models.dialogs import Alert, ConfirmAnswer, ConfirmRequest, PromptRequest
from sibench_ui.shared.interactions import save_text
from sibench_ui.shared.qt import pyqtProperty
from sibench_ui.shared.viewmodel import BaseViewModel, DictListModel, copy_to_clipboard, qprop

TOAST_MS = 3500


class DialogsViewModel(BaseViewModel):
    """Holds the dialog requests QML shows.

    Confirmations queue: one is shown at a time and the next appears when it's answered. A new prompt cancels
    (answers None to) the one still open. Toasts stack, at most four, and expire after TOAST_MS.
    """

    changed = pyqtSignal()   # BaseViewModel's; these four have one signal each, below
    # One signal per dialog: with one shared signal, an alert or confirm arriving while a prompt was open made
    # QML read `prompt` again, and PromptDialog reset its fields to their defaults, wiping what was typed.
    confirmChanged = pyqtSignal()
    promptChanged = pyqtSignal()
    alertChanged = pyqtSignal()
    codeChanged = pyqtSignal()

    def __init__(self, is_dark: Callable[[], bool] = lambda: False,
                 chooser: Optional[Callable[[str, str, str], Optional[str]]] = None,
                 opener: Optional[Callable[[str, str, Optional[Path]], Optional[str]]] = None,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._is_dark = is_dark
        self._chooser = chooser or _native_save_dialog
        self._opener = opener or _native_open_dialog
        self._code: Dict[str, Any] = {}
        self._code_raw = ""
        self._confirm: Dict[str, Any] = {}
        self._prompt: Dict[str, Any] = {}
        self._alert: Dict[str, Any] = {}
        self._confirm_queue: Deque[Tuple[Dict[str, Any], Call]] = deque()
        self._confirm_call: Optional[Call] = None
        self._prompt_call: Optional[Call] = None
        self._ids = itertools.count(1)
        self._toasts = DictListModel(["toastId", "level", "text"], self)

    confirm = qprop("QVariantMap", "_confirm", confirmChanged)
    prompt = qprop("QVariantMap", "_prompt", promptChanged)
    alert = qprop("QVariantMap", "_alert", alertChanged)
    code = qprop("QVariantMap", "_code", codeChanged)

    def _set(self, name: str, value: Dict[str, Any], always: bool = False) -> None:
        """Sets one dialog's request and emits that dialog's signal only."""
        if always or getattr(self, "_" + name) != value:
            setattr(self, "_" + name, value)
            getattr(self, name + "Changed").emit()

    @pyqtProperty(QObject, constant=True)
    def toasts(self) -> DictListModel:
        return self._toasts

    # ---- InteractionService ---------------------------------------------------------------

    def confirm_request(self, request: ConfirmRequest) -> Call:
        call: Call = Call()
        data = {
            "title": request.title, "message": request.message, "warning": request.warning,
            "confirmText": request.confirm_text, "allowDontShow": request.allow_dont_show, "tone": request.tone,
            "details": [{"key": k, "value": v} for k, v in request.details],
        }
        self._confirm_queue.append((data, call))
        if self._confirm_call is None:
            self._show_next_confirm()
        return call

    def prompt_request(self, request: PromptRequest) -> Call:
        """Shows a prompt; one already open is cancelled (answered None) to make room for it."""
        call: Call = Call()
        # Take the slot before cancelling the old prompt: its callback may open a prompt of its own, which must
        # then replace this one rather than be overwritten by it (and never answered).
        previous, self._prompt_call = self._prompt_call, call
        if previous is not None:
            previous.resolve(None)
            if self._prompt_call is not call:   # that callback's prompt is the one on screen now
                call.resolve(None)
                return call
        self._set("prompt", always=True, value={
            "title": request.title, "message": request.message, "confirmText": request.confirm_text,
            "fields": [{"key": f.key, "label": f.label, "value": f.value, "placeholder": f.placeholder,
                        "options": list(f.options), "multiline": f.multiline} for f in request.fields],
        })
        return call

    def show_alert(self, alert: Alert) -> None:
        self._set("alert", {"title": alert.title, "message": alert.message, "level": alert.level})

    def show_toast(self, level: str, text: str) -> None:
        toast_id = next(self._ids)
        self._toasts.set_items((self._toasts.items + [{"toastId": toast_id, "level": level, "text": text}])[-4:])
        # The timer is a child of this VM, so it dies with it instead of firing into a deleted model.
        timer = QTimer(self)
        timer.setSingleShot(True)

        def expire() -> None:
            self.dismissToast(toast_id)
            timer.deleteLater()

        timer.timeout.connect(expire)
        timer.start(TOAST_MS)

    def choose_save_file(self, title: str, suggested: str, filters: str) -> Optional[str]:
        return self._chooser(title, suggested, filters)

    def choose_open_file(self, title: str, filters: str, start_dir: Optional[Path] = None) -> Optional[str]:
        return self._opener(title, filters, start_dir)

    def show_code_dialog(self, title: str, code: str) -> None:
        self._code_raw = code
        self._set("code", {"title": title, "html": highlight_python(code, self._is_dark())})

    @pyqtSlot()
    def copyCode(self) -> None:  # noqa: N802
        copy_to_clipboard(self._code_raw)
        self.show_toast("info", "Code copied to the clipboard")

    @pyqtSlot()
    def saveCode(self) -> None:  # noqa: N802
        save_text(QmlInteractions(self), "Save generated code", "sibench_actions.py", "Python files (*.py)",
                  lambda: self._code_raw, lambda path: f"Saved {path}")

    @pyqtSlot()
    def closeCode(self) -> None:  # noqa: N802
        self._set("code", {})

    # ---- QML answers ------------------------------------------------------------------------

    @pyqtSlot(bool, bool)
    def answerConfirm(self, accepted: bool, dont_show_again: bool) -> None:  # noqa: N802 (QML API)
        call, self._confirm_call = self._confirm_call, None
        self._set("confirm", {})
        try:
            if call:
                call.resolve(ConfirmAnswer(accepted, dont_show_again))
        finally:
            # Even if the answer's callback raised: the queued confirmations still come, or none ever showed again.
            # That callback may have asked a new confirm, which then went on screen already; showing the next one
            # now would replace it without it ever being answered
            if self._confirm_call is None:
                self._show_next_confirm()

    @pyqtSlot("QVariantMap")
    def submitPrompt(self, values: Dict[str, Any]) -> None:  # noqa: N802
        call, self._prompt_call = self._prompt_call, None
        self._set("prompt", {})
        if call:
            call.resolve({k: str(v) for k, v in values.items()})

    @pyqtSlot()
    def cancelPrompt(self) -> None:  # noqa: N802
        call, self._prompt_call = self._prompt_call, None
        self._set("prompt", {})
        if call:
            call.resolve(None)

    @pyqtSlot()
    def dismissAlert(self) -> None:  # noqa: N802
        self._set("alert", {})

    @pyqtSlot(int)
    def dismissToast(self, toast_id: int) -> None:  # noqa: N802
        self._toasts.set_items([t for t in self._toasts.items if t["toastId"] != toast_id])

    def _show_next_confirm(self) -> None:
        if self._confirm_queue:
            data, self._confirm_call = self._confirm_queue.popleft()
            self._set("confirm", data)


class QmlInteractions:
    """Adapts DialogsViewModel to the InteractionService protocol used by services.

    A separate adapter because the protocol's names (confirm, prompt, alert) are taken on the ViewModel by the Qt
    properties QML binds to.
    """

    def __init__(self, dialogs: DialogsViewModel) -> None:
        self._dialogs = dialogs

    def confirm(self, request: ConfirmRequest) -> Call:
        return self._dialogs.confirm_request(request)

    def prompt(self, request: PromptRequest) -> Call:
        return self._dialogs.prompt_request(request)

    def alert(self, alert: Alert) -> None:
        self._dialogs.show_alert(alert)

    def toast(self, level: str, text: str) -> None:
        self._dialogs.show_toast(level, text)

    def choose_save_file(self, title: str, suggested: str, filters: str) -> Call:
        return Call.succeeded(self._dialogs.choose_save_file(title, suggested, filters))

    def show_code(self, title: str, code: str) -> None:
        self._dialogs.show_code_dialog(title, code)

    def choose_open_file(self, title: str, filters: str, start_dir: Optional[Path] = None) -> Call:
        return Call.succeeded(self._dialogs.choose_open_file(title, filters, start_dir))


def _native_save_dialog(title: str, suggested: str, filters: str) -> Optional[str]:
    """The Windows save dialog. Modal; returns None when cancelled."""
    from PyQt5.QtWidgets import QFileDialog  # needs the QApplication the app always creates
    path, _ = QFileDialog.getSaveFileName(None, title, str(Path.home() / suggested), filters)
    return path or None


def _native_open_dialog(title: str, filters: str, start_dir: Optional[Path] = None) -> Optional[str]:
    """The Windows open dialog. Modal; returns None when cancelled."""
    from PyQt5.QtWidgets import QFileDialog
    folder = start_dir if start_dir is not None and start_dir.is_dir() else Path.home()
    path, _ = QFileDialog.getOpenFileName(None, title, str(folder), filters)
    return path or None
