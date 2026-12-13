"""expand(): the ordered steps a sequence file means, as the runner's `build_test_order` gives them (L-6).

The strategy (order.py) decides the order of (position, condition). Under each condition, for an enabled position,
the selected instances of its selected groups run in file order, except those whose Exclude names that temperature
(filters.py). A group without TestGroupSelected doesn't run.

Owned by the station: the station service expands and runs a sequence, and the GUIs only show the plan it returns
(H-RUN-5). The Debug Harness doesn't call this; it is kept here, in the shared library, for the station's work.
"""

from __future__ import annotations

from dataclasses import dataclass

from test_sequence.env_preset import Condition, parse_env_preset
from test_sequence.filters import FilterRow, excludes, parse_filter
from test_sequence.issues import Issue, has_errors
from test_sequence.model import ArrayOfTestSequence, TestInstance
from test_sequence.order import MINIMIZE_NOTHING, STRATEGIES


@dataclass(frozen=True)
class Step:
    dut_position: int
    condition: Condition
    group_index: int
    group_name: str
    instance_index: int
    instance: TestInstance


@dataclass(frozen=True)
class Expansion:
    steps: tuple[Step, ...]
    issues: tuple[Issue, ...]   # errors mean no steps; info notes instances excluded at a condition


def expand(model: ArrayOfTestSequence, strategy: str = MINIMIZE_NOTHING) -> Expansion:
    order = STRATEGIES.get(strategy)
    if order is None:
        return Expansion((), (Issue("error", "", f"There's no {strategy} order; use one of {', '.join(STRATEGIES)}"),))
    issues: list[Issue] = []
    tables = []
    for index, sequence in enumerate(model.sequences):   # every position's table counts, as in the runner
        table, table_issues = parse_env_preset(sequence.conditions.env_preset.text,
                                               f"TestSequence[{index}].Conditions.env-preset")
        tables.append(table.conditions)
        issues += table_issues
    excluded: dict[tuple[int, int, int], tuple[FilterRow, ...]] = {}
    for index, sequence in enumerate(model.sequences):
        for gi, group in enumerate(sequence.groups):
            for ii, instance in enumerate(group.instances):
                rows, row_issues = parse_filter(instance.exclude,
                                                f"TestSequence[{index}].TestGroup[{gi}].TestInstanceList[{ii}].Exclude")
                excluded[index, gi, ii] = rows
                issues += row_issues
    if has_errors(issues):
        return Expansion((), tuple(issues))

    steps: list[Step] = []
    for index, condition in order(tables):
        sequence = model.sequences[index]
        if not sequence.dut_enabled:
            continue
        for gi, group in enumerate(sequence.groups):
            if not group.is_selected:
                continue
            for ii, instance in enumerate(group.instances):
                if not instance.selected:
                    continue
                if excludes(excluded[index, gi, ii], condition.temperature_c):
                    issues.append(Issue("info", f"TestSequence[{index}].TestGroup[{gi}].TestInstanceList[{ii}]",
                                        f"{instance.name} is excluded at {condition.temperature_c:g} °C "
                                        f"(condition {condition.row + 1})"))
                    continue
                steps.append(Step(sequence.dut_position, condition, gi, group.name, ii, instance))
    return Expansion(tuple(steps), tuple(issues))
