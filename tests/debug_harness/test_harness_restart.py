"""Integration: what the user set survives a restart (a new container on the same home), as in SiBench."""

from __future__ import annotations

import json

from debug_harness.domains.setup.service import SAVE_DELAY_MS
from dh_support import DebugHarness


def test_the_draft_survives_a_restart_even_when_invalid(qapp, tmp_path):
    first = DebugHarness(tmp_path)
    first.setup.setText("chamber.temperature_c", "hot")
    first.setup.setRailVoltage(1, "1.8")
    first.container.stop()
    second = DebugHarness(tmp_path)
    assert second.setup.values["chamber.temperature_c"] == "hot"
    assert second.setup.errors["chamber.temperature_c"] == "Enter a number"
    assert second.setup.rails.get(1)["voltage"] == "1.8"


def test_theme_and_text_size_survive_a_restart(qapp, tmp_path):
    first = DebugHarness(tmp_path)
    first.shell.toggleDarkMode()
    first.shell.zoomIn()
    second = DebugHarness(tmp_path)
    assert second.shell.darkMode and second.shell.zoomText == "110%"


def test_the_working_position_comes_back_with_the_draft(qapp, tmp_path):
    first = DebugHarness(tmp_path)
    first.setup.setChoice("position", "2")
    first.container.stop()
    assert DebugHarness(tmp_path).shell.benchText == "LAB-FAKE-01 · Pos 2 · EFR32"


def test_a_draft_from_a_newer_version_is_set_aside_with_a_message(qapp, tmp_path):
    (tmp_path / "draft.json").write_text(json.dumps({"schema": 99, "draft": {}}))
    h = DebugHarness(tmp_path, start=False)
    assert h.shell.statusMessage.startswith("The saved configuration was set aside")
    assert h.setup.values["chamber.temperature_c"] == "25"


def test_a_draft_that_does_not_fit_is_set_aside_instead_of_crashing(qapp, tmp_path):
    (tmp_path / "draft.json").write_text(json.dumps({"schema": 1, "draft": {"position": "x", "rails": 3}}))
    h = DebugHarness(tmp_path, start=False)
    assert h.shell.statusMessage == "The saved configuration was set aside: position isn't one of 1 to 4"
    assert h.setup.values["position"] == "1"


def test_the_draft_is_written_after_a_pause_not_on_every_keystroke(qapp, tmp_path):
    h = DebugHarness(tmp_path)
    h.advance(SAVE_DELAY_MS)
    draft = tmp_path / "draft.json"
    before = draft.read_text()
    for text in ("-", "-2", "-20"):
        h.setup.setText("chamber.temperature_c", text)
        h.advance(SAVE_DELAY_MS // 2)
    assert draft.read_text() == before
    h.advance(SAVE_DELAY_MS)
    assert json.loads(draft.read_text())["draft"]["chamber.temperature_c"] == "-20"


def test_a_change_still_waiting_is_written_on_shutdown(qapp, tmp_path):
    first = DebugHarness(tmp_path)
    first.setup.setText("chamber.temperature_c", "-20")
    first.container.stop()
    assert DebugHarness(tmp_path).setup.values["chamber.temperature_c"] == "-20"
