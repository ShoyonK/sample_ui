"""The editor's look, as SiBench and the Debug Harness have it: dark mode and text size (zoom), kept between runs
in ~/.char_harness/preferences.json. Exposed to QML as `prefs`."""
from __future__ import annotations

import json
import os
from pathlib import Path

from PyQt5.QtCore import QObject, pyqtProperty, pyqtSignal, pyqtSlot

from bench_kit.zoom import (DEFAULT_FONT_SCALE, MAX_FONT_SCALE, MIN_FONT_SCALE, step_font_scale,
                            zoom_percent)

DEFAULT_PATH = Path.home() / ".char_harness" / "preferences.json"


class Preferences(QObject):
    changed = pyqtSignal()

    def __init__(self, path: Path = DEFAULT_PATH):
        super().__init__()
        self._path = path
        self._dark = False
        self._scale = DEFAULT_FONT_SCALE
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if isinstance(data, dict):     # anything odd falls back to the defaults: preferences are cosmetic
            if isinstance(data.get("dark_mode"), bool):
                self._dark = data["dark_mode"]
            scale = data.get("font_scale")
            if isinstance(scale, (int, float)) and not isinstance(scale, bool) \
                    and MIN_FONT_SCALE <= scale <= MAX_FONT_SCALE:
                self._scale = float(scale)

    @pyqtProperty(bool, notify=changed)
    def darkMode(self):
        return self._dark

    @pyqtProperty(float, notify=changed)
    def fontScale(self):
        return self._scale

    @pyqtProperty(str, notify=changed)
    def zoomText(self):
        return f"{zoom_percent(self._scale)}%"

    @pyqtSlot()
    def toggleDarkMode(self):
        self._dark = not self._dark
        self._changed()

    @pyqtSlot()
    def zoomIn(self):
        self.step(1)

    @pyqtSlot()
    def zoomOut(self):
        self.step(-1)

    @pyqtSlot()
    def resetZoom(self):
        self._scale = DEFAULT_FONT_SCALE
        self._changed()

    def step(self, direction: int) -> None:
        """Ctrl+wheel and Ctrl+= / Ctrl+-: one 10% step, between 70% and 150%."""
        scale = step_font_scale(self._scale, direction)
        if scale != self._scale:
            self._scale = scale
            self._changed()

    def _changed(self) -> None:
        self.changed.emit()
        try:      # written atomically; a failed write only means the look isn't remembered
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"dark_mode": self._dark, "font_scale": self._scale}), encoding="utf-8")
            os.replace(tmp, self._path)
        except OSError:
            pass
