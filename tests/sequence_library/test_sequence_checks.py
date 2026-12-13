"""check() on sequences, instance files on their own, and expand() (L-4, L-6)."""

import shutil
from dataclasses import replace
from pathlib import Path

import pytest

from test_sequence import (
    MINIMIZE_NOTHING, OverrideProp, SequenceFileError, check, check_instance, check_text, expand, read_instance,
    read_sequence,
)

SAMPLES = Path(__file__).with_name("samples")
CTUNE = "T.TxLpwCtuneTest.01.LPW.0001.0001.2400.0003"
ADC = "T.AnaValADCDynamicTest.01.everest.0000.0000.0000.0000"
TABLE = "Temperature,Soak Time,VDD_IO\n25,1,3.3\n85,1,3.0"


def _sequence(*instances, table=TABLE):
    model = read_sequence(SAMPLES / "sequence_library_coverage.xml")
    s = model.sequences[0]
    group = replace(s.groups[0], instances=tuple(instances) or s.groups[0].instances)
    conditions = replace(s.conditions, env_preset=replace(s.conditions.env_preset, text=table),
                         release_dir="instances")
    return replace(model, sequences=(replace(s, groups=(group,), conditions=conditions),))


def _instance(name=CTUNE, **changes):
    base = read_sequence(SAMPLES / "sequence_library_coverage.xml").sequences[0].groups[0].instances[0]
    return replace(base, **{"name": name, "exclude": None, **changes})


@pytest.fixture
def release(tmp_path):
    folder = tmp_path / "instances"
    folder.mkdir()
    for name in (CTUNE, ADC):
        shutil.copy(SAMPLES / f"{name}.xml", folder)
    return tmp_path


def _messages(issues, severity=None):
    return [i.message for i in issues if severity is None or i.severity == severity]


# ---------------------------------------------------------------- sequences


def test_the_framework_samples_have_no_problems_but_their_missing_instance_files(tmp_path):
    assert check(read_sequence(SAMPLES / "test_sequence_1.xml")) == ()
    coverage = read_sequence(SAMPLES / "sequence_library_coverage.xml")
    assert [(i.severity, i.message) for i in check(coverage)] == [("info", "Row 1: no condition is at -20 °C")]
    for name in ("test_sequence_1.xml", "sequence_library_coverage.xml"):
        assert all("No instance file" in m for m in _messages(check(read_sequence(SAMPLES / name), tmp_path), "error"))


def test_a_sequence_whose_instances_are_on_disk_checks_clean(release):
    assert check(_sequence(_instance(), _instance(ADC)), release) == ()


def test_check_text_reports_the_schema_first():
    xml = (SAMPLES / "sequence_library_coverage.xml").read_text(encoding="utf-8")
    [issue] = check_text(xml.replace("<TestType>TemplateTest</TestType>", ""))
    assert issue.severity == "error" and issue.line and "TestType" in issue.message
    assert _messages(check_text(xml), "error") == []


def test_an_instance_name_must_name_its_class():
    [issue] = check(_sequence(_instance("FrameworkTest_01")))
    assert issue.path == "TestSequence[0].TestGroup[0].TestInstanceList[0].TestInstanceName"
    assert "T.<test class>" in issue.message


def test_what_the_runner_ignores_in_include_and_exclude_is_a_warning():
    issues = check(_sequence(_instance(include='[{"Temperature": 25}]',
                                       exclude='[{"Temperature": 85, "VDD_IO": 3.0}, {"VDD_IO": 3.3}, '
                                               '{"Temperature": "85"}]')))
    assert [(i.path.rsplit(".", 1)[1], i.severity, i.message) for i in issues] == [
        ("Include", "warning", "The runner doesn't apply Include; this instance runs at every condition not excluded"),
        ("Exclude", "warning", "Row 1: the runner excludes by Temperature only; VDD_IO is ignored"),
        ("Exclude", "warning", "Row 2 has no Temperature, so it excludes nothing"),
        ("Exclude", "warning", "Row 3: Temperature '85' isn't a number, so it excludes nothing"),
    ]


def test_malformed_include_or_exclude_is_an_error():
    issues = check(_sequence(_instance(include="[oops", exclude="25")))
    assert [(i.path.rsplit(".", 1)[1], i.severity) for i in issues] == [("Include", "error"), ("Exclude", "error")]


def test_env_preset_problems_carry_their_path():
    [issue] = check(_sequence(table="Temperature,Soak Time,VDD_IO\n25,1,x"))
    assert issue.path == "TestSequence[0].Conditions.env-preset" and issue.severity == "error"


