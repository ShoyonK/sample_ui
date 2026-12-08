"""System information panel (req 31): four categories, Refresh, Copy All, auto-refresh on connect."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from sibench_ui.domains.connection.service import ConnectionService
from sibench_ui.domains.connection.system_info import SECTION_TITLES, copy_text, sections
from sibench_ui.gateway.errors import ApiError
from sibench_ui.models.station import DutInfo
from sibench_ui.shared.interactions import InteractionService
from sibench_ui.shared.qt import pyqtProperty
from sibench_ui.shared.viewmodel import BaseViewModel, copy_to_clipboard, qprop
from sibench_ui.state.station import StationState


NOT_CONNECTED = "DUT not connected. Connect to see its information."


class SystemInfoViewModel(BaseViewModel):
    """The System information card: dut.info in four tabs, Refresh, Copy all; refreshes when a DUT connects."""

    changed = pyqtSignal()

    def __init__(self, connection: ConnectionService, state: StationState, interactions: InteractionService,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._connection = connection
        self._state = state
        self._interactions = interactions
        self._info: Optional[DutInfo] = None
        self._sections: List[Dict[str, Any]] = []
        self._tab = 0
        self._status = ""
        self._busy = False
        self._shown = state.session if state.connected else None   # the connection shown
        state.changed.connect(self._on_state)
        self.refresh()  # shows the "not connected" message when there's no DUT yet

    sections = qprop("QVariantList", "_sections", changed)
    tabIndex = qprop(int, "_tab", changed)
    statusText = qprop(str, "_status", changed)
    busy = qprop(bool, "_busy", changed)

    @pyqtProperty("QVariantList", notify=changed)
    def tabTitles(self) -> List[str]:  # noqa: N802
        return [s["title"] for s in self._sections] or list(SECTION_TITLES)

    @pyqtProperty("QVariantList", notify=changed)
    def currentRows(self) -> List[Dict[str, str]]:  # noqa: N802
        return self._sections[self._tab]["rows"] if 0 <= self._tab < len(self._sections) else []

    def _on_state(self) -> None:
        """Req 31: refresh whenever a DUT connects, or the user switches to another connected one. Keyed on the
        connection, not the position: connecting again (another board in the same position) refreshes too."""
        shown = self._state.session if self._state.connected else None
        if shown is self._shown:
            return
        self._shown = shown
        # The previous DUT's tables go first: they stayed on screen (and in Copy All) under the new DUT, and a
        # read still out for it kept the page busy for good, since its answer is dropped as another DUT's
        self._info = None
        self._update(sections=[], busy=False)
        if shown:
            self.refresh()
        else:
            self._update(status=NOT_CONNECTED)

    @pyqtSlot()
    def refresh(self) -> None:
        if not self._state.connected:
            self._update(status=NOT_CONNECTED)
            return
        self._update(busy=True, status="Reading DUT information…")
        position, session = self._state.position, self._state.session

        def current() -> bool:
            # Another DUT's, or a connection that has ended since (disconnected, or connected again): the tables
            # came back over "not connected", or the previous board's over the new one's
            return position == self._state.position and session is not None and session.active

        def ok(info: DutInfo) -> None:
            if not current():   # its own refresh, if any, is on the way
                return
            self._info = info
            data = [{"title": title, "rows": [{"key": k, "value": v} for k, v in rows]}
                    for title, rows in sections(info)]
            self._update_always(sections=data, busy=False, status=f"DUT {self._state.position} · {info.chip} rev{info.revision}")

        def failed(error: ApiError) -> None:
            if not current():
                return
            self._update(busy=False, status=f"Couldn't read DUT information: {error.message}")

        self._connection.dut_info().then(ok, failed)

    @pyqtSlot(int)
    def setTabIndex(self, index: int) -> None:  # noqa: N802
        self._update(tab=index)

    @pyqtSlot()
    def copyAll(self) -> None:  # noqa: N802
        if self._info is None:
            self._interactions.toast("error", "Nothing to copy yet. Connect a DUT and refresh.")
            return
        copy_to_clipboard(copy_text(self._info))
        self._interactions.toast("info", "System information copied")

    def text(self) -> str:
        return copy_text(self._info) if self._info else ""
