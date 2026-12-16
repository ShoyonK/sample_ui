"""The editor's XML is the runner's file as TestSequenceLibrary.xsd defines it, and means what the editor shows:
read back by the shared test_sequence library (schema-checked) and expanded the way the runner orders it."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from char_harness import document
from char_harness.model import SOAK, Condition, Sequence
from char_sample import AVG, DEBUG, PMON, RX, RX2, TX
from test_sequence import parse_env_preset
from test_sequence.expand import expand
from test_sequence.sequence_xml import parse_sequence


def xml(seq: Sequence) -> str:
    return document.to_xml(seq)


def problems(seq: Sequence) -> list[str]:
    return [m.text for m in document.issues(seq)]


def runs(seq: Sequence) -> set[tuple[str, float]]:
    """(test, temperature) pairs the runner would run from the editor's XML."""
    steps = expand(parse_sequence(xml(seq))).steps
    return {(s.instance.name, s.condition.temperature_c) for s in steps}


def instances(seq: Sequence):
    return parse_sequence(xml(seq)).sequences[0].groups[0].instances


def test_the_xml_passes_the_schema_and_reads_back(seq):
    model = parse_sequence(xml(seq))   # raises if the XSD rejects it
    s = model.sequences[0]
    assert (s.name, s.dut_position, s.dut_enabled) == ("Debug_Sequence", 1, True)
    assert [i.name for i in s.groups[0].instances] == [t.name for t in seq.tests]


def test_the_runner_runs_each_test_at_the_temperatures_the_editor_shows(seq):
    expected = {(t.name, seq.condition(c).temp) for t in seq.tests for c in seq.conditions_for(t)}
    assert runs(seq) == expected


def test_conditions_become_exclude_by_temperature(seq):
    debug = next(i for i in instances(seq) if i.name == DEBUG)   # runs at rt only
    assert json.loads(debug.exclude) == [{"Temperature": -40}, {"Temperature": 85}]
    rx = next(i for i in instances(seq) if i.name == RX)          # runs everywhere
    assert rx.exclude is None


def test_splits_go_in_include_split_list(seq):
    tx = next(i for i in instances(seq) if i.name == TX)
    assert dict(tx.deprecated_lists) == {"IncludeSplitList": "A,C,E"}


def test_soak_is_written_in_minutes(seq):
    seq.defaults[SOAK] = 1.5
    text = parse_sequence(xml(seq)).sequences[0].conditions.env_preset.text
    assert "\n25,1.5," in text


def test_cell_settings_become_a_second_instance_with_overrides(seq):
    seq.set_cell_setting([(RX, "cold")], AVG, "8")
    rx = [i for i in instances(seq) if i.name == RX]
    plain, custom = sorted(rx, key=lambda i: i.overrides is not None)
    assert plain.overrides is None and json.loads(plain.exclude) == [{"Temperature": -40}]
    assert [(p.name, p.value) for p in custom.overrides] == [(AVG, "8")]
    assert json.loads(custom.exclude) == [{"Temperature": 25}, {"Temperature": 85}]
    assert (RX, -40.0) in runs(seq)


def test_same_temperature_conditions_are_flagged_to_resolve_before_release(seq):
    # power tests run at hot_low_io but not hot; both are 85 °C, which the runner can't tell apart
    flagged = [m for m in problems(seq) if m.startswith("Resolve before release")]
    assert any(PMON in m and "85 °C" in m for m in flagged)
    assert not any(RX in m for m in flagged)          # runs at both: nothing to resolve
    assert (PMON, 85.0) in runs(seq)               # matched by temperature alone, for now


def test_release_dir_is_written_and_kept(tmp_path: Path, seq):
    assert any("release_dir" in m for m in problems(seq))
    seq.release_dir = "C:/releases/char_5594"
    assert parse_sequence(xml(seq)).sequences[0].conditions.release_dir == "C:/releases/char_5594"
    assert document.read(document.write(seq, tmp_path / "s.xml")).sequence.release_dir == "C:/releases/char_5594"
    assert not any("release_dir" in m for m in problems(seq))


def test_text_xml_cant_hold_leaves_both_files_untouched(tmp_path: Path, seq):
    seq.tests[0].description = "bad\x0bchar"
    with pytest.raises(ValueError):
        document.write(seq, tmp_path / "s.xml")
    assert not (tmp_path / "s.xml").exists() and not (tmp_path / "s.plan.json").exists()
    assert any("can't be written" in m for m in problems(seq))


