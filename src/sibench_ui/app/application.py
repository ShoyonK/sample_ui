"""Application: creates (or reuses) the Qt application, builds the container and loads Main.qml."""

from __future__ import annotations

import logging
import os
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from PyQt5 import sip
from PyQt5.QtCore import QEvent, QMessageLogContext, QObject, QtMsgType, QUrl, qInstallMessageHandler
from PyQt5.QtGui import QGuiApplication, QIcon, QWheelEvent
from PyQt5.QtQml import QQmlApplicationEngine
from PyQt5.QtQuick import QQuickWindow  # registers the type so rootObjects() returns a QQuickWindow
from PyQt5.QtWidgets import QApplication

from sibench_ui import __version__
from sibench_ui.app.container import ServiceContainer
from sibench_ui.app.frameless import keep_taskbar_window_controls
from sibench_ui.app.paths import qml_dir
from sibench_ui.models.settings import step_font_scale
from sibench_ui.shared.qt import (AA_ENABLE_HIGH_DPI_SCALING, AA_USE_HIGH_DPI_PIXMAPS, CTRL_MODIFIER, EVENT_WHEEL,
                               QT_CRITICAL_MSG, QT_FATAL_MSG, QT_WARNING_MSG)

log = logging.getLogger("SiBench.app")


_QT_LEVELS: Dict[int, int] = {QT_WARNING_MSG: logging.WARNING, QT_CRITICAL_MSG: logging.ERROR,
                              QT_FATAL_MSG: logging.CRITICAL}


def _qt_message_handler(mode: QtMsgType, context: QMessageLogContext, message: Optional[str]) -> None:
    logging.getLogger("SiBench.qml").log(_QT_LEVELS.get(int(mode), logging.DEBUG), message or "")


def ensure_qt_app(argv: Optional[List[str]] = None) -> Tuple[QApplication, bool]:
    """Creates the QApplication, or reuses one (e.g. inside PyCharm). Returns (app, created)."""
    existing = QApplication.instance()
    if isinstance(existing, QApplication):
        return existing, False
    QGuiApplication.setAttribute(AA_ENABLE_HIGH_DPI_SCALING, True)
    QGuiApplication.setAttribute(AA_USE_HIGH_DPI_PIXMAPS, True)
    app = QApplication(argv or ["sibench"])
    app.setApplicationName("SiBench")
    app.setApplicationVersion(__version__)
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Default")
    qInstallMessageHandler(_qt_message_handler)
    return app, True


class _WheelZoom(QObject):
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


class Application:
    """Build the QApplication with ensure_qt_app() before the container, since VMs own QTimers."""

    def __init__(self, qt_app: QApplication, container: ServiceContainer, owns_qt_app: bool = True,
                 on_shutdown: Sequence[Callable[[], None]] = ()) -> None:
        """on_shutdown: run last by shutdown(), e.g. stopping the in-process fake station of --backend fake-tcp."""
        self.qt_app = qt_app  # keep a Python reference, or PyQt destroys the QApplication
        self.owns_qt_app = owns_qt_app
        self.container = container
        self._on_shutdown = list(on_shutdown)
        engine = QQmlApplicationEngine()
        engine.addImportPath(str(qml_dir()))
        context = engine.rootContext()
        assert context is not None  # an engine always has a root context
        context.setContextProperty("app", container.shell)
        self.engine: Optional[QQmlApplicationEngine] = engine
        self.window: Optional[QQuickWindow] = None
        self._wheel_zoom = _WheelZoom(self._step_text_size)
        qt_app.installEventFilter(self._wheel_zoom)
        qt_app.aboutToQuit.connect(self.shutdown)

    def add_shutdown_step(self, step: Callable[[], None]) -> None:
        """Runs `step` last when the app shuts down, after the on_shutdown ones."""
        self._on_shutdown.append(step)

    def _step_text_size(self, step: int) -> None:
        prefs = self.container.prefs
        prefs.update(font_scale=step_font_scale(prefs.value.font_scale, step))

    def load(self) -> QQuickWindow:
        """Loads Main.qml and returns its window.

        Raises:
            RuntimeError: After shutdown(), or when Main.qml fails to load (the QML errors are in the session log).
        """
        main = qml_dir() / "Main.qml"
        if self.engine is None:
            raise RuntimeError("The application was shut down")
        self.engine.load(QUrl.fromLocalFile(str(main)))
        roots = self.engine.rootObjects()
        window = roots[0] if roots else None
        if not isinstance(window, QQuickWindow):
            raise RuntimeError(f"Couldn't load {main}; see the session log for QML errors")
        self.window = window
        keep_taskbar_window_controls(window)
        icon = qml_dir() / "assets" / "sibench.png"
        if icon.exists():
            self.qt_app.setWindowIcon(QIcon(str(icon)))
        return self.window

    def bring_to_front(self) -> None:
        if self.window is not None:
            self.window.show()
            self.window.raise_()
            self.window.requestActivate()

    def exec(self) -> int:
        return self.qt_app.exec_()

    def shutdown(self) -> None:
        """Destroys QML before the ViewModels it binds to, so teardown doesn't spam binding errors. Safe to call
        twice, and when the window never loaded."""
        if self.engine is None:
            return
        self.qt_app.removeEventFilter(self._wheel_zoom)
        # A QApplication owned by another program (launch_viewer from PyCharm) outlives this app: without this its
        # aboutToQuit would keep this whole app alive until that program quits.
        try:
            self.qt_app.aboutToQuit.disconnect(self.shutdown)
        except TypeError:   # already disconnected
            pass
        self.container.stop()
        engine, self.engine, self.window = self.engine, None, None
        sip.delete(engine)  # synchronous: the engine destroys its root objects first
        cleanups, self._on_shutdown = self._on_shutdown, []
        for cleanup in cleanups:
            cleanup()

    def root(self) -> Optional[QQuickWindow]:
        """The main window once loaded (the tests and the screenshot script use it)."""
        return self.window
