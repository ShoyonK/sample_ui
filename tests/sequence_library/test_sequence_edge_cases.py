"""Files and text that once crashed the library or were misread: each now reads as the schema says, or is a
reported problem."""

import re
import threading
from dataclasses import replace
from pathlib import Path

import pytest

from test_sequence import check, check_instance, check_text, parse_env_preset, parse_filter, parse_sequence, \
    parse_value, read_sequence
from test_sequence.check import _check_instance
from test_sequence.env_preset import EnvTable
from test_sequence.filters import as_temperature
from test_sequence.sequence_xml import schema_issues

SAMPLES = Path(__file__).with_name("samples")
SEQUENCE = (SAMPLES / "test_sequence_1.xml").read_text(encoding="utf-8")


def _instance_xml(props: str, sections: str = "") -> str:
    return (f'<Root><TESTS><TEST test_name="T.X.01" test_class="X"><MEAS_SETTINGS>{props}</MEAS_SETTINGS>'
            f"{sections}</TEST></TESTS></Root>")


# ---------------------------------------------------------------- sequence files


def test_an_empty_element_with_a_schema_default_has_that_default():
    text = SEQUENCE.replace("<UseExcludeList>false</UseExcludeList>", "<UseExcludeList/>", 1)
    text = re.sub(r"(<Description>[^<]*</Description>)", r"\1<TestTime_secs/>", text, count=1)
    instance = parse_sequence(text).sequences[0].groups[0].instances[0]
    assert instance.use_exclude_list is True and instance.time_secs == 0.0
    assert check_text(text) == ()


def test_a_comment_inside_a_value_is_ignored_as_the_schema_ignores_it():
    position = re.search(r"<DUT_Position>(\d+)</DUT_Position>", SEQUENCE)
    assert position is not None
    text = SEQUENCE.replace(position.group(0), f"<DUT_Position><!-- c -->{position.group(1)}</DUT_Position>", 1)
    preset = re.search(r"<env-preset[^>]*>", text)
    assert preset is not None
    text = text.replace(preset.group(0), preset.group(0) + "<!-- note -->", 1)
    plain = parse_sequence(SEQUENCE).sequences[0]
    commented = parse_sequence(text).sequences[0]
    assert commented.dut_position == plain.dut_position
    assert commented.conditions.env_preset.text.strip() == plain.conditions.env_preset.text.strip()


def test_text_labelled_utf16_reads_as_the_text_it_is():
    text = '<?xml version="1.0" encoding="utf-16"?>\n' + SEQUENCE
    assert parse_sequence(text) == parse_sequence(SEQUENCE)


def test_a_utf16_instance_file_reports_problems_at_their_lines():
    raw = ('<?xml version="1.0" encoding="utf-16"?>\n<Root><TESTS><TEST test_name="T.X.01" test_class="X">\n'
           '<MEAS_SETTINGS><prop name="a" type="System.Int32" value="x"/></MEAS_SETTINGS></TEST></TESTS></Root>')
    _, issues = check_instance(raw.encode("utf-16"))
    assert [(i.line, i.severity) for i in issues] == [(3, "error")]


