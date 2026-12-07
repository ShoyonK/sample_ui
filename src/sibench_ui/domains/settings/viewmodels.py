"""Settings page: preferences, user settings (export/import/clear, req 2), About (req 2), hardware config (req 32)."""

from __future__ import annotations

import platform
import time
from pathlib import Path
from typing import Callable, Dict, List, Optional

from PyQt5.QtCore import PYQT_VERSION_STR, QT_VERSION_STR, QObject, pyqtSignal, pyqtSlot

from sibench_ui import __version__
from sibench_ui.domains.settings.hardware import HardwareConfigService, validate
from sibench_ui.domains.settings.transfer import SettingsTransfer
from sibench_ui.gateway.errors import ApiError
from sibench_ui.gateway.scheduler import Handle, Scheduler
from sibench_ui.models.dialogs import ConfirmAnswer, ConfirmRequest
from sibench_ui.models.settings import (DEFAULT_FONT_SCALE, HardwareConfig, MAX_FONT_SCALE, MIN_FONT_SCALE,
                                        step_font_scale, zoom_percent)
from sibench_ui.shared.interactions import InteractionService, save_file
from sibench_ui.shared.qt import pyqtProperty
from sibench_ui.shared.viewmodel import BaseViewModel, qprop
from sibench_ui.state.preferences import PreferencesState
from sibench_ui.state.station import StationState

STATUS_RESET_MS = 3000
IDLE_STATUS = "Modify settings and click Save"