def test_deprecated_lists_are_warnings_when_they_hold_something():
    issues = check(_sequence(_instance(deprecated_lists=(("ExcludeTemperatureList", "-40"),
                                                         ("IncludeVoltageList", "")))))
    assert [(i.severity, i.message) for i in issues] == [
        ("warning", "ExcludeTemperatureList is deprecated and the runner doesn't apply it; use Exclude")]


def test_a_missing_instance_file_is_an_error(release):
    [issue] = check(_sequence(_instance("T.TxLpwCtuneTest.01.LPW.9999")), release)
    assert issue.severity == "error" and "No instance file" in issue.message


def test_the_class_in_the_name_must_be_the_files_test_class(release):
    (release / "instances" / "T.Other.01.xml").write_bytes(
        (SAMPLES / f"{CTUNE}.xml").read_bytes().replace(CTUNE.encode(), b"T.Other.01"))
    issues = check(_sequence(_instance("T.Other.01")), release)
    assert any("test_name must have the form T.TxLpwCtuneTest" in m for m in _messages(issues, "error"))


@pytest.mark.parametrize("prop, message", [
    (OverrideProp("MEAS_SETTINGS.SA_AvgCount", "12"), None),
    (OverrideProp("TEST_PROPERTIES.DUT_Frequency_Hz", "[2402e6, 2480e6]"), None),
    (OverrideProp("SA_AvgCount", "12"), "must have the form SECTION.name"),
    (OverrideProp("MEAS_SETTINGS.SA_Gain", "1"), "has no SA_Gain in MEAS_SETTINGS"),
    (OverrideProp("RADIO_X.PHY", "p"), "has no PHY in RADIO_X"),
    (OverrideProp("MEAS_SETTINGS.SA_AvgCount", "ten"), "isn't a whole number (System.Int32)"),
    (OverrideProp("MEAS_SETTINGS.SA_AvgCount", None), "has no value"),
])
def test_overrides_name_a_prop_of_the_instance_file_and_parse_as_its_type(release, prop, message):
    issues = check(_sequence(_instance(overrides=(prop,))), release)
    if message is None:
        assert issues == ()
    else:
        [issue] = issues
        assert issue.path.endswith("TestInstanceOverrides.prop[0]") and message in issue.message


def test_overrides_of_an_instance_with_python_inputs_are_left_to_the_station(release):
    [issue] = check(_sequence(_instance(ADC, overrides=(OverrideProp("TEST_PROPERTIES.x", "1"),))), release)
    assert issue.severity == "info" and "only the station" in issue.message


def test_problems_in_an_instance_file_are_reported_against_the_instance(release):
    path = release / "instances" / f"{CTUNE}.xml"
    path.write_bytes(path.read_bytes().replace(b'value="10"', b'value="ten"'))
    [issue] = check(_sequence(_instance()), release)
    assert issue.path.endswith("TestInstanceName") and f"{CTUNE}.xml, line 16" in issue.message


# ---------------------------------------------------------------- instance files


def test_the_framework_instance_files_are_clean():
    for name in (CTUNE, ADC):
        instance, issues = check_instance((SAMPLES / f"{name}.xml").read_bytes(), f"{name}.xml")
        assert issues == () and instance is not None
    ctune = read_instance(SAMPLES / f"{CTUNE}.xml")
    assert ctune.test_class == "TxLpwCtuneTest" and not ctune.inputs_in_python
    assert [s.name for s in ctune.sections] == ["TEST_PROPERTIES", "MEAS_SETTINGS", "RADIO", "HW_CONFIG"]
    assert read_instance(SAMPLES / f"{ADC}.xml").inputs_in_python


def _instance_issues(text, name=None):
    return [(i.severity, i.line, i.message) for i in check_instance(text, name)[1]]


def test_instance_problems_are_at_their_line():
    text = (SAMPLES / f"{CTUNE}.xml").read_text(encoding="utf-8")
    broken = text.replace('value="True"', 'value="Yes"').replace(
        'type="System.String" value="PA_MODE_LP"', 'type="System.Decimal" value="PA_MODE_LP"')
    assert _instance_issues(broken) == [
        ("error", 15, "SA_AutoLevelEnable: 'Yes' isn't True or False"),
        ("warning", 28, "System.Decimal isn't a type the library knows; the value is kept as text"),
    ]


def test_an_instance_file_that_isnt_xml_says_where():
    [(severity, line, _)] = _instance_issues("<Root>\n<TESTS>\n<TEST>\n</Root>")
    assert (severity, line) == ("error", 4)


