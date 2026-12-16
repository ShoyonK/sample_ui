"""The editor's XML is the runner's file as TestSequenceLibrary.xsd defines it, and means what the editor shows:
read back by the shared test_sequence library (schema-checked) and expanded the way the runner orders it."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from char_harness.model import Sequence, sample_sequence
from test_sequence.expand import expand
from test_sequence.sequence_xml import parse_sequence


@pytest.fixture
def seq() -> Sequence:
    return sample_sequence()


def runs(seq: Sequence) -> set[tuple[str, float]]:
    """(test, temperature) pairs the runner would run from the editor's XML."""
    steps = expand(parse_sequence(seq.to_xml())).steps
    return {(s.instance.name, s.condition.temperature_c) for s in steps}


def instances(seq: Sequence):
    return parse_sequence(seq.to_xml()).sequences[0].groups[0].instances


def test_the_xml_passes_the_schema_and_reads_back(seq):
    model = parse_sequence(seq.to_xml())   # raises if the XSD rejects it
    s = model.sequences[0]
    assert (s.name, s.dut_position, s.dut_enabled) == ("Debug_Sequence", 1, True)
    assert [i.name for i in s.groups[0].instances] == [t.name for t in seq.tests]


def test_the_runner_runs_each_test_at_the_temperatures_the_editor_shows(seq):
    expected = {(t.name, seq.condition(c).temp) for t in seq.tests for c in seq.conditions_for(t)}
    assert runs(seq) == expected


def test_conditions_become_exclude_by_temperature(seq):
    debug = next(i for i in instances(seq) if i.name == "debug_smoke")   # runs at rt only
    assert json.loads(debug.exclude) == [{"Temperature": -40}, {"Temperature": 85}]
    rx = next(i for i in instances(seq) if i.name == "rx_sens")          # runs everywhere
    assert rx.exclude is None


def test_splits_go_in_include_split_list(seq):
    tx = next(i for i in instances(seq) if i.name == "tx_power")
    assert dict(tx.deprecated_lists) == {"IncludeSplitList": "A,C,E"}


def test_soak_is_written_in_minutes(seq):
    seq.defaults["soak_s"] = 90
    text = parse_sequence(seq.to_xml()).sequences[0].conditions.env_preset.text
    assert "\n25,1.5," in text


def test_cell_settings_become_a_second_instance_with_overrides(seq):
    seq.set_cell_setting([("rx_sens", "cold")], "averaging", "8")
    rx = [i for i in instances(seq) if i.name == "rx_sens"]
    plain, custom = sorted(rx, key=lambda i: i.overrides is not None)
    assert plain.overrides is None and json.loads(plain.exclude) == [{"Temperature": -40}]
    assert [(p.name, p.value) for p in custom.overrides] == [("MEAS_SETTINGS.averaging", "8")]
    assert json.loads(custom.exclude) == [{"Temperature": 25}, {"Temperature": 85}]
    assert ("rx_sens", -40.0) in runs(seq)


def test_same_temperature_conditions_are_flagged_to_resolve_before_release(seq):
    # power tests run at hot_low_io but not hot; both are 85 °C, which the runner can't tell apart
    flagged = [m.text for m in seq.validate() if m.text.startswith("Resolve before release")]
    assert any("sleep_current" in m and "85 °C" in m for m in flagged)
    assert not any("rx_sens" in m for m in flagged)          # runs at both: nothing to resolve
    assert ("sleep_current", 85.0) in runs(seq)               # matched by temperature alone, for now


def test_release_dir_is_written_and_kept(tmp_path: Path, seq):
    assert any("release_dir" in m.text for m in seq.validate())
    seq.release_dir = "C:/releases/char_5594"
    assert parse_sequence(seq.to_xml()).sequences[0].conditions.release_dir == "C:/releases/char_5594"
    assert Sequence.load(seq.save(tmp_path / "s.yaml")).release_dir == "C:/releases/char_5594"
    assert not any("release_dir" in m.text for m in seq.validate())


def test_text_xml_cant_hold_leaves_both_files_untouched(tmp_path: Path, seq):
    seq.tests[0].description = "bad\x0bchar"
    with pytest.raises(ValueError):
        seq.save(tmp_path / "s.yaml")
    assert not (tmp_path / "s.yaml").exists() and not (tmp_path / "s.xml").exists()


def test_soak_minutes_are_exact(seq):
    seq.defaults["soak_s"] = 100
    text = parse_sequence(seq.to_xml()).sequences[0].conditions.env_preset.text
    row = next(r for r in text.splitlines() if r.startswith("25,"))
    assert float(row.split(",")[1]) * 60 == pytest.approx(100, abs=1e-9)


def test_a_fractional_dut_position_is_an_error(seq):
    seq.defaults["dut_position"] = 1.5
    assert seq.has_errors()
    assert any("whole number" in m.text for m in seq.validate())


def test_excel_import_keeps_the_release_folder(tmp_path: Path, seq):
    from char_harness import excel

    seq.release_dir = "C:/releases/x"
    path = excel.export_xlsx(seq, tmp_path / "s.xlsx")
    assert excel.import_xlsx(path, seq).release_dir == "C:/releases/x"
