"""Ctrl + mouse wheel steps the text size in any window of the app (H-UI-3; SiBench's zoom)."""

from __future__ import annotations

from typing import Callable, Optional

from PyQt5.QtCore import QEvent, QObject
from PyQt5.QtGui import QWheelEvent

from bench_kit.qt.shims import CTRL_MODIFIER, EVENT_WHEEL


class WheelZoom(QObject):
    """Ctrl + mouse wheel steps the text size up or down in any window without scrolling what's under the cursor."""

    def __init__(self, step: Callable[[int], None]) -> None:
        super().__init__()
        self._step = step
        self._pending = 0

    def eventFilter(self, a0: Optional[QObject], a1: Optional[QEvent]) -> bool:  # noqa: N802
        if a1 is None or int(a1.type()) != EVENT_WHEEL or not isinstance(a1, QWheelEvent):
            return False
        if not (int(a1.modifiers()) & CTRL_MODIFIER):
            return False
        delta = a1.angleDelta().y()
        if not delta:
            return False
        if (self._pending > 0) != (delta > 0):
            self._pending = 0
        self._pending += delta
        if self._pending >= 120:
            self._pending = 0
            self._step(1)
        elif self._pending <= -120:
            self._pending = 0
            self._step(-1)
        a1.accept()
        return True
