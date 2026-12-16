from pathlib import Path

import pytest

from char_harness import excel
from char_harness.model import ALL, Condition, Rule, Sequence, sample_sequence


@pytest.fixture
def seq() -> Sequence:
    return sample_sequence()


def test_rules_expand_to_coverage(seq):
    rx = seq.test("rx_sens")
    assert seq.conditions_for(rx) == ["cold", "rt", "hot", "hot_low_io"]   # sorted by temperature
    assert seq.splits_for(rx) == set("ABCDEF")
    power = seq.test("sleep_current")
    assert seq.conditions_for(power) == ["rt", "hot_low_io"]


def test_all_rule_picks_up_new_conditions(seq):
    seq.upsert_condition(Condition("very_hot", 125))
    assert "very_hot" in seq.conditions_for(seq.test("rx_sens"))
    assert "very_hot" not in seq.conditions_for(seq.test("tx_power"))


def test_toggle_cell_creates_and_clears_override(seq):
    seq.toggle_cell("rx_blocking", "cold")
    assert seq.cell_state(seq.test("rx_blocking"), "cold") == "off"
    seq.toggle_cell("rx_blocking", "cold")
    assert seq.cell_state(seq.test("rx_blocking"), "cold") == "rule"
    assert not seq.overrides


def test_toggle_split_back_to_rule_clears_override(seq):
    seq.toggle_split("tx_power", "B")
    assert seq.splits_for(seq.test("tx_power")) == {"A", "B", "C", "E"}
    seq.toggle_split("tx_power", "B")
    assert "tx_power" not in seq.split_overrides


def test_add_test_inherits_tag_rules(seq):
    seq.add_test("rx_new", "rx")
    assert seq.conditions_for(seq.test("rx_new")) == seq.condition_names
    with pytest.raises(ValueError):
        seq.add_test("rx_new", "rx")


def test_new_untagged_test_is_a_validation_error(seq):
    seq.add_test("orphan", "nobody")
    assert any("orphan runs at no condition" in m.text for m in seq.validate())


def test_remove_condition_cleans_rules_and_overrides(seq):
    seq.toggle_cell("tx_power", "hot")
    seq.remove_condition("hot")
    assert all("hot" not in r.at for r in seq.rules if r.at != ALL)
    assert ("tx_power", "hot") not in seq.overrides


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
    xml = seq.to_xml()
    assert "<env-preset" in xml
    assert "85,5,1.8,3,3,3.3,3.3,3.3,0" in xml  # hot_low_io row with VDD_IO 3.0; soak 300 s as 5 min


def test_yaml_roundtrip(tmp_path: Path, seq):
    seq.toggle_cell("rx_blocking", "cold")
    seq.toggle_split("tx_power", "B")
    path = seq.save(tmp_path / "s.yaml")
    assert path.with_suffix(".xml").exists()
    loaded = Sequence.load(path)
    assert loaded.to_dict() == seq.to_dict()


def test_excel_roundtrip(tmp_path: Path, seq):
    seq.toggle_cell("rx_blocking", "cold")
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
    t = seq.test("sleep_current")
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
    seq.upsert_condition(Condition("usb_low", 25, {"VDD_USB": 3.0, "soak_s": 60}))
    assert "Temperature,Soak Time,VDD_DIG,VDD_VREG,VDD_IO,VDD_PA,VDD_RF,VDD_ANA,VDD_DEC,VDD_USB" in seq.to_xml()
    loaded = Sequence.load(seq.save(tmp_path / "s.yaml"))
    assert loaded.rails == seq.rails
    assert loaded.condition("usb_low").overrides == {"soak_s": 60, "VDD_USB": 3.0}


def test_old_files_without_rails_list_still_load():
    old = {"name": "old", "defaults": {"soak_s": 300, "dut_position": 1, "VDD_DIG": 1.8, "VDD_IO": 3.3},
           "conditions": [{"name": "rt", "temp": 25}], "tests": [], "rules": []}
    seq = Sequence.from_dict(old)
    assert seq.rails == ["VDD_DIG", "VDD_IO"]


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
def test_cell_setting_overrides_one_cell_only(seq):
    seq.set_cell_setting([("rx_sens", "hot")], "supply_voltage_list", "[3.3, 3.4, 3.3]")
    assert seq.cell_value("rx_sens", "hot", "supply_voltage_list") == [3.3, 3.4, 3.3]
    assert seq.cell_value("rx_sens", "cold", "supply_voltage_list") == [3.0, 3.1, 3.0]
    assert seq.has_cell_settings("rx_sens", "hot") and not seq.has_cell_settings("rx_sens", "cold")


def test_cell_setting_equal_to_default_clears_override(seq):
    seq.set_cell_setting([("rx_sens", "hot")], "averaging", "8")
    seq.set_cell_setting([("rx_sens", "hot")], "averaging", "4")
    assert ("rx_sens", "hot") not in seq.cell_settings


