"""Application: the QML engine and the window, on top of a ServiceContainer (as SiBench's)."""

from __future__ import annotations

import logging
import os
from typing import List, Optional, Tuple

from PyQt5 import sip
from PyQt5.QtCore import QMessageLogContext, QtMsgType, QUrl, qInstallMessageHandler
from PyQt5.QtGui import QGuiApplication
from PyQt5.QtQml import QQmlApplicationEngine
from PyQt5.QtQuick import QQuickWindow
from PyQt5.QtWidgets import QApplication

from bench_kit import qml_import_dir
from bench_kit.qt.shims import (AA_ENABLE_HIGH_DPI_SCALING, AA_USE_HIGH_DPI_PIXMAPS, QT_CRITICAL_MSG, QT_FATAL_MSG,
                               QT_WARNING_MSG)
from bench_kit.qt.wheel_zoom import WheelZoom
from bench_kit.zoom import step_font_scale
from debug_harness.app.container import ServiceContainer
from debug_harness.app.paths import qml_dir

_QT_LEVELS = {QT_WARNING_MSG: logging.WARNING, QT_CRITICAL_MSG: logging.ERROR, QT_FATAL_MSG: logging.CRITICAL}


def _qt_message_handler(mode: QtMsgType, context: QMessageLogContext, message: Optional[str]) -> None:
    logging.getLogger("DebugHarness.qml").log(_QT_LEVELS.get(int(mode), logging.DEBUG), message or "")


def ensure_qt_app(argv: Optional[List[str]] = None) -> Tuple[QApplication, bool]:
    """Creates the QApplication, or reuses one. Returns (app, created)."""
    existing = QApplication.instance()
    if isinstance(existing, QApplication):
        return existing, False
    QGuiApplication.setAttribute(AA_ENABLE_HIGH_DPI_SCALING, True)
    QGuiApplication.setAttribute(AA_USE_HIGH_DPI_PIXMAPS, True)
    app = QApplication(argv or ["debug-harness"])
    app.setApplicationName("Debug Harness")
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Default")
    qInstallMessageHandler(_qt_message_handler)
    return app, True


class Application:
    def __init__(self, qt_app: QApplication, container: ServiceContainer) -> None:
        self.qt_app = qt_app
        self.container = container
        engine = QQmlApplicationEngine()
        engine.addImportPath(str(qml_dir()))
        engine.addImportPath(str(qml_import_dir()))   # BenchKit.Theme, BenchKit.Components
        context = engine.rootContext()
        assert context is not None  # an engine always has a root context
        context.setContextProperty("app", container.shell)
        self.engine: Optional[QQmlApplicationEngine] = engine
        self.window: Optional[QQuickWindow] = None
        self._wheel_zoom = WheelZoom(self._step_text_size)
        qt_app.installEventFilter(self._wheel_zoom)
        qt_app.aboutToQuit.connect(self.shutdown)

    def _step_text_size(self, step: int) -> None:
        prefs = self.container.prefs
        prefs.update(font_scale=step_font_scale(prefs.value.font_scale, step))

    def load(self) -> QQuickWindow:
        """Loads Main.qml and returns its window.

        Raises:
            RuntimeError: After shutdown(), or when Main.qml fails to load.
        """
        main = qml_dir() / "Main.qml"
        if self.engine is None:
            raise RuntimeError("The application was shut down")
        self.engine.load(QUrl.fromLocalFile(str(main)))
        roots = self.engine.rootObjects()
        window = roots[0] if roots else None
        if not isinstance(window, QQuickWindow):
            raise RuntimeError(f"Couldn't load {main}; see the log for QML errors")
        self.window = window
        return window

    def exec(self) -> int:
        return self.qt_app.exec_()

    def shutdown(self) -> None:
        """Destroys QML before the ViewModels it binds to. Safe to call twice."""
        if self.engine is None:
            return
        self.qt_app.removeEventFilter(self._wheel_zoom)
        try:
            self.qt_app.aboutToQuit.disconnect(self.shutdown)
        except TypeError:
            pass
        self.container.stop()
        engine, self.engine, self.window = self.engine, None, None
        sip.delete(engine)
