"""The Sequences page (H-SEQ-1, H-SEQ-2, H-RUN-3): sequences are framework files in the harness's folder, edited
as a run order and run like a single instance, at the configuration's condition."""

from __future__ import annotations

from pathlib import Path

import pytest

from dh_support import PMON, RUN_MS, SWEEP, DebugHarness
from test_sequence import read_sequence

TEMP1 = "T.GpTempSensorTest.01.LPW.0001.0000.0000.0000"
SAMPLES = Path(__file__).parents[1] / "sequence_library" / "samples"


@pytest.fixture
def dh(tmp_path) -> DebugHarness:
    return DebugHarness(tmp_path)


def _make(dh: DebugHarness, name: str = "Bring-up", *instances: str) -> None:
    dh.sequences.startNew()
    dh.sequences.confirmDialog(name)
    for instance in instances:
        dh.sequences.toggle(instance)
    if instances:
        dh.sequences.addPicked()


def _order(dh: DebugHarness):
    return [dh.sequences.entries.get(i)["instance"] for i in range(dh.sequences.entries.rowCount())]


def _file(dh: DebugHarness, name: str = "Bring-up"):
    return read_sequence(dh.home / "sequences" / f"{name}.xml")


def test_a_new_sequence_is_saved_with_its_first_instance_as_a_framework_file(dh):
    dh.configure()
    _make(dh)
    assert dh.sequences.hasSequence and dh.sequences.currentName == "Bring-up"
    assert not (dh.home / "sequences" / "Bring-up.xml").exists()    # the schema needs an instance
    dh.sequences.toggle(PMON)
    dh.sequences.addPicked()
    sequence = _file(dh).sequences[0]
    assert [i.name for g in sequence.groups for i in g.instances] == [PMON]
    assert sequence.dut_position == 1 and sequence.dut_enabled
    assert sequence.conditions.env_preset.text.startswith("Temperature,Soak Time")   # the configuration's
    assert dh.sequences.names == ["Bring-up"]


def test_picked_instances_are_added_in_tree_order_after_the_selected_one(dh):
    _make(dh, "Bring-up", SWEEP, PMON)
    assert _order(dh) == [PMON, SWEEP]                  # the tree's order, not the clicks'
    dh.sequences.select(0)
    dh.sequences.toggle(TEMP1)
    assert dh.sequences.pickedCount == 1
    dh.sequences.addPicked()
    assert _order(dh) == [PMON, TEMP1, SWEEP] and dh.sequences.pickedCount == 0
    assert dh.sequences.selectedIndex == 1


def test_remove_move_and_clear_edit_the_file(dh):
    _make(dh, "Bring-up", PMON, TEMP1, SWEEP)
    dh.sequences.select(2)
    dh.sequences.moveUp()
    assert _order(dh) == [PMON, SWEEP, TEMP1] and dh.sequences.selectedIndex == 1
    dh.sequences.select(0)
    assert not dh.sequences.canMoveUp and dh.sequences.canMoveDown
    dh.sequences.moveDown()
    dh.sequences.remove()
    assert _order(dh) == [SWEEP, TEMP1]
    assert [i.name for g in _file(dh).sequences[0].groups for i in g.instances] == [SWEEP, TEMP1]
    dh.sequences.clear()
    assert _order(dh) == [] and not dh.sequences.canClear
    assert [i.name for g in _file(dh).sequences[0].groups for i in g.instances] == [SWEEP, TEMP1]   # kept


def test_selecting_an_entry_shows_its_xml_in_the_shared_editor(dh):
    _make(dh, "Bring-up", PMON, SWEEP)
    dh.sequences.select(1)
    dh.advance(0)
    assert dh.tests.currentName == SWEEP and SWEEP in dh.tests.text


def test_save_as_copies_and_delete_removes(dh):
    _make(dh, "Bring-up", PMON)
    dh.sequences.startSaveAs()
    dh.sequences.confirmDialog("Bring-up")
    assert dh.sequences.dialog == "saveAs" and dh.sequences.dialogError == "There's already a sequence named Bring-up"
    dh.sequences.confirmDialog("Cold")
    assert dh.sequences.dialog == "" and dh.sequences.currentName == "Cold"
    assert dh.sequences.names == ["Bring-up", "Cold"] and _file(dh, "Cold").sequences[0].name == "Cold"
    dh.sequences.startDelete()
    dh.sequences.confirmDialog("")
    assert dh.sequences.names == ["Bring-up"] and not dh.sequences.hasSequence
    dh.sequences.openSequence("Bring-up")
    assert _order(dh) == [PMON]


