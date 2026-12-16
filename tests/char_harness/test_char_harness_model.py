from pathlib import Path

import pytest

from char_harness import document, excel
from char_harness.model import ALL, SOAK, Condition, Rule, Sequence, sample_sequence

from char_sample import AVG, DEBUG, FREQS, PHY, PMON, RX, RX2, TEMP, TX, plan


def saved_and_read(seq: Sequence, tmp_path: Path) -> Sequence:
    return document.read(document.write(seq, tmp_path / "s.xml")).sequence


def test_rules_expand_to_coverage(seq):
    rx = seq.test(RX)
    assert seq.conditions_for(rx) == ["cold", "rt", "hot", "hot_low_io"]   # sorted by temperature
    assert seq.splits_for(rx) == set("ABCDEF")
    power = seq.test(PMON)
    assert seq.conditions_for(power) == ["rt", "hot_low_io"]


def test_all_rule_picks_up_new_conditions(seq):
    seq.upsert_condition(Condition("very_hot", 125))
    assert "very_hot" in seq.conditions_for(seq.test(RX))
    assert "very_hot" not in seq.conditions_for(seq.test(TX))


def test_toggle_cell_creates_and_clears_override(seq):
    seq.toggle_cell(RX2, "cold")
    assert seq.cell_state(seq.test(RX2), "cold") == "off"
    seq.toggle_cell(RX2, "cold")
    assert seq.cell_state(seq.test(RX2), "cold") == "rule"
    assert not seq.overrides


def test_toggle_split_back_to_rule_clears_override(seq):
    seq.toggle_split(TX, "B")
    assert seq.splits_for(seq.test(TX)) == {"A", "B", "C", "E"}
    seq.toggle_split(TX, "B")
    assert TX not in seq.split_overrides


def test_add_test_inherits_tag_rules(seq):
    seq.add_test("rx_new", "rx")
    assert seq.conditions_for(seq.test("rx_new")) == seq.condition_names
    with pytest.raises(ValueError):
        seq.add_test("rx_new", "rx")


def test_new_untagged_test_is_a_validation_error(seq):
    seq.add_test("orphan", "nobody")
    assert any("orphan runs at no condition" in m.text for m in seq.validate())


def test_remove_condition_cleans_rules_and_overrides(seq):
    seq.toggle_cell(TX, "hot")
    seq.remove_condition("hot")
    assert all("hot" not in r.at for r in seq.rules if r.at != ALL)
    assert (TX, "hot") not in seq.overrides


def test_rename_condition_updates_rules(seq):
    seq.upsert_condition(Condition("room", 25), original="rt")
    assert "room" in seq.rules[1].at and "rt" not in seq.rules[1].at


def test_condition_override_equal_to_default_is_dropped(seq):
    seq.upsert_condition(Condition("x", 25, {"VDD_IO": 3.3}))
    assert seq.condition("x").overrides == {}


def test_out_of_range_rejected(seq):
    with pytest.raises(ValueError):
        seq.upsert_condition(Condition("x", 500))
    with pytest.raises(ValueError):
        seq.set_default("VDD_IO", "9")


def test_run_plan_groups_by_temperature(seq):
    temps = [t for t, _ in seq.run_plan()]
    assert temps == [25, 85, -40]
    assert seq.temp_changes() == 2


def test_xml_contains_env_preset_rows(seq):
    xml = document.to_xml(seq)
    assert "<env-preset" in xml
    assert "85,5,1.8,3,3,3.3,3.3,3.3,0" in xml  # hot_low_io row with VDD_IO 3.0; soak 5 min


def test_save_and_open_keep_the_plan(tmp_path: Path, seq):
    seq.toggle_cell(RX2, "cold")
    seq.toggle_split(TX, "B")
    path = document.write(seq, tmp_path / "s.xml")
    assert path.exists() and document.sidecar_path(path).exists()
    assert plan(document.read(path).sequence) == plan(seq)


def test_excel_roundtrip(tmp_path: Path, seq):
    seq.toggle_cell(RX2, "cold")
    out = excel.export_xlsx(seq, tmp_path / "plan.xlsx")
    imported = excel.import_xlsx(out, seq)
    assert imported.condition_names == seq.condition_names
    for t in seq.tests:
        it = imported.test(t.name)
        assert imported.conditions_for(it) == seq.conditions_for(t)
        assert imported.splits_for(it) == seq.splits_for(t)
        assert it.tag == t.tag
    assert imported.condition("hot_low_io").overrides == {"VDD_IO": 3.0}


def test_update_rule_changes_coverage(seq):
    # power rule: rt + hot_low_io on A → cold only on A, B
    seq.update_rule(1, Rule("tag", "power", ["cold"], ["A", "B"]))
    t = seq.test(PMON)
    assert seq.conditions_for(t) == ["cold"]
    assert seq.splits_for(t) == {"A", "B"}
    with pytest.raises(ValueError):
        seq.update_rule(1, Rule("tag", "power", [], ["A"]))
    with pytest.raises(ValueError):
        seq.update_rule(99, Rule("tag", "power", ALL, ["A"]))


