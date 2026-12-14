"""Integration: what the user set survives a restart (a new container on the same home), as in SiBench."""

from __future__ import annotations

import json

import pytest

from debug_harness.domains.setup.service import SAVE_DELAY_MS
from dh_support import PMON, SWEEP, DebugHarness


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


def test_the_last_instance_comes_back_after_a_restart(qapp, tmp_path):
    first = DebugHarness(tmp_path)
    first.choose(PMON)
    first.container.stop()
    second = DebugHarness(tmp_path)
    assert second.tests.currentName == PMON and second.tests.missingNote == ""


def test_a_remembered_instance_that_is_gone_is_shown_as_missing_not_selected(qapp, tmp_path):
    first = DebugHarness(tmp_path)
    first.choose(PMON)
    first.container.stop()
    second = DebugHarness(tmp_path, start=False)
    del second.fake._summaries[PMON]            # someone removed it from the workspace meanwhile
    second.container.start()
    second.advance(0)
    assert not second.tests.hasCurrent and second.tests.currentName == ""
    assert second.tests.missingNote == f"The last instance, {PMON}, isn't in the workspace any more. Choose another."
    second.choose(SWEEP)
    assert second.tests.missingNote == ""


def test_a_profile_remembers_its_last_instance(qapp, tmp_path):
    h = DebugHarness(tmp_path)
    h.configure()
    h.choose(PMON)
    h.setup.openProfiles("save")
    h.setup.saveProfile("pmon")
    h.choose(SWEEP)
    h.setup.openProfiles("load")
    h.setup.loadProfile("pmon")
    h.advance(0)
    assert h.tests.currentName == PMON


def test_a_profile_without_a_last_instance_leaves_the_selection_alone(qapp, tmp_path):
    h = DebugHarness(tmp_path)
    h.configure()
    h.setup.openProfiles("save")
    h.setup.saveProfile("plain")
    h.choose(SWEEP)
    h.setup.openProfiles("load")
    h.setup.loadProfile("plain")
    assert h.tests.currentName == SWEEP


def test_a_hand_edited_last_instance_that_is_not_text_is_ignored(qapp, tmp_path):
    (tmp_path / "draft.json").write_text(json.dumps({"schema": 1, "draft": {}, "selection": {"instance": 7}}))
    h = DebugHarness(tmp_path)
    assert not h.tests.hasCurrent and h.tests.missingNote == ""


@pytest.mark.parametrize("draft", [[], "", 0, False])
def test_an_empty_draft_of_the_wrong_kind_is_set_aside_too(qapp, tmp_path, draft):
    (tmp_path / "draft.json").write_text(json.dumps({"schema": 1, "draft": draft}))
    h = DebugHarness(tmp_path, start=False)
    assert h.shell.statusMessage == "The saved configuration was set aside: it isn't a configuration"