@pytest.mark.parametrize("name", ["", "../x", "CON", "a/b"])
def test_a_name_that_isnt_a_plain_file_name_is_refused(dh, name):
    dh.sequences.startNew()
    dh.sequences.confirmDialog(name)
    assert dh.sequences.dialog == "new" and dh.sequences.dialogError.startswith("Use letters, digits")


def _install(dh: DebugHarness, sample: str, name: str) -> None:
    """A sequence file made elsewhere, put in the harness's folder."""
    folder = dh.home / "sequences"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.xml").write_bytes((SAMPLES / sample).read_bytes())
    dh.container.sequences.refresh()


def test_everything_else_in_a_file_is_kept(dh):
    """A file made elsewhere, with two positions, other groups and its own conditions."""
    _install(dh, "sequence_library_coverage.xml", "Coverage")
    dh.sequences.openSequence("Coverage")
    dh.sequences.select(dh.sequences.entries.rowCount() - 1)
    dh.sequences.toggle(PMON)
    dh.sequences.addPicked()
    dh.sequences.remove()
    assert _file(dh, "Coverage") == read_sequence(SAMPLES / "sequence_library_coverage.xml")
    assert "own conditions" in dh.sequences.fileCondition


def test_an_instance_not_in_the_workspace_is_a_problem_and_stops_the_run(dh):
    _install(dh, "test_sequence_1.xml", "Old")
    dh.open_session()
    dh.sequences.openSequence("Old")
    assert dh.sequences.problemText == "2 problems"
    assert dh.sequences.entries.get(0)["problem"] == "Not in the workspace"
    assert not dh.sequences.canRunSequence and dh.sequences.runSequenceWhy == "Fix the sequence's problems first"


def test_run_sequence_shows_the_plan_and_runs_the_steps_in_order(dh):
    dh.open_session()
    _make(dh, "Bring-up", PMON, SWEEP)
    assert dh.sequences.canRunSequence and not dh.sequences.canRunOnce
    dh.sequences.runSequence()
    assert dh.shell.page == "run" and dh.run.planShown and dh.run.title == "Run of Bring-up"
    assert [dh.run.steps.get(i)["instance"] for i in range(2)] == [PMON, SWEEP]
    dh.run.start()
    dh.advance(RUN_MS * 2)
    assert dh.run.outcomeText == "Passed"


def test_run_once_runs_the_sequence_in_a_session_of_its_own(dh):
    dh.configure()
    _make(dh, "Bring-up", PMON)
    assert dh.sequences.canRunOnce and not dh.sequences.canRunSequence
    dh.sequences.runOnce()
    assert dh.run.planShown and dh.run.title == "Run once of Bring-up"


def test_editing_the_sequence_after_the_plan_makes_it_stale(dh):
    dh.open_session()
    _make(dh, "Bring-up", PMON, SWEEP)
    dh.sequences.runSequence()
    dh.sequences.select(0)
    dh.sequences.remove()
    assert not dh.run.canStart
    assert dh.run.startWhy == "Bring-up changed since this plan was made: run it again from Sequences"


def test_edits_to_the_selected_instance_are_saved_before_the_run(dh):
    dh.open_session()
    _make(dh, "Bring-up", PMON, SWEEP)
    dh.sequences.select(0)
    dh.advance(0)
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="40"'))
    dh.sequences.runSequence()
    assert 'value="40"' in dh.fake.instance_text(PMON) and dh.run.planShown
    dh.tests.editText(dh.tests.text.replace('value="40"', 'value="41"'))
    assert dh.run.startWhy == f"{PMON} changed since this plan was made: run it again from Sequences"


def test_an_instance_left_with_edits_on_tests_must_be_saved_there_first(dh):
    dh.open_session()
    _make(dh, "Bring-up", PMON, SWEEP)
    dh.sequences.select(0)
    dh.advance(0)
    dh.tests.editText(dh.tests.text.replace('value="20"', 'value="40"'))
    dh.sequences.select(1)                  # PMON's edits are kept as a draft
    dh.advance(0)
    dh.sequences.runSequence()
    assert not dh.run.planShown
    assert dh.shell.statusMessage == f"{PMON} has edits that aren't saved: run or revert them on Tests first"
