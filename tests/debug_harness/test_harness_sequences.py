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
    assert dh.shell.page == "setup" and dh.run.planShown and dh.run.title == "Run of Bring-up"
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


# ---- a file's groups, positions and overrides ----------------------------------------------------------------------

def _write(dh: DebugHarness, name: str, *sequences) -> None:
    """A sequence file made elsewhere: `sequences` are (position, [(group, selected, [(instance, overrides)])])."""
    from test_sequence import (ArrayOfTestSequence, Conditions, EnvPreset, OverrideProp, TestGroup, TestInstance,
                               TestSequence, write_sequence)
    classes = {i.name: i.test_class for i in dh.container.tests.instances}
    model = ArrayOfTestSequence(sequences=tuple(
        TestSequence(name=name, dut_position=position, dut_enabled=True, conditions=Conditions(
            EnvPreset("Room", "Temperature,Soak Time\n25,0"), dh.container.tests.root), groups=tuple(
            TestGroup(group, tuple(TestInstance(group_name=group, name=instance,
                                                test_type=classes.get(instance, "GpTest"), selected=True,
                                                description="", overrides=tuple(OverrideProp(n, v)
                                                                                for n, v in overrides) or None)
                                   for instance, overrides in instances), selected=selected)
            for group, selected, instances in groups))
        for position, groups in sequences))
    folder = dh.home / "sequences"
    folder.mkdir(parents=True, exist_ok=True)
    write_sequence(model, folder / f"{name}.xml")
    dh.container.sequences.refresh()


def _groups(dh: DebugHarness, name: str, index: int = 0):
    return [(g.name, g.is_selected, [i.name for i in g.instances]) for g in _file(dh, name).sequences[index].groups]


def test_two_groups_of_one_name_stay_apart_and_an_instance_added_after_one_that_doesnt_run_runs(dh):
    _write(dh, "Night", (1, [("Radio", True, [(PMON, ())]), ("Radio", False, [(SWEEP, ())])]))
    dh.sequences.openSequence("Night")
    dh.sequences.select(1)
    dh.sequences.toggle(TEMP1)
    dh.sequences.addPicked()
    assert _groups(dh, "Night") == [("Radio", True, [PMON]), ("Radio", False, [SWEEP]),
                                    ("Debug Harness", True, [TEMP1])]
    assert [dh.sequences.entries.get(i)["runs"] for i in range(3)] == [True, False, True]


def test_an_entry_that_doesnt_run_neither_blocks_the_run_nor_stales_its_plan(dh):
    """Found in review: unsaved edits to an instance in a group that isn't selected refused the run, and editing it
    made the plan unstartable, though it wasn't going to run."""
    _write(dh, "Night", (1, [("Radio", True, [(PMON, ())]), ("Off", False, [(SWEEP, ())])]))
    dh.open_session()
    dh.sequences.openSequence("Night")
    dh.sequences.select(1)                  # SWEEP, which doesn't run
    dh.advance(0)
    dh.tests.editText(dh.tests.text.replace("</", "<!-- edited --></", 1))
    dh.sequences.select(0)                  # its edits are kept as a draft
    dh.advance(0)
    dh.sequences.runSequence()
    dh.advance(0)
    assert dh.run.planShown and dh.run.canStart, dh.shell.statusMessage
    dh.sequences.select(1)
    dh.advance(0)
    dh.tests.editText(dh.tests.text.replace("<!-- edited -->", "<!-- again -->"))
    assert dh.run.canStart, dh.run.startWhy


def test_a_files_overrides_are_sent_with_the_run_and_shown_on_the_plan(dh):
    _write(dh, "Hot", (1, [("Radio", True, [(PMON, [("TEST_PROPERTIES.gain", "5")]), (SWEEP, ())])]))
    dh.open_session()
    dh.sequences.openSequence("Hot")
    dh.sequences.runSequence()
    plan = dh.container.runs.proposal.activity.plan
    assert [s.overrides for s in plan.steps] == [(("TEST_PROPERTIES.gain", "5"),), ()]
    assert dh.run.steps.get(0)["note"] == "Overrides: TEST_PROPERTIES.gain = 5"
    assert dh.run.steps.get(1)["note"] == ""


def test_the_list_follows_the_windows_position_and_other_positions_problems_dont_stop_a_run(dh):
    _write(dh, "Both", (1, [("Radio", True, [(PMON, ())])]), (2, [("Radio", True, [("T.Nope.01", ())])]))
    dh.open_session()
    dh.sequences.openSequence("Both")
    assert _order(dh) == [PMON] and dh.sequences.problemText == "" and dh.sequences.canRunSequence
    dh.container.state.set_position(2)
    assert _order(dh) == ["T.Nope.01"] and dh.sequences.problemText == "1 problem"


