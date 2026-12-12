"""Where the harness's QML and user files are."""

from __future__ import annotations

from pathlib import Path


def qml_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "qml"


def default_home() -> Path:
    return Path.home() / ".debug_harness"
