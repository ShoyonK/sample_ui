"""Text values parsed into types in one place: the env-preset table, prop values, Include / Exclude (L-2)."""

import pytest

from test_sequence import Channel, parse_env_preset, parse_filter, parse_value
from test_sequence.filters import runs_at


def _table(text, **kwargs):
    table, issues = parse_env_preset(text, "p", **kwargs)
    return table, [(i.severity, i.message) for i in issues]


# ---------------------------------------------------------------- env-preset, by the runner's rules


def test_the_first_two_columns_are_temperature_and_soak_in_minutes_whatever_they_are_called():
    table, issues = _table("T,Wait,VDD_IO\n-40,2,3.3")
    assert issues == []
    [c] = table.conditions
    assert (c.temperature_c, c.soak_s, c.channels) == (-40.0, 120.0, (Channel("VDD_IO", 3.3),))
    assert table.columns == ("T", "Wait", "VDD_IO")


def test_a_cell_can_carry_a_current_limit_and_an_empty_cell_sets_nothing():
    table, issues = _table("Temperature,Soak Time,VDD_DIG,VDD_VREG,VDD_DEC\n25,0.1,3,1.8@0.04,")
    assert issues == []
    assert table.conditions[0].channels == (Channel("VDD_DIG", 3.0), Channel("VDD_VREG", 1.8, 0.04))


def test_split_enable_is_kept_as_text_and_isnt_a_channel():
    table, _ = _table("Temperature,Soak Time,Split_Enable,VDD_IO\n25,0,A,3.3")
    c = table.conditions[0]
    assert c.split_enable == "A" and [ch.name for ch in c.channels] == ["VDD_IO"]


def test_rows_are_read_after_stripping_and_duplicate_rows_stay_separate():
    table, issues = _table("\n  Temperature,Soak Time,VDD_IO\n        25,1.0,3.3\n        25,1.0,3.3\n\n")
    assert issues == []
    assert [c.row for c in table.conditions] == [0, 1]


def test_header_names_are_stripped_for_channels():
    table, _ = _table("Temperature,Soak Time, VDD_IO \n25,1,3.3")
    assert table.conditions[0].channels[0].name == "VDD_IO"


def test_a_row_without_a_channel_is_an_error_unless_allowed():
    _, issues = _table("Temperature,Soak Time,VDD_IO\n25,1,")
    assert issues == [("error", "Row 1 (25,1,) sets no channel; a condition needs at least one voltage")]
    table, issues = _table("Temperature,Soak Time,VDD_IO\n25,1,", require_channel=False)
    assert issues == [] and table.conditions[0].channels == ()


@pytest.mark.parametrize("row, expected", [
    ("x,1,3", "the temperature (Temperature) isn't a number"),
    ("25,,3", "the soak time (Soak Time) isn't a number of minutes"),
    ("25,1,three", "the voltage of VDD_IO isn't a number"),
    ("25,1,3@lots", "the current limit of VDD_IO isn't a number"),
    ("25,1,3@0.1@2", "VDD_IO has more than one @"),
    ("25,1,nan", "the voltage of VDD_IO isn't a number"),
    ("25", "the soak time (Soak Time) isn't a number of minutes"),
])
def test_cells_that_arent_numbers_are_errors_and_the_row_is_left_out(row, expected):
    table, issues = _table(f"Temperature,Soak Time,VDD_IO\n{row}\n30,1,3")
    assert [c.temperature_c for c in table.conditions] == [30.0]
    assert any(severity == "error" and expected in message for severity, message in issues)


def test_what_the_runner_passes_over_silently_is_reported():
    table, issues = _table("Temperature,Soak Time,VDD_IO,VDD_IO\n25,1,3,3.1,9")
    assert ("warning", "Column VDD_IO appears more than once; the runner uses only the last") in issues
    assert any(s == "warning" and "more cells than the header" in m for s, m in issues)
    assert table.conditions[0].channels == (Channel("VDD_IO", 3.1),)   # the last one, like the runner


