"""The console's lines: test output (stdout, stderr) and the harness's own messages, newest last, bounded
(H-NFR-2: the oldest lines go first, and how many went is counted)."""

from __future__ import annotations

import time
from typing import Callable, List, NamedTuple

from bench_kit.observable import Event
from debug_harness.gateway.port import EventSource
from debug_harness.models.station import LogLine

MAX_LINES = 2000
LEVELS = {"stderr": "error", "stdout": "info", "harness": "info"}


class ConsoleLine(NamedTuple):
    time: float
    level: str        # info | success | warning | error
    text: str


class ConsoleLog:
    def __init__(self, source: EventSource, clock: Callable[[], float] = time.time,
                 max_lines: int = MAX_LINES) -> None:
        self.changed = Event()
        self.lines: List[ConsoleLine] = []
        self.dropped = 0
        self._clock = clock
        self._max = max_lines
        source.events.connect(self._on_event)

    def write(self, level: str, text: str) -> None:
        self.lines.append(ConsoleLine(self._clock(), level, text))
        if len(self.lines) > self._max:
            over = len(self.lines) - self._max
            del self.lines[:over]
            self.dropped += over
        self.changed.emit()

    def clear(self) -> None:
        self.lines = []
        self.dropped = 0
        self.changed.emit()

    def _on_event(self, event: object) -> None:
        if isinstance(event, LogLine):
            self.write(LEVELS.get(event.stream, "info"), event.text)
