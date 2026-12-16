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
        assert not any("release_dir" in m["text"] for m in backend.validation)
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
    assert any("can't be written" in m["text"] for m in backend.validation if m["level"] == "error")
    backend._write(tmp_path / "s.xml")
    assert messages[-1] == "Fix validation errors before saving"
    assert not (tmp_path / "s.xml").exists()


def test_a_new_sequence_keeps_the_release_folder(qapp):
    backend = Backend()
    backend.setReleaseDir("C:/releases/x")
    backend.newSequence()
    assert backend.releaseDir == "C:/releases/x"


def test_ctrl_s_saves_the_release_folder_being_typed(qapp, qtbot, tmp_path):
    from PyQt5.QtCore import QObject, Qt

    backend = Backend()
    backend._path = tmp_path / "s.xml"   # saves there, with no Save As dialog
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


# ---------------------------------------------------------------- tests come from the workspace (C-1, C-7)
from char_sample import AVG, RX, plan   # noqa: E402
from harness_api.demo import demo_instances   # noqa: E402


def test_add_test_offers_the_workspace_instances_not_yet_in_the_sequence(qapp):
    backend = Backend()
    offered = [i["name"] for i in backend.instanceChoices]
    in_workspace = [s.name for s in demo_instances()[0]]
    assert offered == [n for n in in_workspace if n not in backend.testNames] and offered
    assert backend.workspaceRoot


def test_an_added_test_gets_its_instances_inputs_and_description(qapp):
    backend = Backend()
    name = backend.instanceChoices[0]["name"]
    assert backend.addTest(name, "rx", "")
    test = backend._seq.test(name)
    assert test.description and AVG in [p.path for p in test.props]
    assert not backend.addTest("T.NoSuchTest.01.LPW.0001.0000.0000.0000", "rx", "")


def test_cell_settings_are_typed_by_the_instance_file(qapp):
    backend = Backend()
    messages: list = []
    backend.message.connect(messages.append)
    backend.selectCell(RX, "hot", "replace")
    rows = {p["key"]: p for s in backend.cellPanel["sections"] for p in s["props"]}
    assert rows[AVG]["value"] == "20" and "Int32" in rows[AVG]["hint"]
    assert not backend.setCellProperty(AVG, "lots", "cells") and messages
    assert backend.setCellProperty(AVG, "40", "cells")
    assert backend._seq.cell_value(RX, "hot", AVG) == "40"


def test_a_test_the_workspace_hasnt_got_is_flagged(qapp):
    backend = Backend()
    backend._seq.add_test("T.GoneTest.01.LPW.0001.0000.0000.0000", "rx")
    assert any("T.GoneTest.01.LPW.0001.0000.0000.0000 isn't in the workspace" in m["text"]
               for m in backend.validation)


def test_save_then_open_brings_back_the_plan_and_the_inputs(qapp, tmp_path):
    backend = Backend()
    backend.setReleaseDir("C:/releases/x")
    backend._write(tmp_path / "s.xml")
    assert (tmp_path / "s.xml").exists() and (tmp_path / "s.plan.json").exists() and not backend.dirty
    again = Backend()
    assert again.openFile(tmp_path / "s.xml")
    assert plan(again._seq) == plan(backend._seq)
    assert again._seq.test(RX).props == backend._seq.test(RX).props