def test_an_instance_that_doesnt_run_doesnt_stop_the_run(dh):
    _write(dh, "Old", (1, [("Radio", True, [(PMON, ())]), ("Gone", False, [("T.Nope.01", ())])]))
    dh.open_session()
    dh.sequences.openSequence("Old")
    assert dh.sequences.problemText == "" and dh.sequences.canRunSequence


def test_moving_an_entry_makes_the_plan_stale_even_with_the_same_instance_shown(dh):
    dh.open_session()
    _make(dh, "Bring-up", PMON, SWEEP)
    dh.sequences.select(1)
    dh.sequences.runSequence()
    assert dh.run.canStart
    dh.sequences.moveUp()
    assert not dh.run.canStart
    assert dh.run.startWhy == "Bring-up changed since this plan was made: run it again from Sequences"
    dh.sequences.openSequence("Bring-up")
    assert dh.run.startWhy == "Bring-up changed since this plan was made: run it again from Sequences"


def test_choosing_the_open_sequence_again_reads_it_back_after_clear(dh):
    _make(dh, "Bring-up", PMON, SWEEP)
    dh.sequences.clear()
    assert "choose it again" in dh.shell.statusMessage
    dh.sequences.openSequence("Bring-up")
    assert _order(dh) == [PMON, SWEEP]


def test_a_file_changed_by_another_program_isnt_overwritten(dh):
    _make(dh, "Bring-up", PMON)
    _write(dh, "Bring-up", (1, [("Radio", True, [(SWEEP, ())])]))
    dh.sequences.toggle(TEMP1)
    dh.sequences.addPicked()
    assert dh.shell.statusMessage.startswith("Bring-up changed on disk since it was opened")
    assert _groups(dh, "Bring-up") == [("Radio", True, [SWEEP])]
    assert dh.sequences.pickedCount == 1                # kept, to add again once it's read
    dh.sequences.openSequence("Bring-up")
    dh.sequences.addPicked()
    assert _order(dh) == [SWEEP, TEMP1]


def test_a_name_another_program_used_since_is_refused(dh):
    _write(dh, "Night", (1, [("Radio", True, [(PMON, ())])]))
    (dh.home / "sequences" / "Late.xml").write_bytes((dh.home / "sequences" / "Night.xml").read_bytes())
    dh.sequences.startNew()
    dh.sequences.confirmDialog("late")
    assert dh.sequences.dialogError == "There's already a sequence named late"


def test_a_sequence_made_before_setup_gets_the_configurations_condition_when_saved(dh):
    _make(dh, "Early")
    dh.configure()
    dh.sequences.toggle(PMON)
    dh.sequences.addPicked()
    assert _file(dh, "Early").sequences[0].conditions.env_preset.text.startswith("Temperature,Soak Time")


def test_an_entry_the_workspace_doesnt_have_shows_no_other_instances_xml(dh):
    _install(dh, "test_sequence_1.xml", "Old")
    dh.choose(PMON)
    dh.sequences.openSequence("Old")
    dh.sequences.select(0)
    assert dh.sequences.selectedInstance != dh.tests.currentName     # the page shows "Not in the workspace"


def test_the_xml_pane_shows_the_selected_entry_again_after_tests_showed_another(dh):
    _make(dh, "Bring-up", PMON, SWEEP)
    assert dh.sequences.selectedInstance == SWEEP
    dh.choose(PMON)                                     # on the Tests page
    assert not dh.sequences.selectedMissing             # it's in the workspace, just not shown
    dh.sequences.reselect()                             # back on Sequences
    dh.advance(0)
    assert dh.tests.currentName == SWEEP


def test_a_sequence_opened_before_the_workspace_is_listed_shows_its_entry_once_it_is(tmp_path):
    dh = DebugHarness(tmp_path, start=False)
    _write(dh, "Night", (1, [("Radio", True, [(SWEEP, ())])]))
    dh.sequences.openSequence("Night")
    dh.container.start()
    dh.advance(0)
    assert dh.tests.currentName == SWEEP and not dh.sequences.selectedMissing


def test_an_emptied_list_isnt_saved_over_a_change_on_disk(dh):
    _make(dh, "Bring-up", PMON, SWEEP)
    dh.sequences.clear()
    _write(dh, "Bring-up", (1, [("Radio", True, [(TEMP1, ())])]))
    dh.sequences.toggle(PMON)
    dh.sequences.addPicked()
    assert dh.shell.statusMessage.startswith("Bring-up changed on disk since it was opened")
    assert _groups(dh, "Bring-up") == [("Radio", True, [TEMP1])]