class SettingsViewModel(BaseViewModel):
    """The Settings page: preferences, Clear register cache, user settings export/import/clear, About."""

    changed = pyqtSignal()

    def __init__(self, state: StationState, prefs: PreferencesState, on_clear_cache: Callable[[], None],
                 transfer: SettingsTransfer, interactions: InteractionService, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._state = state
        self._prefs = prefs
        self._on_clear_cache = on_clear_cache
        self._transfer = transfer
        self._interactions = interactions
        self._dark_mode = self._auto_read = self._confirm_critical = self._show_secure = False
        self._zoom_text = "100%"
        self._can_zoom_in = self._can_zoom_out = True
        self._can_reset_zoom = False
        self._about_rows: List[Dict[str, str]] = []
        self._refresh()
        prefs.changed.connect(lambda _: self._refresh())
        state.changed.connect(self._refresh)

    darkMode = qprop(bool, "_dark_mode", changed)
    autoRead = qprop(bool, "_auto_read", changed)
    confirmCritical = qprop(bool, "_confirm_critical", changed)
    showSecure = qprop(bool, "_show_secure", changed)
    zoomText = qprop(str, "_zoom_text", changed)
    canZoomIn = qprop(bool, "_can_zoom_in", changed)
    canZoomOut = qprop(bool, "_can_zoom_out", changed)
    canResetZoom = qprop(bool, "_can_reset_zoom", changed)
    aboutRows = qprop("QVariantList", "_about_rows", changed)

    def _refresh(self) -> None:
        p, s = self._prefs.value, self._state
        about = [
            {"key": "SiBench", "value": __version__},
            {"key": "Station service", "value": s.release_id or "not connected"},
            {"key": "Protocol", "value": str(s.protocol) if s.protocol is not None else "—"},
            {"key": "Backend", "value": s.backend_label or "—"},
            {"key": "Python", "value": platform.python_version()},
            {"key": "Qt / PyQt", "value": f"{QT_VERSION_STR} / {PYQT_VERSION_STR}"},
        ]
        pct = zoom_percent(p.font_scale)
        self._update(dark_mode=p.dark_mode, auto_read=p.auto_read_on_click,
                     confirm_critical=p.confirm_critical_writes, show_secure=p.show_secure_peripherals,
                     zoom_text=f"{pct}%", can_zoom_in=pct < zoom_percent(MAX_FONT_SCALE),
                     can_zoom_out=pct > zoom_percent(MIN_FONT_SCALE),
                     can_reset_zoom=pct != zoom_percent(DEFAULT_FONT_SCALE), about_rows=about)

    # ---- preferences -------------------------------------------------------------------------------

    @pyqtSlot(bool)
    def setDarkMode(self, on: bool) -> None:  # noqa: N802
        self._prefs.update(dark_mode=on)

    @pyqtSlot(bool)
    def setAutoRead(self, on: bool) -> None:  # noqa: N802
        self._prefs.update(auto_read_on_click=on)

    @pyqtSlot(bool)
    def setConfirmCritical(self, on: bool) -> None:  # noqa: N802
        self._prefs.update(confirm_critical_writes=on)

    @pyqtSlot(bool)
    def setShowSecure(self, on: bool) -> None:  # noqa: N802
        self._prefs.update(show_secure_peripherals=on)

    @pyqtSlot()
    def zoomIn(self) -> None:  # noqa: N802
        self._prefs.update(font_scale=step_font_scale(self._prefs.value.font_scale, 1))

    @pyqtSlot()
    def zoomOut(self) -> None:  # noqa: N802
        self._prefs.update(font_scale=step_font_scale(self._prefs.value.font_scale, -1))

    @pyqtSlot()
    def resetZoom(self) -> None:  # noqa: N802
        self._prefs.update(font_scale=DEFAULT_FONT_SCALE)

    @pyqtSlot()
    def clearRegisterCache(self) -> None:  # noqa: N802
        self._on_clear_cache()
        self._interactions.toast("info", "Register cache cleared")

    # ---- user settings (req 2 File menu) -------------------------------------------------------

    @pyqtSlot()
    def exportSettings(self) -> None:  # noqa: N802
        exported: List[str] = []
        name = f"sibench_settings_{time.strftime('%Y%m%d')}.json"
        save_file(self._interactions, "Export user settings", name, "JSON files (*.json)",
                  lambda path: exported.extend(self._transfer.export(path)),
                  lambda path: f"Exported {len(exported)} settings files to {path}")

    @pyqtSlot()
    def importSettings(self) -> None:  # noqa: N802
        def chosen(path: Optional[str]) -> None:
            if not path:
                return
            request = ConfirmRequest("Import user settings",
                                     f"This replaces your favorites, notes, formulas, actions, sequences, watch list, "
                                     f"logger, preferences and hardware configuration with the ones in {Path(path).name}.",
                                     confirm_text="Import", tone="danger")
            self._interactions.confirm(request).then(lambda answer: do_import(path) if answer.accepted else None)

        def do_import(path: str) -> None:
            try:
                names, skipped = self._transfer.import_(Path(path))
                if skipped:
                    self._interactions.toast("warning", f"Imported {len(names)} settings files; skipped "
                                                        f"{len(skipped)} invalid entries (details in the log)")
                else:
                    self._interactions.toast("success", f"Imported {len(names)} settings files")
            except ValueError as exc:
                self._interactions.toast("error", str(exc))

        self._interactions.choose_open_file("Import user settings", "JSON files (*.json)").then(chosen)

    @pyqtSlot()
    def clearAllSettings(self) -> None:  # noqa: N802
        request = ConfirmRequest("Clear all user settings",
                                 "This resets favorites, notes, formulas, actions, sequences, watch list, logger, "
                                 "preferences and hardware configuration to their defaults. You can't undo it; "
                                 "export first if you might want them back.",
                                 confirm_text="Clear everything", tone="danger")

        def answered(answer: ConfirmAnswer) -> None:
            if answer.accepted:
                self._transfer.clear_all()
                self._interactions.toast("info", "All user settings cleared")

        self._interactions.confirm(request).then(answered)


class HardwareConfigViewModel(BaseViewModel):
    """Req 32: edit, validate (red border + disabled Save), save, test; status text resets after 3 s."""

    changed = pyqtSignal()

    def __init__(self, service: HardwareConfigService, scheduler: Scheduler, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._service = service
        self._scheduler = scheduler
        self._errors: Dict[str, str] = {}
        self._host = ""
        self._port = ""
        self._timeout = ""
        self._position = ""
        self._override = False
        self._status = IDLE_STATUS
        self._status_level = "mute"
        self._busy = False
        self._status_reset: Optional[Handle] = None   # the status text goes back to idle after a while
        self._load()
        service.config_changed.connect(self._load)

    host = qprop(str, "_host", changed)
    port = qprop(str, "_port", changed)
    timeout = qprop(str, "_timeout", changed)
    position = qprop(str, "_position", changed)
    override = qprop(bool, "_override", changed)
    statusText = qprop(str, "_status", changed)
    statusLevel = qprop(str, "_status_level", changed)
    busy = qprop(bool, "_busy", changed)

    @pyqtProperty("QVariantMap", notify=changed)
    def errors(self) -> Dict[str, str]:
        return dict(self._errors)

    @pyqtProperty(bool, notify=changed)
    def canSave(self) -> bool:  # noqa: N802
        return not self._errors and not self._busy

    def _load(self) -> None:
        c = self._service.config
        self._update(host=c.rpc_host, port=str(c.rpc_port), timeout=str(c.rpc_timeout), position=str(c.dut_position),
                     override=c.rpc_override)
        self._validate()

    def _validate(self) -> None:
        self._errors = validate(self._host, self._port, self._timeout, self._position, self._override)
        self.changed.emit()

    def _set_status(self, text: str, level: str, reset: bool = True) -> None:
        self._update(status=text, status_level=level)
        self._cancel_status_reset()
        if reset:
            self._status_reset = self._scheduler.later(
                STATUS_RESET_MS, lambda: self._set_status(IDLE_STATUS, "mute", reset=False))

    def _cancel_status_reset(self) -> None:
        if self._status_reset is not None:
            self._status_reset.cancel()
            self._status_reset = None

    def _config(self) -> HardwareConfig:
        try:
            port = int(self._port)
        except ValueError:  # only reachable when the override is off and the port isn't checked
            port = self._service.config.rpc_port
        return HardwareConfig(self._host.strip(), port, int(self._timeout), int(self._position), self._override)

    @pyqtSlot(str, str)
    def setField(self, name: str, value: str) -> None:  # noqa: N802
        if name in ("host", "port", "timeout", "position"):
            self._update(**{name: value})
            self._validate()

    @pyqtSlot(bool)
    def setOverride(self, on: bool) -> None:  # noqa: N802
        self._update(override=on)
        self._validate()

    @pyqtSlot()
    def save(self) -> None:
        if self._errors:
            return
        self._service.save(self._config()).then(
            lambda _: self._set_status("Configuration saved successfully!", "ok"),
            lambda e: self._set_status(f"Saved, but the station refused the timeout: {e.message}", "danger", reset=False))

    @pyqtSlot()
    def testConnection(self) -> None:  # noqa: N802
        if self._errors:
            return
        self._update(busy=True, status="Testing connection…", status_level="mute")
        self._cancel_status_reset()
        self.changed.emit()

        def ok(message: str) -> None:
            self._update(busy=False)
            self._set_status(message, "ok")

        def failed(error: ApiError) -> None:
            self._update(busy=False)
            self._set_status(f"Connection failed: {error.message}", "danger", reset=False)

        self._service.test_connection(self._config()).then(ok, failed)
