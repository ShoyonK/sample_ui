"""Sequence files: the schema, reading, writing without loss, and atomic writes (L-1, L-2, L-3)."""

from dataclasses import replace
from pathlib import Path

import pytest
from lxml import etree

from test_sequence import (
    SCHEMA_VERSION, ArrayOfTestSequence, SequenceFileError, parse_sequence, read_sequence, schema_issues,
    sequence_to_xml, write_sequence,
)
from test_sequence.sequence_xml import SEQUENCE_XSD

SAMPLES = Path(__file__).with_name("samples")
SEQUENCES = ["test_sequence_1.xml", "sequence_library_coverage.xml"]


def test_the_schema_is_version_1_2_and_includes_the_env_preset_schema():
    root = etree.parse(str(SEQUENCE_XSD)).getroot()
    assert root.get("version") == SCHEMA_VERSION == "1.2"
    assert [e.get("schemaLocation") for e in root if e.tag.endswith("include")] == ["env_preset.xsd"]


@pytest.mark.parametrize("name", SEQUENCES)
def test_the_framework_samples_are_valid(name):
    issues, _ = schema_issues((SAMPLES / name).read_bytes())
    assert issues == ()


def test_a_sample_reads_into_the_model():
    model = read_sequence(SAMPLES / "test_sequence_1.xml")
    [sequence] = model.sequences
    assert (sequence.name, sequence.dut_position, sequence.dut_enabled) == ("Debug_Sequence", 1, True)
    [group] = sequence.groups
    assert (group.name, group.selected) == ("Debug", True)
    first, second = group.instances
    assert first.test_class == "FrameworkTest" and first.use_exclude_list is False
    assert [(p.name, p.value) for p in first.overrides or ()] == [
        ("TEST_PROPERTIES.supply_voltage_list", "[3.0,3.1,3.5,3.6]")]
    assert second.overrides is None
    assert sequence.conditions.env_preset.name == "TODO_PSV"
    assert sequence.conditions.release_dir == "test_instances\\debug"
    assert sequence.limit is not None and sequence.limit.limit_file == ""
    assert sequence.dut_type == "" and sequence.comments is None
    assert model.version is None and model.folder_id is None


@pytest.mark.parametrize("name", SEQUENCES)
def test_a_sample_written_back_reads_the_same(name):
    model = read_sequence(SAMPLES / name)
    data = sequence_to_xml(model)
    assert parse_sequence(data) == model
    assert sequence_to_xml(parse_sequence(data)) == data


def test_the_env_preset_table_is_written_exactly_as_read():
    model = read_sequence(SAMPLES / "sequence_library_coverage.xml")
    text = model.sequences[0].conditions.env_preset.text
    assert "\n        25,1.0,3.3" in text
    assert parse_sequence(sequence_to_xml(model)).sequences[0].conditions.env_preset.text == text