def test_a_new_sequence_isnt_saved_over_a_file_another_program_made_meanwhile(dh):
    _make(dh, "Late")
    _write(dh, "Late", (1, [("Radio", True, [(SWEEP, ())])]))
    dh.sequences.toggle(PMON)
    dh.sequences.addPicked()
    assert dh.shell.statusMessage.startswith("Another program saved a sequence named Late meanwhile")
    assert _groups(dh, "Late") == [("Radio", True, [SWEEP])]


def test_an_emptied_list_is_dropped_when_the_window_moves_to_another_position(dh):
    _write(dh, "Both", (1, [("Radio", True, [(PMON, ())])]), (2, [("Radio", True, [(SWEEP, ())])]))
    dh.sequences.openSequence("Both")
    dh.sequences.clear()
    dh.container.state.set_position(2)
    assert _order(dh) == [SWEEP]
    dh.sequences.toggle(TEMP1)
    dh.sequences.addPicked()
    assert _groups(dh, "Both", 0) == [("Radio", True, [PMON])]      # position 1's list is as it was
    assert [i for _, _, names in _groups(dh, "Both", 1) for i in names] == [SWEEP, TEMP1]


def _sent(dh: DebugHarness):
    """What the harness sends to resolve: the sequences, in order."""
    sent = []
    real = dh.fake.resolve

    def resolve(sequence, *args, **kwargs):
        sent.append(sequence)
        return real(sequence, *args, **kwargs)
    dh.fake.resolve = resolve
    return sent


def test_a_run_sends_the_sequence_and_the_station_decides_what_runs(dh):
    _write(dh, "Night", (1, [("Radio", True, [(PMON, [("TEST_PROPERTIES.gain", "5")])]), ("Off", False, [(SWEEP, ())])]),
           (2, [("Radio", True, [(TEMP1, ())])]))
    dh.open_session()
    sent = _sent(dh)
    dh.sequences.openSequence("Night")
    dh.sequences.runSequence()
    (sequence,) = sent
    assert len(sequence.sequences) == 1                      # the position's TestSequence only
    run = sequence.sequences[0]
    assert run.dut_position == 1 and run.conditions.env_preset.name == "Debug Harness condition"
    from debug_harness.core.sequence_doc import condition_table
    assert run.conditions.env_preset.text == condition_table(dh.container.config.config)   # the configuration's
    assert [(g.name, g.is_selected, [i.name for i in g.instances]) for g in run.groups] == \
        [("Radio", True, [PMON]), ("Off", False, [SWEEP])]   # all of it: the station leaves out what doesn't run
    plan = dh.container.runs.proposal.activity.plan
    assert [(s.instance, s.overrides) for s in plan.steps] == [(PMON, (("TEST_PROPERTIES.gain", "5"),))]


def test_a_files_own_filters_and_conditions_arent_sent(dh):
    from dataclasses import replace
    _write(dh, "Night", (1, [("Radio", True, [(PMON, ())])]))
    files = dh.container.files
    model = files.load_sequence("Night")
    seq = model.sequences[0]
    group = seq.groups[0]
    filtered = replace(group.instances[0], include="Temperature\n25", exclude="Temperature\n85")
    files.save_sequence("Night", replace(model, sequences=(replace(seq, groups=(replace(group, instances=(
        filtered,)),)),)))
    dh.open_session()
    sent = _sent(dh)
    dh.sequences.openSequence("Night")
    dh.sequences.runSequence()
    instance = sent[0].sequences[0].groups[0].instances[0]
    assert instance.include is None and instance.exclude is None
    assert sent[0].sequences[0].conditions.env_preset.text != "Temperature,Soak Time\n25,0"


def test_run_test_sends_a_sequence_of_that_one_instance(dh):
    dh.open_session()
    sent = _sent(dh)
    dh.choose(PMON)
    dh.tests.runTest()
    (sequence,) = sent
    assert [[i.name for i in g.instances] for g in sequence.sequences[0].groups] == [[PMON]]


def test_a_file_changed_on_disk_since_the_editor_read_it_isnt_run(dh):
    dh.open_session()
    dh.choose(PMON)
    dh.fake.edit_on_disk(PMON, dh.tests.text.replace('value="20"', 'value="30"'))
    dh.tests.runTest()
    plan = dh.container.runs.proposal.activity.plan
    assert not plan.runnable and [i.code for i in plan.issues] == ["hash_mismatch"]
