"""The editor's whole UI on the shared kit's theme: it loads with no QML warning (the same check as its start-up
self-check, SEQUENCE_EDITOR_SMOKE_TEST), also in dark mode and while the text size changes, and the look is kept
between runs."""

from __future__ import annotations

import json

import pytest

from char_harness.app import create_engine
from char_harness.backend import Backend
from char_harness.preferences import Preferences


@pytest.fixture
def load(qapp, qtbot):
    engines = []

    def _load(prefs: Preferences):
        warnings: list = []
        engine = create_engine(Backend(), warnings, prefs)
        engines.append(engine)
        assert engine.rootObjects()
        qtbot.wait(100)
        return warnings

    yield _load
    for engine in engines:
        for window in engine.rootObjects():
            window.close()
        engine.deleteLater()


def test_the_ui_loads_with_no_qml_warnings(load, tmp_path):
    assert load(Preferences(tmp_path / "prefs.json")) == []


@pytest.mark.parametrize("scale", [0.7, 1.1, 1.5])
def test_starting_at_a_saved_text_size_loads_cleanly(load, tmp_path, scale):
    path = tmp_path / "prefs.json"
    path.write_text(json.dumps({"dark_mode": True, "font_scale": scale}), encoding="utf-8")
    assert load(Preferences(path)) == []


def test_dark_mode_and_every_text_size_load_cleanly(load, tmp_path, qtbot):
    prefs = Preferences(tmp_path / "prefs.json")
    warnings = load(prefs)
    prefs.toggleDarkMode()
    for _ in range(6):
        prefs.zoomIn()
        qtbot.wait(20)
    for _ in range(10):
        prefs.zoomOut()
        qtbot.wait(20)
    assert warnings == []


def test_dark_mode_and_zoom_are_kept_for_next_time(tmp_path):
    path = tmp_path / "prefs.json"
    prefs = Preferences(path)
    prefs.toggleDarkMode()
    prefs.zoomIn()
    again = Preferences(path)
    assert again.darkMode and again.zoomText == "110%"
    again.resetZoom()
    assert Preferences(path).zoomText == "100%"


def test_zoom_stays_between_70_and_150_percent(tmp_path):
    prefs = Preferences(tmp_path / "prefs.json")
    for _ in range(20):
        prefs.zoomIn()
    assert prefs.zoomText == "150%"
    for _ in range(20):
        prefs.zoomOut()
    assert prefs.zoomText == "70%"


def test_a_damaged_preferences_file_falls_back_to_the_defaults(tmp_path):
    path = tmp_path / "prefs.json"
    path.write_text("{not json", encoding="utf-8")
    assert not Preferences(path).darkMode
    path.write_text(json.dumps({"dark_mode": "yes", "font_scale": 9}), encoding="utf-8")
    prefs = Preferences(path)
    assert not prefs.darkMode and prefs.zoomText == "100%"


def test_the_release_folder_field_edits_the_sequence(qapp, qtbot, tmp_path):
    from PyQt5.QtCore import QObject

    backend = Backend()
    engine = create_engine(backend, [], Preferences(tmp_path / "prefs.json"))
    try:
        field = engine.rootObjects()[0].findChild(QObject, "releaseField")
        field.setProperty("text", "C:/releases/char_5594")
        field.editingFinished.emit()
        assert backend.releaseDir == "C:/releases/char_5594"
        assert "<release_dir>C:/releases/char_5594</release_dir>" in backend.generateXml()
        assert not any("release_dir" in m.text for m in backend._seq.validate())
    finally:
        for window in engine.rootObjects():
            window.close()
        engine.deleteLater()


def test_xml_errors_are_reported_not_raised(qapp, tmp_path):
    backend = Backend()
    backend._seq.tests[0].description = "bad\x0bchar"
    messages: list = []
    backend.message.connect(messages.append)
    assert backend.generateXml().startswith("Can't generate the XML")
    backend._write(tmp_path / "s.yaml")
    assert any(m.startswith("Couldn't save") for m in messages)
    assert not (tmp_path / "s.yaml").exists()


def test_a_new_sequence_keeps_the_release_folder(qapp):
    backend = Backend()
    backend.setReleaseDir("C:/releases/x")
    backend.newSequence()
    assert backend.releaseDir == "C:/releases/x"


def test_ctrl_s_saves_the_release_folder_being_typed(qapp, qtbot, tmp_path):
    from PyQt5.QtCore import QObject, Qt

    backend = Backend()
    backend._path = tmp_path / "s.yaml"   # saves there, with no Save As dialog
    engine = create_engine(backend, [], Preferences(tmp_path / "prefs.json"))
    try:
        window = engine.rootObjects()[0]
        window.show()
        qtbot.waitExposed(window)
        field = window.findChild(QObject, "releaseField")
        field.forceActiveFocus(Qt.OtherFocusReason)
        field.setProperty("text", "C:/releases/typed")
        qtbot.keyClick(window, Qt.Key_S, Qt.ControlModifier)
        qtbot.waitUntil(lambda: (tmp_path / "s.xml").exists())
        assert "<release_dir>C:/releases/typed</release_dir>" in (tmp_path / "s.xml").read_text(encoding="utf-8")
    finally:
        for w in engine.rootObjects():
            w.close()
        engine.deleteLater()
