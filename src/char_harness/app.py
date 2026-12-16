"""Application entry point."""
from __future__ import annotations

# Start timing before the heavy imports (Qt) so they're counted.
if __package__ in (None, ""):
    import sys as _sys
    from pathlib import Path as _Path
    _sys.path.insert(0, str(_Path(__file__).resolve().parent.parent))
    from char_harness.startup import StartupTimer
else:
    from .startup import StartupTimer
TIMER = StartupTimer()

import os
import sys
from pathlib import Path

from PyQt5.QtCore import Qt, QTimer, QUrl
from PyQt5.QtQml import QQmlApplicationEngine
from PyQt5.QtWidgets import QApplication

from bench_kit.qt.wheel_zoom import WheelZoom
from harness_api.demo import DemoWorkspace

if __package__ in (None, ""):
    # Run as a plain script (e.g. PyCharm "Run app.py"): make the package importable.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from char_harness.backend import Backend
    from char_harness.preferences import Preferences
else:
    from .backend import Backend
    from .preferences import Preferences

TIMER.mark("imports")

if getattr(sys, "frozen", False):
    # PyInstaller build: data files are unpacked under sys._MEIPASS (see build_exe.py).
    QML_DIR = Path(sys._MEIPASS) / "char_harness" / "qml"
    KIT_QML_DIR = Path(sys._MEIPASS) / "bench_kit" / "qml"
else:
    from bench_kit import qml_import_dir
    QML_DIR = Path(__file__).resolve().parent / "qml"
    KIT_QML_DIR = qml_import_dir()

# Set to 1 to load the UI, report QML warnings and exit (used by build_exe.py).
SMOKE_TEST_ENV = "SEQUENCE_EDITOR_SMOKE_TEST"


def create_engine(backend: Backend, warnings: list[str] | None = None,
                  prefs: Preferences | None = None) -> QQmlApplicationEngine:
    engine = QQmlApplicationEngine()
    prefs = prefs or Preferences()
    # The engine owns the backend and the preferences: Qt destroys the QML scene first, then its
    # children, so bindings never see a null backend during shutdown.
    backend.setParent(engine)
    prefs.setParent(engine)
    if warnings is not None:
        engine.warnings.connect(lambda ws: warnings.extend(w.toString() for w in ws))
    engine.addImportPath(str(QML_DIR))  # makes `import SequenceEditor 1.0` resolve
    engine.addImportPath(str(KIT_QML_DIR))  # the shared look: `import BenchKit.Theme 1.0`, BenchKit.Components
    engine.rootContext().setContextProperty("backend", backend)
    engine.rootContext().setContextProperty("prefs", prefs)   # dark mode and zoom
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    return engine


def main() -> int:
    # Follow Windows' display scaling, as SiBench and the Debug Harness do
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    # QApplication (not QGuiApplication) so native file dialogs work.
    app = QApplication(sys.argv)
    app.setApplicationName("Sequence Editor")
    TIMER.mark("QApplication")

    # The station's workspace: the in-memory demo one until protocol 3's client exists (HARNESS_API.md)
    backend = Backend(workspace=DemoWorkspace())
    if len(sys.argv) > 1:
        backend.openFile(sys.argv[1])

    smoke = os.environ.get(SMOKE_TEST_ENV) == "1"
    warnings: list[str] = []
    TIMER.mark("sequence")
    prefs = Preferences()
    engine = create_engine(backend, warnings if smoke else None, prefs)
    wheel_zoom = WheelZoom(prefs.step)   # Ctrl+wheel anywhere in the window, as in SiBench
    app.installEventFilter(wheel_zoom)
    TIMER.mark("QML load")

    # When the first frame is on screen, record startup time and show it in the status bar.
    def on_first_frame():
        if TIMER.first_frame is None:
            TIMER.mark_first_frame()
            backend.setStartupInfo(TIMER.summary())
            if smoke:
                QTimer.singleShot(300, app.quit)
    for w in engine.rootObjects():
        w.frameSwapped.connect(on_first_frame)

    if smoke:
        if engine.rootObjects():
            QTimer.singleShot(30000, app.quit)   # safety net if no frame is ever drawn
            app.exec_()
        for w in warnings:
            print("QML warning:", w)
        ok = bool(engine.rootObjects()) and not warnings and TIMER.first_frame is not None
        print(f"startup: {TIMER.summary()}")
        print(f"steps: unpack {TIMER.unpack:.2f}s · {TIMER.detail()}")
        print(f"smoke test: {'OK' if ok else 'FAIL'} ({len(warnings)} QML warnings)")
        return 0 if ok else 2

    if not engine.rootObjects():
        return 1
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
