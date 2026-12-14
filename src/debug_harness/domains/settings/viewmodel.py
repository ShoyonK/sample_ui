"""SettingsViewModel: the station's address (section 9.3, Settings), kept in the preferences and used when the
harness starts. Theme and text size are the window's own (app.darkMode, app.zoomIn…), shown here too."""

from __future__ import annotations

from typing import Optional

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from bench_kit.qt.viewmodel import BaseViewModel, qprop
from debug_harness.state.preferences import DEFAULT_HOST, PreferencesState, address_errors, plain_host
from debug_harness.state.status import StatusLine
from station_protocol.framing import DEFAULT_PORT


def _address(host: str, port: int) -> str:
    """host:port as people write it, an IPv6 address in brackets."""
    return f"[{host}]:{port}" if ":" in host else f"{host}:{port}"


class SettingsViewModel(BaseViewModel):
    changed = pyqtSignal()

    def __init__(self, prefs: PreferencesState, status: StatusLine, backend: str,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._prefs = prefs
        self._status = status
        self._backend = backend          # what the harness runs on now, e.g. "demo"
        self._host = prefs.value.station_host
        self._port = str(prefs.value.station_port)
        self._host_error = self._port_error = ""
        self._can_save = self._edited = False
        self._address_note = ""
        prefs.changed.connect(lambda *_: self._refresh())
        self._refresh()

    host = qprop(str, "_host", changed)
    port = qprop(str, "_port", changed)
    hostError = qprop(str, "_host_error", changed)
    portError = qprop(str, "_port_error", changed)
    edited = qprop(bool, "_edited", changed)
    canSave = qprop(bool, "_can_save", changed)
    addressNote = qprop(str, "_address_note", changed)

    def _refresh(self) -> None:
        errors = address_errors(self._host, self._port)
        saved = self._prefs.value
        edited = plain_host(self._host) != saved.station_host or self._port.strip() != str(saved.station_port)
        note = (f"Saved: {_address(saved.station_host, saved.station_port)}, used when the harness starts."
                + (" It runs on its demo station now, so the address isn't used yet."
                   if self._backend == "demo" else ""))
        self._update(host_error=errors.get("host", ""), port_error=errors.get("port", ""), edited=edited,
                     can_save=edited and not errors, address_note=note)

    @pyqtSlot(str)
    def setHost(self, text: str) -> None:  # noqa: N802
        self._update(host=text)
        self._refresh()

    @pyqtSlot(str)
    def setPort(self, text: str) -> None:  # noqa: N802
        self._update(port=text)
        self._refresh()

    @pyqtSlot()
    def save(self) -> None:
        if not self._can_save:
            return
        host, port = plain_host(self._host), int(self._port.strip())
        self._update(host=host, port=str(port))
        # not written: the address stays as typed, to save again (the container says why it couldn't)
        if self._prefs.commit(station_host=host, station_port=port):
            self._status.set(f"Saved the station address {_address(host, port)}: it's used when the harness starts")

    @pyqtSlot()
    def revert(self) -> None:
        self._update(host=self._prefs.value.station_host, port=str(self._prefs.value.station_port))
        self._refresh()

    @pyqtSlot()
    def useDefaults(self) -> None:  # noqa: N802
        self._update(host=DEFAULT_HOST, port=str(DEFAULT_PORT))
        self._refresh()
