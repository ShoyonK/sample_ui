"""expand(): the ordered steps a sequence means (L-6).

The runner (`build_test_order`, MINIMIZE_NOTHING by default) runs a DUT's conditions in the table's order, and
under each condition the selected instances of the selected groups in file order. That is what this gives.

Not yet: the strategies that reorder temperatures across DUTs (their rules haven't been seen), more than one
enabled DUT in one expansion (how the runner interleaves them isn't confirmed), and the deprecated Include / Exclude
lists. Each is refused with an error rather than guessed, so a plan never differs from the run.
"""

from __future__ import annotations

from dataclasses import dataclass

from test_sequence.env_preset import Condition, parse_env_preset
from test_sequence.filters import parse_filter, runs_at
from test_sequence.issues import Issue, has_errors
from test_sequence.model import ArrayOfTestSequence, TestInstance

MINIMIZE_NOTHING = "MINIMIZE_NOTHING"
STRATEGIES = (MINIMIZE_NOTHING,)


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
    if strategy not in STRATEGIES:
        return Expansion((), (Issue("error", "", f"The {strategy} order isn't supported yet; only "
                                                 f"{', '.join(STRATEGIES)}"),))
    enabled = [(i, s) for i, s in enumerate(model.sequences) if s.dut_enabled]
    if len(enabled) > 1:
        positions = ", ".join(str(s.dut_position) for _, s in enabled)
        return Expansion((), (Issue("error", "", f"Several DUT positions are enabled ({positions}); expanding more "
                                                 "than one at a time isn't supported yet"),))
    issues: list[Issue] = []
    steps: list[Step] = []
    for index, sequence in enabled:
        prefix = f"TestSequence[{index}]"
        table, table_issues = parse_env_preset(sequence.conditions.env_preset.text,
                                               f"{prefix}.Conditions.env-preset")
        issues += table_issues
        chosen = []
        for gi, group in enumerate(sequence.groups):
            if not group.is_selected:
                continue
            for ii, instance in enumerate(group.instances):
                if not instance.selected:
                    continue
                path = f"{prefix}.TestGroup[{gi}].TestInstanceList[{ii}]"
                include, inc_issues = parse_filter(instance.include, f"{path}.Include")
                exclude, exc_issues = parse_filter(instance.exclude, f"{path}.Exclude")
                issues += inc_issues + exc_issues
                for name, text in instance.deprecated_lists:
                    if text.strip():
                        issues.append(Issue("error", f"{path}.{name}", f"{name} is deprecated and not applied yet; "
                                                                       "use Include / Exclude"))
                chosen.append((gi, group.name, ii, instance, include, exclude, path))
        for condition in table.conditions:
            for gi, group_name, ii, instance, include, exclude, path in chosen:
                if runs_at(include, exclude, condition, table.columns):
                    steps.append(Step(sequence.dut_position, condition, gi, group_name, ii, instance))
                else:
                    issues.append(Issue("info", path, f"{instance.name} doesn't run at condition {condition.row + 1} "
                                                      f"({condition.temperature_c:g} °C)"))
    if has_errors(issues):
        return Expansion((), tuple(issues))
    return Expansion(tuple(steps), tuple(issues))
