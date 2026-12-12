"""ConsoleModel: the run output SiBench's consoles show (Actions, Sequences, the connect log, station tests)."""

from __future__ import annotations

import time
from typing import Optional

from PyQt5.QtCore import QObject, pyqtSlot

from bench_kit.qt.viewmodel import DictListModel, clock_text


class ConsoleModel(DictListModel):
    """Run output for consoles (Actions, Sequences): time, level, text; newest at the bottom."""

    MAX_LINES = 400

    def __init__(self, parent: Optional[QObject] = None, max_lines: int = MAX_LINES) -> None:
        super().__init__(["time", "level", "text"], parent)
        self._max_lines = max_lines

    def append(self, level: str, text: str) -> None:
        line = {"time": clock_text(time.time()), "level": level, "text": text}
        self.set_items((self.items + [line])[-self._max_lines:])

    @pyqtSlot()
    def clear(self) -> None:
        self.set_items([])