def test_add_rule_validation(seq):
    with pytest.raises(ValueError):
        seq.add_rule(Rule("tag", "rx", [], ["A"]))
    with pytest.raises(ValueError):
        seq.add_rule(Rule("tag", "rx", ALL, []))


def test_blank_condition_name_is_auto_generated(seq):
    seq.upsert_condition(Condition("", 85))
    seq.upsert_condition(Condition("  ", 85, {"VDD_IO": 3.0}))
    seq.upsert_condition(Condition("", -40.5))
    assert {"85C", "85C_2", "-40.5C"} <= set(seq.condition_names)
    assert not seq.condition("85C").labeled and seq.condition("85C").display == "85 °C"
    assert seq.condition("hot").labeled


def test_editing_with_blank_name_renames_and_keeps_rules(seq):
    seq.upsert_condition(Condition("", 25), original="rt")
    assert "25C" in seq.condition_names and "rt" not in seq.condition_names
    assert "25C" in seq.rules[1].at


def test_override_must_be_a_known_rail(seq):
    with pytest.raises(ValueError):
        seq.upsert_condition(Condition("x", 25, {"VDD_NOPE": 1.0}))


def test_sequence_rails_drive_xml_and_roundtrip(tmp_path: Path, seq):
    seq.rails.append("VDD_USB")
    seq.defaults["VDD_USB"] = 3.3
    seq.upsert_condition(Condition("usb_low", 25, {"VDD_USB": 3.0, SOAK: 1}))
    assert "Temperature,Soak Time,VDD_DIG,VDD_VREG,VDD_IO,VDD_PA,VDD_RF,VDD_ANA,VDD_DEC,VDD_USB" in document.to_xml(seq)
    loaded = saved_and_read(seq, tmp_path)
    assert loaded.rails == seq.rails
    assert loaded.condition("usb_low").overrides == {SOAK: 1, "VDD_USB": 3.0}


def test_old_yaml_without_rails_list_imports_in_minutes():
    old = {"name": "old", "defaults": {"soak_s": 300, "dut_position": 1, "VDD_DIG": 1.8, "VDD_IO": 3.3},
           "conditions": [{"name": "rt", "temp": 25, "soak_s": 90}], "tests": [], "rules": []}
    seq = document.from_yaml(old)
    assert seq.rails == ["VDD_DIG", "VDD_IO"]
    assert seq.defaults[SOAK] == 5 and seq.condition("rt").overrides == {SOAK: 1.5}


def test_excel_roundtrip_keeps_extra_rails(tmp_path: Path, seq):
    seq.rails.append("VDD_USB")
    seq.defaults["VDD_USB"] = 3.3
    seq.upsert_condition(Condition("usb_low", 25, {"VDD_USB": 3.0}))
    imported = excel.import_xlsx(excel.export_xlsx(seq, tmp_path / "p.xlsx"), sample_sequence())
    assert imported.rails == seq.rails
    assert imported.condition("usb_low").overrides == {"VDD_USB": 3.0}


@pytest.mark.parametrize("start,end,step,expected", [
    (-40, 85, 25, [-40, -15, 10, 35, 60, 85]),
    (85, -40, 25, [85, 60, 35, 10, -15, -40]),
    (-40, 85, 50, [-40, 10, 60, 85]),          # last step shorter; end always included
    (25, 25, 10, [25]),
    (0, 1, 0.25, [0, 0.25, 0.5, 0.75, 1]),
])
def test_sweep_temps(start, end, step, expected):
    assert Sequence.sweep_temps(start, end, step) == expected


def test_sweep_rejects_bad_step_and_huge_sweeps():
    with pytest.raises(ValueError):
        Sequence.sweep_temps(-40, 85, 0)
    with pytest.raises(ValueError):
        Sequence.sweep_temps(-40, 85, 0.5)


def test_add_sweep_names_and_overrides(seq):
    names = seq.add_sweep(-40, 85, 25, {"VDD_IO": 3.0})
    assert names == ["-40C", "-15C", "10C", "35C", "60C", "85C"]
    assert all(seq.condition(n).overrides == {"VDD_IO": 3.0} for n in names)
    again = seq.add_sweep(-40, 85, 62.5, {}, prefix="lowio")
    assert again == ["lowio_-40C", "lowio_22.5C", "lowio_85C"]


def test_add_sweep_is_all_or_nothing(seq):
    before = list(seq.condition_names)
    with pytest.raises(ValueError):
        seq.add_sweep(100, 200, 25, {})   # 175 °C and up are out of range
    assert seq.condition_names == before