def test_a_table_with_no_conditions_or_columns_says_so():
    assert _table("")[1] == [("error", "The table is empty: it needs a header line and at least one condition")]
    assert _table("Temperature")[1][0][0] == "error"
    assert _table("Temperature,Soak Time,VDD_IO")[1] == [("warning", "The table has no conditions, so nothing runs")]


# ---------------------------------------------------------------- prop values


@pytest.mark.parametrize("type_name, text, value", [
    ("System.Double", "1e6", 1e6),
    ("System.Double", " 20 ", 20.0),
    ("System.Int32", "5001", 5001),
    ("System.Int32", "-1", -1),
    ("System.Boolean", "True", True),
    ("System.Boolean", "false", False),
    ("System.String", "POSitive", "POSitive"),
    ("System.Collections.Generic.List`1[System.Double]", "[2440e6]", [2440e6]),
    ("System.Collections.Generic.List`1[System.Double]", "[3.0,3.1, 3.5]", [3.0, 3.1, 3.5]),
    ("System.Collections.Generic.List`1[System.Double]", "", []),
    ("System.Collections.Generic.List`1[System.Double]", "[]", []),
])
def test_known_types_parse(type_name, text, value):
    parsed = parse_value(type_name, text)
    assert (parsed.value, parsed.error, parsed.known) == (value, None, True)


@pytest.mark.parametrize("type_name, text", [
    ("System.Double", "fast"), ("System.Double", "inf"), ("System.Int32", "1.5"), ("System.Int32", "3000000000"),
    ("System.Boolean", "yes"), ("System.Collections.Generic.List`1[System.Double]", "3.0,3.1"),
    ("System.Collections.Generic.List`1[System.Double]", "[3.0,,3.1]"),
])
def test_text_that_isnt_its_type_is_an_error(type_name, text):
    assert parse_value(type_name, text).error


def test_an_unknown_type_is_kept_as_text_never_guessed():
    parsed = parse_value("System.Collections.Generic.Dictionary[System.String,System.Object]", "{}")
    assert (parsed.value, parsed.error, parsed.known) == ("{}", None, False)


# ---------------------------------------------------------------- Include / Exclude


def test_filters_parse_into_rows():
    rows, issues = parse_filter('[{"Temperature":32, "VDD_IO":3.3}, {"Temperature":-40}]', "x")
    assert issues == () and rows == ((("Temperature", 32.0), ("VDD_IO", 3.3)), (("Temperature", -40.0),))
    assert parse_filter(None, "x") == ((), ()) and parse_filter("  ", "x") == ((), ())


@pytest.mark.parametrize("text, message", [
    ('[{"Temperature":}]', "Isn't valid JSON"),
    ('{"Temperature": 25}', "Must be a JSON list"),
    ('[25]', "Row 1 must be an object"),
    ('[{"Temperature": true}]', "must be a number or text"),
])
def test_malformed_filters_are_errors(text, message):
    _, issues = parse_filter(text, "x")
    assert issues and issues[0].severity == "error" and message in issues[0].message


def test_include_and_exclude_select_conditions_by_column():
    table, _ = parse_env_preset("Temperature,Soak Time,VDD_IO\n-20,1,3.3\n25,1,3.3\n25,1,3.0")
    cold, warm_33, warm_30 = table.conditions
    include, _ = parse_filter('[{"Temperature": 25}]', "i")
    exclude, _ = parse_filter('[{"Temperature": 25, "VDD_IO": 3.0}]', "e")
    assert [runs_at(include, (), c, table.columns) for c in table.conditions] == [False, True, True]
    assert [runs_at((), exclude, c, table.columns) for c in table.conditions] == [True, True, False]
    assert [runs_at(include, exclude, c, table.columns) for c in (cold, warm_33, warm_30)] == [False, True, False]
