"""core/config_form: every field checked at once, nothing coerced, rails against the DUT config (H-CFG-1..3)."""

from __future__ import annotations

import math

import pytest

from debug_harness.core.config_form import default_draft, parse, rails_for, read_draft
from debug_harness.models.config import DutLayout, RailLayout

LAYOUT = DutLayout("dut.json", (RailLayout("VDD_IO", "V0", 3.8), RailLayout("VDD_PA", "V5", 3.3)))


def valid_draft():
    draft = default_draft(LAYOUT)
    draft["output_dir"] = r"C:\out"
    return draft


def test_the_defaults_with_an_output_folder_are_a_valid_config():
    result = parse(valid_draft())
    assert result.valid and result.errors == {}
    config = result.config
    assert config.chamber.temperature_c == 25 and config.chamber.simulated
    assert [r.name for r in config.rails] == ["VDD_IO", "VDD_PA"]


def test_a_new_draft_needs_an_output_folder():
    assert parse(default_draft(LAYOUT)).errors == {"output_dir": "Choose an output folder"}


@pytest.mark.parametrize("text, problem", [
    ("", "Required"), ("abc", "Enter a number"), ("nan", "Enter a finite number"), ("inf", "Enter a finite number"),
    ("200", "From -60 to 150 °C"), ("-61", "From -60 to 150 °C"),
])
def test_a_bad_temperature_says_what_is_wrong(text, problem):
    draft = valid_draft()
    draft["chamber.temperature_c"] = text
    result = parse(draft)
    assert result.config is None
    assert result.errors == {"chamber.temperature_c": problem}


def test_every_problem_is_reported_at_once_not_just_the_first():
    draft = valid_draft()
    draft.update({"chamber.simulated": False, "chamber.soak_min": "-1", "hw.ctune_from_hwconfig": False,
                  "hw.ctune_code": "1.5", "db.enabled": True, "output_dir": " "})
    assert set(parse(draft).errors) == {"chamber.soak_min", "hw.ctune_code", "db.queue", "db.credential_name",
                                        "output_dir"}


def test_parsing_never_changes_what_was_typed():
    draft = valid_draft()
    draft["chamber.temperature_c"] = " 1e1 "
    before = dict(draft)
    assert parse(draft).config.chamber.temperature_c == 10
    assert draft == before


def test_a_rail_above_its_limit_is_refused_with_the_limit():
    draft = valid_draft()
    draft["rails"][1]["voltage_v"] = "3.4"
    assert parse(draft).errors == {"rails.1.voltage_v": "Above this rail's limit (3.3 V)"}


def test_a_rail_current_above_the_supply_limit_is_refused():
    draft = valid_draft()
    draft["rails"][0]["current_limit_a"] = "9"
    assert parse(draft).errors == {"rails.0.current_limit_a": "Above the supply's limit (5 A)"}


def test_a_negative_rail_voltage_is_refused():
    draft = valid_draft()
    draft["rails"][0]["voltage_v"] = "-0.1"
    assert parse(draft).errors == {"rails.0.voltage_v": "At least 0 V"}


def test_an_instrument_role_listed_twice_is_a_problem():
    draft = valid_draft()
    draft["instrument_roles"] = "dmm, supply, dmm"
    assert parse(draft).errors == {"instrument_roles": "Each role once: dmm is listed twice"}


def test_roles_are_split_on_commas_and_trimmed():
    draft = valid_draft()
    draft["instrument_roles"] = " dmm ,supply,, "
    assert parse(draft).config.instrument_roles == ("dmm", "supply")


def test_an_unknown_choice_is_a_problem():
    draft = valid_draft()
    draft["hw.rf_port"] = "RF_9"
    draft["position"] = 7
    assert set(parse(draft).errors) == {"hw.rf_port", "position"}


def test_rails_for_a_new_layout_keep_values_typed_for_rails_of_the_same_name():
    draft = valid_draft()
    draft["rails"][1]["voltage_v"] = "3.1"
    new = DutLayout("other.json", (RailLayout("VDD_PA", "V5", 3.8), RailLayout("VDD_RF", "V4", 3.8)))
    rows = rails_for(new, draft["rails"])
    assert [(r["name"], r["voltage_v"], r["max_voltage_v"]) for r in rows] == [
        ("VDD_PA", "3.1", 3.8), ("VDD_RF", "0.000", 3.8)]


def test_an_invalid_draft_has_no_config_and_no_nan_leaks():
    draft = valid_draft()
    draft["chamber.temperature_c"] = "x"
    result = parse(draft)
    assert result.config is None and not any(isinstance(v, float) and math.isnan(v) for v in result.errors.values())


def test_fields_that_do_not_apply_are_not_checked():
    """Soak of a simulated chamber and the CTUNE code set by the hardware config are greyed out on Setup: a bad
    value left there must not block the configuration."""
    draft = valid_draft()
    draft.update({"chamber.simulated": True, "chamber.soak_min": "-1",
                  "hw.ctune_from_hwconfig": True, "hw.ctune_code": "x"})
    result = parse(draft)
    assert result.errors == {}
    assert draft["chamber.soak_min"] == "-1" and draft["hw.ctune_code"] == "x"    # kept as typed
    draft["chamber.simulated"] = False
    assert parse(draft).errors == {"chamber.soak_min": "From 0 to 1440 min"}


def test_a_draft_from_a_file_takes_the_defaults_for_what_it_lacks():
    draft, problem = read_draft({"position": 2, "chamber.temperature_c": "-20", "unknown": 1})
    assert problem == "" and draft["position"] == 2 and draft["chamber.temperature_c"] == "-20"
    assert "unknown" not in draft and draft["hw.rf_port"] == default_draft()["hw.rf_port"]


@pytest.mark.parametrize("raw, problem", [
    ([], "it isn't a configuration"),
    ({"position": "x"}, "position isn't one of 1 to 4"),
    ({"position": 9}, "position isn't one of 1 to 4"),
    ({"position": True}, "position isn't one of 1 to 4"),
    ({"power_up_dut": "yes"}, "power_up_dut should be true or false"),
    ({"chamber.temperature_c": 25}, "chamber.temperature_c should be text"),
    ({"rails": {}}, "rails isn't a list"),
    ({"rails": [{"name": "VDD"}]}, "rail 1 has no valid supply_channel"),
    ({"rails": ["VDD"]}, "rail 1 isn't a row"),
])
def test_a_draft_from_a_file_that_does_not_fit_is_refused_whole(raw, problem):
    assert read_draft(raw) == (None, problem)


@pytest.mark.parametrize("key, value", [("dut_kind", "efx99"), ("hw.rf_port", "nope"), ("hw.hfxo_mode", ""),
                                        ("hw.dcdc_mode", "x")])
def test_a_list_value_setup_doesnt_offer_is_refused_whole(key, value):
    draft, problem = read_draft({key: value})
    assert draft is None and problem.startswith(f"{key} isn't one of ")