def test_the_schema_check_is_safe_from_several_threads():
    bad = SEQUENCE.replace("<DUT_Position>", "<DUT_Position>x", 1)
    results: list[tuple[bool, bool]] = []

    def work() -> None:
        for _ in range(20):
            results.append((bool(schema_issues(bad)[0]), bool(schema_issues(SEQUENCE)[0])))

    threads = [threading.Thread(target=work) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert set(results) == {(True, False)}


def test_an_instance_file_that_cant_be_read_is_a_problem(tmp_path, monkeypatch):
    model = read_sequence(SAMPLES / "test_sequence_1.xml")
    sequence = model.sequences[0]
    folder = tmp_path / sequence.conditions.release_dir.replace("\\", "/")
    folder.mkdir(parents=True)
    name = sequence.groups[0].instances[0].name
    (folder / f"{name}.xml").write_text("<Root/>")
    original = Path.read_bytes

    def refuse(self: Path) -> bytes:
        if self.name == f"{name}.xml":
            raise PermissionError(13, "Permission denied")
        return original(self)

    monkeypatch.setattr(Path, "read_bytes", refuse)
    assert any("Can't be read: Permission denied" in i.message for i in check(model, tmp_path))


# ---------------------------------------------------------------- values and instance files


def test_digits_other_than_0_to_9_arent_whole_numbers():
    assert parse_value("System.Int32", "²").error == "'²' isn't a whole number"
    assert parse_value("System.Double", "٣").error == "'٣' isn't a number"
    _, issues = check_instance(_instance_xml('<prop name="a" type="System.Int32" value="²"/>'))
    assert [i.message for i in issues] == ["a: '²' isn't a whole number"]


def test_a_prop_with_an_empty_type_is_an_error():
    _, issues = check_instance(_instance_xml('<prop name="a" type="" value="1"/>'))
    assert [(i.severity, i.message) for i in issues] == [("error", "a needs a type and a value")]


def test_a_section_given_twice_is_a_warning():
    _, issues = check_instance(_instance_xml("", "<MEAS_SETTINGS/>"))
    assert [(i.severity, i.message) for i in issues] == [
        ("warning", "MEAS_SETTINGS appears more than once; only the first is read here")]


# ---------------------------------------------------------------- Include / Exclude


@pytest.mark.parametrize("text, message", [
    ("{[1]: 2}", "Isn't valid JSON"),
    ("[" * 5000 + "]" * 5000, "Is nested too deeply to read"),
    ('[{"Temperature": NaN}]', "NaN isn't a number the runner can read"),
    ('[{"Temperature": -Infinity}]', "-Infinity isn't a number the runner can read"),
])
def test_filter_text_that_would_crash_is_an_error(text, message):
    rows, issues = parse_filter(text, "x")
    assert rows == () and issues[-1].severity == "error" and message in issues[-1].message


def test_a_temperature_too_large_for_a_float_matches_nothing():
    assert as_temperature(10 ** 400) is None


# ---------------------------------------------------------------- the conditions table


def test_a_repeated_temperature_column_is_a_warning():
    _, issues = parse_env_preset("Temperature,Soak Time,Temperature,VDD\n25,1,30,3.3", "p")
    assert ("warning", "Column Temperature appears more than once; the runner uses only the last") in [
        (i.severity, i.message) for i in issues]


def test_a_repeated_channel_is_reported_once():
    _, issues = parse_env_preset("Temperature,Soak Time,VDD,VDD\n25,1,x,y", "p")
    assert [i.message for i in issues if i.severity == "error"] == [
        "Row 1 (25,1,x,y): the voltage of VDD isn't a number"]


def test_a_column_without_a_name_is_a_warning():
    _, issues = parse_env_preset("Temperature,Soak Time,VDD,\n25,1,3.3,", "p")
    assert [(i.severity, i.message) for i in issues] == [
        ("warning", "Column 4 has no name; a value under it sets a channel with no name")]


def test_a_soak_time_too_large_to_hold_in_seconds_is_an_error():
    table, issues = parse_env_preset("Temperature,Soak Time,VDD\n25,1e308,3.3", "p")
    assert table.conditions == () and issues[0].message.endswith("the soak time (Soak Time) is too large")


def test_include_warns_only_when_it_holds_a_row():
    instance = read_sequence(SAMPLES / "test_sequence_1.xml").sequences[0].groups[0].instances[0]
    for include, warned in (("[]", False), ("[{'Temperature': 25}]", True), ('[{"Temperature": 25}]', True)):
        issues = _check_instance("p", replace(instance, include=include, exclude=None), EnvTable((), ()))
        assert any("doesn't apply Include" in i.message for i in issues) is warned, include