# ---------------------------------------------------------------- per-cell settings
def test_tests_take_their_inputs_from_the_instance_files(seq):
    assert [p.path for p in seq.test(RX).props] == \
        ["MEAS_SETTINGS.DMM_AutoRange", AVG, "MEAS_SETTINGS.DC_meas_Delay_ms", PHY, FREQS]
    assert seq.test(RX).prop(AVG).type_label == "Int32"


def test_cell_setting_overrides_one_cell_only(seq):
    seq.set_cell_setting([(RX, "hot")], FREQS, "[2402e6, 2480e6]")
    assert seq.cell_value(RX, "hot", FREQS) == "[2402e6, 2480e6]"
    assert seq.cell_value(RX, "cold", FREQS) == "[2402e6, 2440e6, 2480e6]"
    assert seq.has_cell_settings(RX, "hot") and not seq.has_cell_settings(RX, "cold")


def test_cell_setting_equal_to_default_clears_override(seq):
    seq.set_cell_setting([(RX, "hot")], AVG, "8")
    seq.set_cell_setting([(RX, "hot")], AVG, "20")
    assert (RX, "hot") not in seq.cell_settings


@pytest.mark.parametrize("prop,text", [
    (FREQS, "[2402e6, 2440e6"),                  # broken list
    (FREQS, "fast"),                             # text where a list of numbers is expected
    (AVG, "2.5"),                                # not a whole number
    (AVG, "lots"),                               # text where a number is expected
    ("MEAS_SETTINGS.DMM_AutoRange", "maybe"),    # not a Boolean
])
def test_cell_setting_rejects_wrong_type(seq, prop, text):
    with pytest.raises(ValueError):
        seq.set_cell_setting([(RX, "hot")], prop, text)
    assert not seq.cell_settings


def test_cell_setting_multi_cell_is_all_or_nothing(seq):
    cells = [(RX, c) for c in seq.condition_names]
    seq.set_cell_setting(cells, PHY, "PHY_Bluetooth_2M")
    assert all(seq.cell_value(t, c, PHY) == "PHY_Bluetooth_2M" for t, c in cells)
    seq.reset_cell_setting(cells, PHY)
    assert not seq.cell_settings


def test_cell_settings_follow_rename_and_removal(seq):
    seq.set_cell_setting([(RX, "rt")], AVG, "16")
    seq.upsert_condition(Condition("room", 25), original="rt")
    assert seq.cell_value(RX, "room", AVG) == "16"
    seq.remove_condition("room")
    assert not seq.cell_settings


def test_cell_settings_roundtrip_and_xml(tmp_path: Path, seq):
    seq.set_cell_setting([(RX, "hot")], FREQS, "[2402e6, 2480e6]")
    assert f'<prop value="[2402e6, 2480e6]" name="{FREQS}"/>' in document.to_xml(seq)
    assert saved_and_read(seq, tmp_path).cell_settings == {(RX, "hot"): {FREQS: "[2402e6, 2480e6]"}}


def test_settings_on_idle_cell_are_flagged(seq):
    seq.set_cell_setting([(TX, "hot_low_io")], AVG, "8")   # tx doesn't run at hot_low_io
    assert any("don't run" in m.text for m in seq.validate())


def test_conditions_stay_sorted_by_temperature(seq):
    seq.upsert_condition(Condition("", 0))
    seq.add_sweep(-30, -14, 2, {})
    seq.upsert_condition(Condition("", 150))
    temps = [c.temp for c in seq.conditions]
    assert temps == sorted(temps)
    seq.upsert_condition(Condition("", -50), original="0C")   # editing re-sorts too
    assert seq.conditions[0].name == "-50C"


def test_equal_temperatures_keep_their_order(seq):
    # hot and hot_low_io are both 85 °C; hot was added first
    names = [c.name for c in seq.conditions if c.temp == 85]
    assert names == ["hot", "hot_low_io"]


def test_prefixed_sweep_names_count_as_labels(seq):
    seq.add_sweep(0, 10, 10, {}, prefix="lowio")
    assert seq.condition("lowio_0C").labeled


# ---------------------------------------------------------------- matrix search
@pytest.fixture
def swept(seq):
    seq.add_sweep(-30, -14, 2, {})
    return seq


@pytest.mark.parametrize("query,tests,conds", [
    ("", None, None),
    ("rx", [RX, RX2], None),
    ("power", [TX, PMON, TEMP], None),                            # name or tag
    ("hot", None, ["hot", "hot_low_io"]),                         # condition label
    ("85", None, ["hot", "hot_low_io"]),                          # exact temperature
    ("-30..-26", None, ["-30C", "-28C", "-26C"]),                 # range
    (">50", None, ["hot", "hot_low_io"]),
    ("rx -20..-16", [RX, RX2], ["-20C", "-18C", "-16C"]),
])
def test_search(swept, query, tests, conds):
    t, c, unmatched = swept.search(query)
    assert t == (tests or swept.test_names)
    assert c == (conds or swept.condition_names)
    assert unmatched == []


