"""The test-sequence format as frozen dataclasses, one per element of TestSequenceLibrary.xsd (version 1.2).

An optional element that is absent is None; present but empty is "". That keeps a file's meaning when it is
read and written back. Text that holds structured values (`Include` / `Exclude` JSON, the `env-preset` table,
override values) is kept as the file's text here and parsed by env_preset.py, filters.py and values.py.
"""

from __future__ import annotations

from dataclasses import dataclass

# The deprecated per-instance lists, in the schema's order. Kept so files keep them; checks warn about them.
DEPRECATED_LISTS = (
    "ExcludeVoltageList", "ExcludeTemperatureList", "ExcludeSplitList",
    "IncludeVoltageList", "IncludeTemperatureList", "IncludeSplitList",
)


@dataclass(frozen=True)
class ActionBlockInstance:
    group_name: str
    instance_name: str
    block_type: str
    description: str | None = None
    retry_count: int | None = None
    halt_testing: bool | None = None


@dataclass(frozen=True)
class OverrideProp:
    """`<prop name="SECTION.name" value="..."/>` in TestInstanceOverrides. The schema makes both optional."""

    name: str | None
    value: str | None


@dataclass(frozen=True)
class TestInstance:
    group_name: str
    name: str
    test_type: str
    selected: bool
    description: str
    type_guid: str | None = None
    time_secs: float | None = None
    time_mins: float | None = None
    time_hours: float | None = None
    use_exclude_list: bool | None = None
    deprecated_lists: tuple[tuple[str, str], ...] = ()   # (element name, text) for those present
    action_blocks: tuple[ActionBlockInstance, ...] | None = None
    phy_name: str | None = None
    exclude: str | None = None
    include: str | None = None
    overrides: tuple[OverrideProp, ...] | None = None

    __test__ = False   # not a pytest test class

    @property
    def test_class(self) -> str | None:
        """The class the runner runs: the second dot-separated part of the name (`T.<class>.…`)."""
        parts = self.name.split(".")
        return parts[1] if len(parts) > 1 and parts[1] else None


@dataclass(frozen=True)
class TestGroup:
    name: str
    instances: tuple[TestInstance, ...]
    selected: bool | None = None   # absent means the schema's default, false

    __test__ = False

    @property
    def is_selected(self) -> bool:
        return bool(self.selected)


@dataclass(frozen=True)
class EnvPreset:
    """`<env-preset name="..">` and its table text, exactly as the file has it."""

    name: str
    text: str
    soak_time_min: str | None = None   # in the schema, but the runner doesn't read it


@dataclass(frozen=True)
class Conditions:
    env_preset: EnvPreset
    release_dir: str
    action_block_dir: str | None = None


@dataclass(frozen=True)
class Limit:
    limit_file: str


@dataclass(frozen=True)
class TestSequence:
    name: str
    dut_position: int
    dut_enabled: bool
    groups: tuple[TestGroup, ...]
    conditions: Conditions
    limit: Limit | None = None
    dut_type: str | None = None
    comments: str | None = None

    __test__ = False


@dataclass(frozen=True)
class ArrayOfTestSequence:
    sequences: tuple[TestSequence, ...]
    folder_id: str | None = None
    version: str | None = None   # absent means the schema's default, "1.0.0" (Q-20)


@dataclass(frozen=True)
class Presets:
    """The standalone `<presets active-preset="..">` document of env_preset.xsd."""

    presets: tuple[EnvPreset, ...]
    active_preset: str | None = None
