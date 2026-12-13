"""The harness's screens open in Qt Design Studio (REQUIREMENTS.md H-UI-7): the project file points at folders that
exist, and every form loads on its own, with no `app` and no QML warning, as Design Studio loads it."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List

import pytest
from PyQt5.QtCore import QUrl
from PyQt5.QtQml import QQmlComponent, QQmlEngine

from bench_kit import qml_import_dir
from debug_harness.app.paths import qml_dir

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "designstudio" / "DebugHarness.qmlproject"
FORMS = sorted(qml_dir().rglob("*Form.ui.qml"))


def test_the_project_points_at_what_exists():
    text = PROJECT.read_text(encoding="utf-8")
    paths = re.findall(r'(?:directory|mainFile):\s*"([^"]+)"', text) + re.findall(r'"(\.\./[^"]+)"', text)
    assert paths
    missing = [p for p in set(paths) if not (PROJECT.parent / p).exists()]
    assert missing == []


def test_there_are_forms():
    assert len(FORMS) >= 7


@pytest.mark.parametrize("form", FORMS, ids=lambda p: p.name)
def test_each_form_loads_on_its_own(qapp, form):
    engine = QQmlEngine()
    engine.addImportPath(str(qml_import_dir()))
    engine.addImportPath(str(qml_dir()))
    warnings: List[str] = []
    engine.warnings.connect(lambda ws: warnings.extend(w.toString() for w in ws))
    component = QQmlComponent(engine, QUrl.fromLocalFile(str(form)))
    item = component.create()
    try:
        assert item is not None, [e.toString() for e in component.errors()]
        qapp.processEvents()
        assert warnings == []
    finally:
        if item is not None:
            item.deleteLater()
