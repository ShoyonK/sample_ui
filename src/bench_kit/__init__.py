"""bench_kit: the front-end plumbing every bench tool shares (SiBench, the Debug Harness).

Qt-free: Call (one request's async result), Scheduler and ManualScheduler (time that tests control), Event (a
plain-Python signal). Qt: bench_kit.qt (ViewModel base, list models, Qt scheduler and poster). QML: the
BenchKit.Theme and BenchKit.Components modules under qml/ (add qml_import_dir() to the engine's import path).

It imports no application: only the standard library, PyQt5, station_protocol and station_client.
"""

from pathlib import Path


def qml_import_dir() -> Path:
    """The folder to add to a QQmlApplicationEngine's import path for `import BenchKit.Theme 1.0` and
    `import BenchKit.Components 1.0`."""
    return Path(__file__).resolve().parent / "qml"
