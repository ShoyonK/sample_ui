"""A sequence file as the Sequences page edits it: the instance list of one position's TestSequence (H-SEQ-2).

The page shows that list flat, in run order, and edits it: add, remove, move, clear. Everything else in the file
(other positions, conditions, action blocks, limits, overrides, fields the harness doesn't show) is kept as it was
(L-3). Groups are kept too: an entry remembers its group, and the groups are rebuilt from runs of entries in the
same group, so a file that isn't reordered across groups is written back with the groups it had.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import List, Optional, Sequence, Tuple

from debug_harness.models.config import HarnessConfig
from debug_harness.models.tests import InstanceSummary
from test_sequence import (
    ArrayOfTestSequence, Conditions, EnvPreset, TestGroup, TestInstance, TestSequence,
)

GROUP = "Debug Harness"          # the group the harness puts new instances in, when there's none to join
CONDITION_PRESET = "Debug Harness condition"


@dataclass(frozen=True)
class Entry:
    group: TestGroup               # the group as the file had it (its instances aren't used)
    instance: TestInstance


def sequence_index(model: ArrayOfTestSequence, position: int) -> int:
    """The TestSequence the page edits: the one for this position, else the first."""
    return next((i for i, s in enumerate(model.sequences) if s.dut_position == position), 0)


def entries(model: ArrayOfTestSequence, index: int) -> List[Entry]:
    if not model.sequences:
        return []
    return [Entry(g, i) for g in model.sequences[index].groups for i in g.instances]


def with_entries(model: ArrayOfTestSequence, index: int, items: Sequence[Entry]) -> ArrayOfTestSequence:
    """The model with that TestSequence's groups rebuilt from the entries, in order."""
    groups: List[TestGroup] = []
    for entry in items:
        if groups and groups[-1].name == entry.group.name:
            groups[-1] = replace(groups[-1], instances=groups[-1].instances + (entry.instance,))
        else:
            groups.append(replace(entry.group, instances=(entry.instance,)))
    sequences = list(model.sequences)
    sequences[index] = replace(sequences[index], groups=tuple(groups))
    return replace(model, sequences=tuple(sequences))


def new_entry(summary: InstanceSummary, after: Optional[Entry]) -> Entry:
    """An instance as the harness adds it: selected, in the group of the entry before it (or the harness's own,
    selected group)."""
    group = after.group if after is not None else TestGroup(GROUP, (), selected=True)
    return Entry(group, TestInstance(group_name=group.name, name=summary.name, test_type=summary.test_class,
                                     selected=True, description=summary.description))


def new_sequence(name: str, position: int, release_dir: str, config: Optional[HarnessConfig]) -> ArrayOfTestSequence:
    """An empty sequence for the position. Its conditions are the configuration's when there is one: a run uses
    the configuration's anyway (H-RUN-3), and the file is then also one the runner can run."""
    text = condition_table(config) if config is not None else ""
    return ArrayOfTestSequence(sequences=(TestSequence(
        name=name, dut_position=position, dut_enabled=True, groups=(),
        conditions=Conditions(EnvPreset(CONDITION_PRESET, text), release_dir)),))


def renamed(model: ArrayOfTestSequence, index: int, name: str) -> ArrayOfTestSequence:
    sequences = list(model.sequences)
    sequences[index] = replace(sequences[index], name=name)
    return replace(model, sequences=tuple(sequences))


def condition_table(config: HarnessConfig) -> str:
    """The configuration's one condition as an env-preset table: temperature, soak, and each enabled rail as
    voltage@current."""
    rails = [r for r in config.rails if r.enabled]
    header = ["Temperature", "Soak Time", *(r.name for r in rails)]
    chamber = config.chamber
    row = [f"{chamber.temperature_c:g}", f"{0 if chamber.simulated else chamber.soak_min:g}",
           *(f"{r.voltage_v:g}@{r.current_limit_a:g}" for r in rails)]
    return ",".join(header) + "\n" + ",".join(row)


def file_conditions(model: ArrayOfTestSequence, index: int) -> Tuple[str, str]:
    """The file's own condition table and its preset's name, shown read-only (Q-24)."""
    if not model.sequences:
        return "", ""
    preset = model.sequences[index].conditions.env_preset
    return preset.text.strip(), preset.name