def test_soak_minutes_are_exact(seq):
    seq.defaults[SOAK] = 100 / 60
    text = parse_sequence(xml(seq)).sequences[0].conditions.env_preset.text
    row = next(r for r in text.splitlines() if r.startswith("25,"))
    assert float(row.split(",")[1]) * 60 == pytest.approx(100, abs=1e-9)


def test_a_fractional_dut_position_is_an_error(seq):
    seq.defaults["dut_position"] = 1.5
    assert any(m.level == "error" and "whole number" in m.text for m in document.issues(seq))


def test_excel_import_keeps_the_release_folder(tmp_path: Path, seq):
    from char_harness import excel

    seq.release_dir = "C:/releases/x"
    path = excel.export_xlsx(seq, tmp_path / "s.xlsx")
    assert excel.import_xlsx(path, seq).release_dir == "C:/releases/x"


# ---------------------------------------------------------------- the file is the XML (C-3, C-4)
def test_current_limits_and_split_enable_are_kept(tmp_path: Path, seq):
    hot = seq.condition("hot")
    hot.current_limits, hot.split_enable = {"VDD_IO": 0.5}, "1"
    table, _ = parse_env_preset(parse_sequence(xml(seq)).sequences[0].conditions.env_preset.text, "env")
    assert table.columns[-1] == "Split_Enable"
    row = next(r for r in table.conditions if r.temperature_c == 85 and r.split_enable == "1")
    assert next(c for c in row.channels if c.name == "VDD_IO").current_limit_a == 0.5
    path = document.write(seq, tmp_path / "s.xml")
    document.sidecar_path(path).unlink()                  # from the XML alone
    back = next(c for c in document.read(path).sequence.conditions if c.split_enable == "1")
    assert back.current_limits == {"VDD_IO": 0.5}


def test_an_xml_without_its_plan_opens_with_conditions_named_by_temperature(tmp_path: Path, seq):
    path = document.write(seq, tmp_path / "s.xml")
    document.sidecar_path(path).unlink()
    opened = document.read(path)
    assert [c.name for c in opened.sequence.conditions] == ["-40C", "25C", "85C", "85C_2"]
    assert runs(opened.sequence) == runs(seq)
    assert opened.notes


def test_an_xml_edited_elsewhere_wins_over_its_stale_plan(tmp_path: Path, seq):
    path = document.write(seq, tmp_path / "s.xml")
    path.write_text(path.read_text(encoding="utf-8").replace(f"<TestInstanceName>{DEBUG}",
                                                             f"<TestInstanceName>{DEBUG}", 1) + "\n", encoding="utf-8")
    opened = document.read(path)
    assert "rt" not in opened.sequence.condition_names       # the stale plan's names aren't used
    assert runs(opened.sequence) == runs(seq) and opened.notes


def test_unused_conditions_live_in_the_plan(tmp_path: Path, seq):
    seq.upsert_condition(Condition("spare", 50))
    for test in (RX, RX2):                        # the rx rule runs at every condition
        seq.toggle_cell(test, "spare")
    assert "\n50," not in xml(seq)                 # nothing runs there, so the runner doesn't see it
    assert "spare" in document.read(document.write(seq, tmp_path / "s.xml")).sequence.condition_names


def test_old_yaml_is_imported_once(tmp_path: Path):
    path = tmp_path / "old.yaml"
    path.write_text("name: old\ndefaults: {soak_s: 120, dut_position: 1, VDD_IO: 3.3}\n"
                    "conditions: [{name: rt, temp: 25}]\n"
                    f"tests: [{{name: {RX}, tag: rx}}]\nrules: [{{tag: rx, at: all, splits: A}}]\n", encoding="utf-8")
    opened = document.read(path)
    assert opened.path == tmp_path / "old.xml" and opened.sequence.defaults[SOAK] == 2
    assert opened.sequence.conditions_for(opened.sequence.test(RX)) == ["rt"]


def test_the_librarys_checks_are_the_documents_issues(seq):
    assert any("IncludeSplitList" in m for m in problems(seq))     # deprecated in the XSD, kept as the user chose