def test_every_optional_element_survives_a_round_trip():
    xml = """<ArrayOfTestSequence version="1.0.0" FolderID="f-7">
      <TestSequence>
        <TestSequenceName>All</TestSequenceName><DUT_Position>2</DUT_Position><DUT_enabled>false</DUT_enabled>
        <TestGroup><TestGroupName>g</TestGroupName>
          <TestInstanceList><TestInstance>
            <Include>[{"Temperature": 25}]</Include>
            <TestInstanceGroupName>r</TestInstanceGroupName><TestInstanceName>T.A.01</TestInstanceName>
            <TestType>A</TestType><TestTypeGUID>guid</TestTypeGUID><TestSelected>1</TestSelected>
            <Description>d</Description><TestTime_secs>1.5</TestTime_secs><TestTime_mins>2</TestTime_mins>
            <TestTime_hours>0</TestTime_hours><ExcludeVoltageList>3.3</ExcludeVoltageList>
            <UseExcludeList>true</UseExcludeList><IncludeSplitList></IncludeSplitList>
            <ActionBlockInstanceList><ActionBlockInstance>
              <ActionBlockGroupName>ab</ActionBlockGroupName><ActionBlockInstanceName>abi</ActionBlockInstanceName>
              <Description>x</Description><ActionBlockType>Reset</ActionBlockType>
              <RetryCount>3</RetryCount><HaltTesting>true</HaltTesting>
            </ActionBlockInstance></ActionBlockInstanceList>
            <PHYName>phy</PHYName><Exclude></Exclude>
            <TestInstanceOverrides><prop name="RADIO.PHY" value="p"/><prop value="only-value"/></TestInstanceOverrides>
          </TestInstance></TestInstanceList>
        </TestGroup>
        <Conditions><env-preset name="n" soak-time-min="5">Temperature,Soak Time,VDD_IO
25,1,3.3</env-preset><release_dir>r</release_dir><action_block_dir>ab</action_block_dir></Conditions>
        <Limit><limit_file>limits.csv</limit_file></Limit><DUT_type>EFR32</DUT_type><Comments>c</Comments>
      </TestSequence>
    </ArrayOfTestSequence>"""
    model = parse_sequence(xml)
    instance = model.sequences[0].groups[0].instances[0]
    assert instance.selected is True and instance.time_secs == 1.5
    assert instance.deprecated_lists == (("ExcludeVoltageList", "3.3"), ("IncludeSplitList", ""))
    assert instance.action_blocks and instance.action_blocks[0].retry_count == 3
    assert instance.exclude == "" and instance.include == '[{"Temperature": 25}]'
    assert model.sequences[0].conditions.env_preset.soak_time_min == "5"
    assert model.sequences[0].groups[0].selected is None
    assert parse_sequence(sequence_to_xml(model)) == model


def test_reading_refuses_a_file_the_schema_rejects_with_every_problem_at_its_line():
    xml = (SAMPLES / "sequence_library_coverage.xml").read_text(encoding="utf-8")
    broken = xml.replace("<TestSelected>true</TestSelected>", "").replace(
        "<DUT_Position>1</DUT_Position>", "<DUT_Position>one</DUT_Position>")
    with pytest.raises(SequenceFileError) as caught:
        parse_sequence(broken)
    issues = caught.value.issues
    assert len(issues) == 2 and all(i.severity == "error" and i.line for i in issues)
    assert any(i.path == "TestSequence.DUT_Position" for i in issues)
    assert any("TestSelected" in i.message for i in issues)


def test_reading_refuses_text_that_isnt_xml_and_says_where():
    with pytest.raises(SequenceFileError) as caught:
        parse_sequence("<ArrayOfTestSequence>\n<TestSequence>\n</ArrayOfTestSequence>")
    [issue] = caught.value.issues
    assert issue.line == 3 and issue.severity == "error"


def test_writing_refuses_a_model_the_schema_would_reject(tmp_path):
    model = read_sequence(SAMPLES / "sequence_library_coverage.xml")
    empty = replace(model, sequences=(replace(model.sequences[0], groups=()),))
    target = tmp_path / "s.xml"
    target.write_bytes(b"old")
    with pytest.raises(SequenceFileError):
        write_sequence(empty, target)
    assert target.read_bytes() == b"old"
    assert list(tmp_path.iterdir()) == [target]


def test_writing_replaces_the_file_through_a_temporary_one(tmp_path):
    model = read_sequence(SAMPLES / "test_sequence_1.xml")
    target = tmp_path / "s.xml"
    target.write_bytes(b"old")
    write_sequence(model, target)
    assert read_sequence(target) == model
    assert list(tmp_path.iterdir()) == [target]
    assert target.read_bytes().startswith(b'<?xml version="1.0" encoding="utf-8"?>')


def test_an_empty_array_is_refused_on_write():
    with pytest.raises(SequenceFileError):
        sequence_to_xml(ArrayOfTestSequence(sequences=()))
