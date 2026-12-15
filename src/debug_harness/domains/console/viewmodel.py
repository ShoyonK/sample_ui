"""ConsoleViewModel: the docked console's lines (time, level, text), newest at the bottom, and whether it's open:
it starts closed, a strip at the bottom of the window, so the pages have the room."""

from __future__ import annotations

from typing import Dict, Optional

from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot

from bench_kit.qt.shims import pyqtProperty
from bench_kit.qt.viewmodel import BaseViewModel, DictListModel, clock_text, qprop
from debug_harness.domains.console.service import ConsoleLog


class ConsoleViewModel(BaseViewModel):
    changed = pyqtSignal()

    def __init__(self, log: ConsoleLog, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._log = log
        self._lines = DictListModel(["time", "level", "text"], self)
        self._dropped_text = ""
        self._open = False
        self._clocks: Dict[int, str] = {}
        log.changed.connect(self._refresh)
        self._refresh()

    droppedText = qprop(str, "_dropped_text", changed)
    open = qprop(bool, "_open", changed)

    def _clock(self, ts: float) -> str:
        """HH:MM:SS, formatted once per second shown: each new line used to format all 2000 again."""
        second = int(ts)
        text = self._clocks.get(second)
        if text is None:
            if len(self._clocks) > 4 * 2000:
                self._clocks.clear()
            text = self._clocks[second] = clock_text(second)
        return text

    @pyqtProperty(QObject, constant=True)
    def model(self) -> QObject:
        return self._lines

    def _refresh(self) -> None:
        self._lines.set_items([{"time": self._clock(line.time), "level": line.level, "text": line.text}
                               for line in self._log.lines])
        dropped = self._log.dropped
        self._update(dropped_text=f"{dropped} older lines dropped" if dropped else "")

    @pyqtSlot()
    def toggle(self) -> None:
        self._update(open=not self._open)

    @pyqtSlot()
    def clear(self) -> None:
        self._log.clear()
