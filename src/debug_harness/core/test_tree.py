"""The Tests page's tree as rows: suite > group > test class > instance, flattened for a list view.

A folder row's key is its path ("rx_block_test_suite/lpw/RxLpwAgcSweepTest"); an instance row's key is the
instance name. Folders start collapsed; `expanded` holds the open ones.
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Set

from debug_harness.models.tests import InstanceSummary


def ancestors(inst: InstanceSummary) -> List[str]:
    """The folder paths above an instance, outermost first."""
    parts = [p for p in (inst.suite, inst.group, inst.test_class) if p]
    return ["/".join(parts[:i + 1]) for i in range(len(parts))]


def rows(instances: Iterable[InstanceSummary], expanded: Set[str], current: str) -> List[Dict[str, Any]]:
    """The visible rows: every folder whose parents are open, and the instances of open classes."""
    out: List[Dict[str, Any]] = []
    seen: Set[str] = set()
    instances = list(instances)
    for inst in instances:
        above = ancestors(inst)
        for depth, path in enumerate(above):
            if any(a not in expanded for a in above[:depth]):
                break
            if path not in seen:
                seen.add(path)
                count = sum(1 for i in instances if path in ancestors(i))
                out.append({"key": path, "label": path.rsplit("/", 1)[-1], "depth": depth, "folder": True,
                            "expanded": path in expanded, "current": False, "count": count})
        if all(a in expanded for a in above):
            out.append({"key": inst.name, "label": inst.name, "depth": len(above), "folder": False,
                        "expanded": False, "current": inst.name == current, "count": 0})
    return out


def reveal(inst: InstanceSummary, expanded: Set[str]) -> Set[str]:
    """`expanded` with every folder above this instance open, so its row shows."""
    return expanded | set(ancestors(inst))