@pytest.mark.parametrize("text, message", [
    ("<Tests/>", "The root element must be Root, not Tests"),
    ("<Root><TESTS/></Root>", "TESTS must hold exactly one TEST element"),
    ("<Root><TESTS><TEST test_name='T.A.01' test_class='A'/><TEST/></TESTS></Root>", "exactly one TEST"),
    ("<Root><TESTS><TEST test_name='T.A.01'/></TESTS></Root>", "TEST needs a test_class attribute"),
    ("<Root><TESTS><TEST test_name='A.01' test_class='A'/></TESTS></Root>", "must have the form T.A.…"),
    ("<Root><TESTS><TEST test_name='T.A.01' test_class='A'><RADIO><prop name='x' value='1'/></RADIO></TEST>"
     "</TESTS></Root>", "x needs a type and a value"),
    ("<Root><TESTS><TEST test_name='T.A.01' test_class='A'><RADIO><prop name='x' type='System.String' value='1'/>"
     "<prop name='x' type='System.String' value='2'/></RADIO></TEST></TESTS></Root>", "x appears more than once"),
])
def test_the_structure_the_runner_relies_on_is_checked(text, message):
    assert any(message in m for _, _, m in _instance_issues(text))


def test_a_file_named_differently_from_its_test_name_is_a_warning():
    text = (SAMPLES / f"{ADC}.xml").read_bytes()
    assert _instance_issues(text, "renamed.xml") == [
        ("warning", 4, f"The file is named renamed.xml, but test_name is {ADC}")]


def test_reading_an_instance_with_errors_is_refused(tmp_path):
    bad = tmp_path / "x.xml"
    bad.write_text("<Root/>")
    with pytest.raises(SequenceFileError):
        read_instance(bad)


# ---------------------------------------------------------------- expand


def _steps(model, strategy=MINIMIZE_NOTHING):
    result = expand(model, strategy)
    return [(s.condition.temperature_c, s.instance.name) for s in result.steps], result.issues


def test_conditions_run_in_order_and_each_runs_the_selected_instances_in_file_order():
    steps, issues = _steps(_sequence(_instance("T.A.01"), _instance("T.B.01")))
    assert steps == [(25.0, "T.A.01"), (25.0, "T.B.01"), (85.0, "T.A.01"), (85.0, "T.B.01")]
    assert issues == ()


def test_a_framework_sample_expands_with_its_duplicate_rows_and_instances():
    steps, issues = _steps(read_sequence(SAMPLES / "test_sequence_1.xml"))
    assert [t for t, _ in steps] == [25.0, 25.0, 25.0, 25.0, 85.0, 85.0] and issues == ()


def test_unselected_groups_and_instances_dont_run():
    model = _sequence(_instance("T.A.01"), _instance("T.B.01", selected=False))
    s = model.sequences[0]
    off = replace(s.groups[0], name="off", selected=None)
    model = replace(model, sequences=(replace(s, groups=(s.groups[0], off)),))
    steps, _ = _steps(model)
    assert {name for _, name in steps} == {"T.A.01"}


def test_an_instance_excluded_at_a_condition_is_an_info_not_a_step():
    steps, issues = _steps(_sequence(_instance("T.A.01", exclude='[{"Temperature": 85}]')))
    assert steps == [(25.0, "T.A.01")]
    [issue] = issues
    assert issue.severity == "info" and "is excluded at 85 °C (condition 2)" in issue.message


def test_an_unknown_order_is_refused():
    assert "There's no FASTEST order" in _steps(_sequence(_instance("T.A.01")), "FASTEST")[1][0].message


def test_include_and_the_deprecated_lists_dont_change_the_steps_as_in_the_runner():
    plain = _steps(_sequence(_instance("T.A.01")))[0]
    assert _steps(_sequence(_instance("T.A.01", include='[{"Temperature": 85}]')))[0] == plain
    assert _steps(_sequence(_instance("T.A.01", deprecated_lists=(("ExcludeTemperatureList", "85"),))))[0] == plain


def test_a_disabled_dut_is_not_expanded():
    model = _sequence(_instance("T.A.01"))
    off = replace(model.sequences[0], dut_position=2, dut_enabled=False)
    steps, _ = _steps(replace(model, sequences=(model.sequences[0], off)))
    assert len(steps) == 2


def test_a_broken_table_or_filter_gives_no_steps():
    assert _steps(_sequence(_instance("T.A.01"), table="Temperature,Soak Time,VDD_IO\n25,1,x"))[0] == []
    assert _steps(_sequence(_instance("T.A.01", exclude="[oops")))[0] == []
