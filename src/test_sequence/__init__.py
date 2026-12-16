"""The test-sequence format, defined once: read, check, write and expand sequence files (REQUIREMENTS section 5).

The format is TestSequenceLibrary.xsd (version 1.2) with env_preset.xsd, kept in schema/ as copies of the files in
labate/input_models. Every tool that reads or writes sequence or instance files does it through this package, so
they all agree with the runner.

This package uses only the standard library and lxml, and imports no tool: the station service, the harness, the
Sequence Editor and SiBench may all depend on it. tests/unit/test_architecture.py checks it stays that way.
"""

from test_sequence.check import check, check_text, release_path
from test_sequence.env_preset import Channel, Condition, EnvTable, format_env_preset, parse_env_preset
from test_sequence.expand import Expansion, Step, expand
from test_sequence.filters import parse_filter
from test_sequence.instance_xml import InstanceFile, InstanceProp, InstanceSection, check_instance, read_instance
from test_sequence.issues import Issue, SequenceFileError, has_errors
from test_sequence.order import (
    MINIMIZE_NOTHING, MINIMIZE_NUMBER_TRANSITIONS, MINIMIZE_STATES_ASCENDING, MINIMIZE_STATES_DESCENDING, STRATEGIES,
)
from test_sequence.model import (
    ActionBlockInstance, ArrayOfTestSequence, Conditions, EnvPreset, Limit, OverrideProp, TestGroup, TestInstance,
    TestSequence,
)
from test_sequence.sequence_xml import (
    SCHEMA_VERSION, parse_sequence, read_sequence, schema_issues, sequence_to_xml, write_sequence,
)
from test_sequence.values import Parsed, parse_value

__all__ = [
    "MINIMIZE_NOTHING", "MINIMIZE_NUMBER_TRANSITIONS", "MINIMIZE_STATES_ASCENDING", "MINIMIZE_STATES_DESCENDING",
    "SCHEMA_VERSION", "STRATEGIES", "ActionBlockInstance", "ArrayOfTestSequence", "Channel",
    "Condition", "Conditions", "EnvPreset", "EnvTable", "Expansion", "InstanceFile", "InstanceProp",
    "InstanceSection", "Issue", "Limit", "OverrideProp", "Parsed", "SequenceFileError", "Step", "TestGroup",
    "TestInstance", "TestSequence", "check", "check_instance", "check_text", "expand", "format_env_preset", "has_errors",
    "parse_env_preset", "parse_filter", "parse_sequence", "parse_value", "read_instance", "read_sequence",
    "release_path", "schema_issues", "sequence_to_xml", "write_sequence",
]