@pytest.mark.parametrize("prop,text", [
    ("supply_voltage_list", "[3.0, 3.1"),        # broken list
    ("supply_voltage_list", "3.0"),              # number where a list is expected
    ("volt_trim_dict", "[1, 2]"),                # list where a dict is expected
    ("averaging", "lots"),                       # text where a number is expected
])
def test_cell_setting_rejects_wrong_type(seq, prop, text):
    with pytest.raises(ValueError):
        seq.set_cell_setting([("rx_sens", "hot")], prop, text)
    assert not seq.cell_settings


def test_cell_setting_multi_cell_is_all_or_nothing(seq):
    cells = [("rx_sens", c) for c in seq.condition_names]
    seq.set_cell_setting(cells, "vsm_switch", "SW_B")
    assert all(seq.cell_value(t, c, "vsm_switch") == "SW_B" for t, c in cells)
    seq.reset_cell_setting(cells, "vsm_switch")
    assert not seq.cell_settings


def test_cell_settings_follow_rename_and_removal(seq):
    seq.set_cell_setting([("rx_sens", "rt")], "averaging", "16")
    seq.upsert_condition(Condition("room", 25), original="rt")
    assert seq.cell_value("rx_sens", "room", "averaging") == 16
    seq.remove_condition("room")
    assert not seq.cell_settings


def test_cell_settings_roundtrip_and_xml(tmp_path: Path, seq):
    seq.set_cell_setting([("rx_sens", "hot")], "volt_trim_dict", "{'trim1': 3.2, 'trim2': 3.1, 'trim3': 3.5}")
    assert '<prop value="{\'trim1\': 3.2, \'trim2\': 3.1, \'trim3\': 3.5}" name="TEST_PROPERTIES.volt_trim_dict"/>' \
        in seq.to_xml()
    loaded = Sequence.load(seq.save(tmp_path / "s.yaml"))
    assert loaded.cell_value("rx_sens", "hot", "volt_trim_dict") == {"trim1": 3.2, "trim2": 3.1, "trim3": 3.5}


def test_settings_on_idle_cell_are_flagged(seq):
    seq.set_cell_setting([("tx_power", "hot_low_io")], "averaging", "8")   # tx doesn't run at hot_low_io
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
    ("rx", ["rx_sens", "rx_blocking"], None),
    ("power", ["tx_power", "sleep_current", "active_current"], None),   # name or tag
    ("hot", None, ["hot", "hot_low_io"]),                         # condition label
    ("85", None, ["hot", "hot_low_io"]),                          # exact temperature
    ("-30..-26", None, ["-30C", "-28C", "-26C"]),                 # range
    (">50", None, ["hot", "hot_low_io"]),
    ("rx -20..-16", ["rx_sens", "rx_blocking"], ["-20C", "-18C", "-16C"]),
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
    seq.set_cell_setting([("rx_sens", "-20C")], "averaging", "16")
    seq.toggle_cell("rx_sens", "-30C")                     # manual run/skip override
    names = seq.update_sweep(sid, -30, -10, 5, {"VDD_IO": 3.0})
    assert names == ["-30C", "-25C", "-20C", "-15C", "-10C"]
    assert seq.cell_value("rx_sens", "-20C", "averaging") == 16          # survived
    assert ("rx_sens", "-30C") in seq.overrides                           # survived
    assert "-28C" not in seq.condition_names                             # dropped
    assert all(c.overrides == {"VDD_IO": 3.0} for c in seq.members(sid))


def test_update_sweep_prefix_renames_members(seq):
    seq.add_sweep(0, 10, 10, {})
    sid = seq.sweeps[0].id
    seq.set_cell_setting([("rx_sens", "10C")], "averaging", "8")
    seq.update_sweep(sid, 0, 10, 10, {}, prefix="lowio")
    assert [c.name for c in seq.members(sid)] == ["lowio_0C", "lowio_10C"]
    assert seq.cell_value("rx_sens", "lowio_10C", "averaging") == 8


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
    seq.add_rule(Rule("test", "tx_power", [f"sweep:{sid}"], ["A"]))
    assert {"0C", "10C", "20C"} <= set(seq.conditions_for(seq.test("tx_power")))
    seq.update_sweep(sid, 0, 40, 10, {})
    assert {"30C", "40C"} <= set(seq.conditions_for(seq.test("tx_power")))


def test_remove_and_ungroup_sweep(seq):
    seq.add_sweep(0, 20, 10, {})
    sid = seq.sweeps[0].id
    seq.add_rule(Rule("test", "tx_power", [f"sweep:{sid}"], ["A"]))
    seq.ungroup_sweep(sid)
    assert not seq.sweeps and {"0C", "10C", "20C"} <= set(seq.condition_names)
    assert seq.rules[-1].at == ["0C", "10C", "20C"]
    seq.add_sweep(50, 60, 10, {})
    seq.remove_sweep(seq.sweeps[0].id)
    assert "50C" not in seq.condition_names and not seq.sweeps


def test_sweep_roundtrip(tmp_path: Path, seq):
    seq.add_sweep(-30, -14, 2, {"VDD_IO": 3.0}, prefix="lowio")
    loaded = Sequence.load(seq.save(tmp_path / "s.yaml"))
    assert loaded.to_dict() == seq.to_dict()
    assert len(loaded.members(loaded.sweeps[0].id)) == 9
