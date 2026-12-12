"""The status bar's message: the last thing that happened ("Session open on position 1")."""

from __future__ import annotations

from bench_kit.observable import Event


class StatusLine:
    def __init__(self, text: str = "Ready") -> None:
        self.changed = Event()
        self.text = text

    def set(self, text: str) -> None:
        if text != self.text:
            self.text = text
            self.changed.emit()
