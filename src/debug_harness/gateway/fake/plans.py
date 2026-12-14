"""What the fake station's tests.resolve does with a sequence (HARNESS_API.md section 5, steps 2 to 5): check it
with the library, compare the files the GUI read, and expand it with the library into the plan's steps."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Sequence, Tuple

from debug_harness.core.instance_check import instance_issues
from debug_harness.gateway.fake.workspace import sha256
from debug_harness.models.tests import InstanceHash, InstanceSummary, Issue, Step
from test_sequence import ArrayOfTestSequence, Condition, check, expand


@dataclass(frozen=True)
class Expanded:
    steps: Tuple[Step, ...]
    issues: Tuple[Issue, ...]
    condition: Optional[Condition]       # the first step's, from the sequence's table; None without steps


def expand_sequence(sequence: ArrayOfTestSequence, hashes: Sequence[InstanceHash], order: str,
                    summaries: Mapping[str, InstanceSummary], texts: Mapping[str, str]) -> Expanded:
    issues = [Issue(_where(i.path), "bad_sequence", i.message, i.severity)
              for i in check(sequence) if i.severity != "info"]
    for number, known in enumerate(hashes):     # each file the GUI read, read here once
        if known.name in texts and sha256(texts[known.name]) != known.sha256:
            issues.append(Issue(f"instance_hashes[{number}]", "hash_mismatch",
                                f"{known.name} changed on disk since it was read: reload it"))
    # the wire names orders in lower case (OrderStrategy); the library as the runner does
    expansion = expand(sequence, order.upper())
    issues += [Issue(_where(i.path), "excluded" if i.severity == "info" else "bad_sequence", i.message, i.severity)
               for i in expansion.issues]
    steps: List[Step] = []
    read: Dict[str, bool] = {}
    for found in expansion.steps:
        name = found.instance.name
        where = f"sequence.TestSequence[0].TestGroup[{found.group_index}].TestInstanceList[{found.instance_index}]"
        if name not in summaries:
            issues.append(Issue(where, "unknown_instance", f"No instance {name} in the workspace"))
        elif name in texts and name not in read:    # each file read once, with the library's check
            read[name] = True
            issues += [i for i in instance_issues(name, texts[name]) if i.severity == "error"]
        overrides = tuple((p.name or "", p.value or "") for p in found.instance.overrides or ())
        steps.append(Step(f"s{len(steps) + 1}", len(steps) + 1, name,
                          summaries[name].test_class if name in summaries else "", overrides=overrides))
    if not steps and not any(i.severity == "error" for i in issues):
        issues.append(Issue("sequence", "empty", "Nothing to run: no selected instance in a selected group"))
    return Expanded(tuple(steps), tuple(issues), expansion.steps[0].condition if expansion.steps else None)


def _where(path: str) -> str:
    return f"sequence.{path}" if path else "sequence"