def test_search_with_no_match(swept):
    t, c, unmatched = swept.search("zzz")
    assert t == [] and unmatched == ["zzz"]


# ---------------------------------------------------------------- sweeps as one unit
def test_add_sweep_keeps_one_sweep(seq):
    names = seq.add_sweep(-30, -14, 2, {"VDD_IO": 3.0})
    assert len(seq.sweeps) == 1
    sw = seq.sweeps[0]
    assert [c.name for c in seq.members(sw.id)] == names
    assert sw.range_text == "-30 → -14 °C · step 2"


def test_update_sweep_keeps_surviving_temps_and_their_settings(seq):
    seq.add_sweep(-30, -14, 2, {})
    sid = seq.sweeps[0].id
    seq.set_cell_setting([(RX, "-20C")], AVG, "16")
    seq.toggle_cell(RX, "-30C")                     # manual run/skip override
    names = seq.update_sweep(sid, -30, -10, 5, {"VDD_IO": 3.0})
    assert names == ["-30C", "-25C", "-20C", "-15C", "-10C"]
    assert seq.cell_value(RX, "-20C", AVG) == "16"                        # survived
    assert (RX, "-30C") in seq.overrides                           # survived
    assert "-28C" not in seq.condition_names                             # dropped
    assert all(c.overrides == {"VDD_IO": 3.0} for c in seq.members(sid))


def test_update_sweep_prefix_renames_members(seq):
    seq.add_sweep(0, 10, 10, {})
    sid = seq.sweeps[0].id
    seq.set_cell_setting([(RX, "10C")], AVG, "8")
    seq.update_sweep(sid, 0, 10, 10, {}, prefix="lowio")
    assert [c.name for c in seq.members(sid)] == ["lowio_0C", "lowio_10C"]
    assert seq.cell_value(RX, "lowio_10C", AVG) == "8"


def test_update_sweep_is_all_or_nothing(seq):
    seq.add_sweep(0, 10, 10, {})
    sid = seq.sweeps[0].id
    before = list(seq.condition_names)
    with pytest.raises(ValueError):
        seq.update_sweep(sid, 0, 200, 50, {})       # 200 °C is out of range
    assert seq.condition_names == before


def test_rule_on_whole_sweep_follows_edits(seq):
    seq.add_sweep(0, 20, 10, {})
    sid = seq.sweeps[0].id
    seq.add_rule(Rule("test", TX, [f"sweep:{sid}"], ["A"]))
    assert {"0C", "10C", "20C"} <= set(seq.conditions_for(seq.test(TX)))
    seq.update_sweep(sid, 0, 40, 10, {})
    assert {"30C", "40C"} <= set(seq.conditions_for(seq.test(TX)))


def test_remove_and_ungroup_sweep(seq):
    seq.add_sweep(0, 20, 10, {})
    sid = seq.sweeps[0].id
    seq.add_rule(Rule("test", TX, [f"sweep:{sid}"], ["A"]))
    seq.ungroup_sweep(sid)
    assert not seq.sweeps and {"0C", "10C", "20C"} <= set(seq.condition_names)
    assert seq.rules[-1].at == ["0C", "10C", "20C"]
    seq.add_sweep(50, 60, 10, {})
    seq.remove_sweep(seq.sweeps[0].id)
    assert "50C" not in seq.condition_names and not seq.sweeps


def test_sweep_roundtrip(tmp_path: Path, seq):
    seq.add_sweep(-30, -14, 2, {"VDD_IO": 3.0}, prefix="lowio")
    loaded = saved_and_read(seq, tmp_path)
    assert plan(loaded) == plan(seq)
    assert len(loaded.members(loaded.sweeps[0].id)) == 9


def test_an_old_excel_sheet_has_its_soak_in_seconds(tmp_path: Path, seq):
    import openpyxl

    path = excel.export_xlsx(seq, tmp_path / "plan.xlsx")
    book = openpyxl.load_workbook(path)
    for sheet in book.worksheets:
        for row in sheet.iter_rows():
            if row[0].value == excel.SOAK_ROW:
                row[0].value = "Soak"                      # the old editor's row, in seconds
                for cell in row[1:]:
                    if cell.value is not None:
                        cell.value = 90
    book.save(path)
    imported = excel.import_xlsx(path, seq)
    assert imported.value(imported.condition("rt"), SOAK) == 1.5


# ---------------------------------------------------------------- the workspace's instance files
def test_an_unreadable_instance_file_has_no_inputs():
    from char_harness.workspace import inputs_of
    from harness_api import InstanceFile

    assert inputs_of(InstanceFile(RX, "<not xml")) == []
