"""The order conditions run in across DUT positions: the runner's four `TestOrderStrategy` values.

Each strategy takes every sequence's conditions (disabled positions too, as the runner does) and returns the
schedule: (sequence index, condition) pairs in run order. The runner's `build_test_order` reaches the same order in
two steps, a strategy over temperatures and a reconstructor that maps them back to conditions; here each strategy
does both.

- MINIMIZE_NOTHING: each position's conditions in table order, position after position.
- MINIMIZE_STATES_ASCENDING / _DESCENDING: every temperature once, sorted; at each, position after position, all of
  that position's conditions at that temperature in table order.
- MINIMIZE_NUMBER_TRANSITIONS: keeps each position's order of temperatures, and merges the positions' orders so
  the chamber changes as few times as it can.

The one difference: when the transition graph lets two temperatures come next, the runner picks by the iteration
order of a Python set of objects, which isn't defined; this module picks the one met first in the files.

Owned by the station: the station service expands and runs a sequence, and the GUIs only show the plan it returns
(H-RUN-5). The Debug Harness doesn't call this; it is kept here, in the shared library, for the station's work.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Sequence

from test_sequence.env_preset import Condition

MINIMIZE_NOTHING = "MINIMIZE_NOTHING"
MINIMIZE_STATES_ASCENDING = "MINIMIZE_STATES_ASCENDING"
MINIMIZE_STATES_DESCENDING = "MINIMIZE_STATES_DESCENDING"
MINIMIZE_NUMBER_TRANSITIONS = "MINIMIZE_NUMBER_TRANSITIONS"

Schedule = list[tuple[int, Condition]]
Tables = Sequence[Sequence[Condition]]


def minimize_nothing(tables: Tables) -> Schedule:
    return [(index, c) for index, conditions in enumerate(tables) for c in conditions]


def minimize_states(tables: Tables, ascending: bool = True) -> Schedule:
    temperatures = sorted({c.temperature_c for conditions in tables for c in conditions}, reverse=not ascending)
    return [(index, c) for t in temperatures for index, conditions in enumerate(tables)
            for c in conditions if c.temperature_c == t]


def minimize_transitions(tables: Tables) -> Schedule:
    runs = [_collapse([c.temperature_c for c in conditions]) for conditions in tables]
    order = _fewest_transitions(runs)
    cursors = [0] * len(tables)
    schedule: Schedule = []
    for temperature, owners in order:
        for index, conditions in enumerate(tables):
            if index not in owners:
                continue
            while cursors[index] < len(conditions) and conditions[cursors[index]].temperature_c == temperature:
                schedule.append((index, conditions[cursors[index]]))
                cursors[index] += 1
    return schedule


STRATEGIES: dict[str, Callable[[Tables], Schedule]] = {
    MINIMIZE_STATES_ASCENDING: lambda tables: minimize_states(tables, ascending=True),
    MINIMIZE_STATES_DESCENDING: lambda tables: minimize_states(tables, ascending=False),
    MINIMIZE_NUMBER_TRANSITIONS: minimize_transitions,
    MINIMIZE_NOTHING: minimize_nothing,
}


def _collapse(states: list[float]) -> list[float]:
    """Consecutive repeats once: [25, 25, 85, 25] is [25, 85, 25]."""
    return [s for i, s in enumerate(states) if i == 0 or s != states[i - 1]]


def _fewest_transitions(runs: list[list[float]]) -> list[tuple[float, set[int]]]:
    """Try each position's order first; keep the shortest merged order (the first, on a tie)."""
    best: list[tuple[float, set[int]]] | None = None
    for first in range(len(runs)):
        indexes = [first] + [i for i in range(len(runs)) if i != first]
        merged = _merge([runs[i] for i in indexes])
        if best is None or len(merged) < len(best):
            best = [(state, {indexes[o] for o in owners}) for state, owners in merged]
    return best or []


class _Node:
    __slots__ = ("state", "owners", "parents", "children")

    def __init__(self, state: float):
        self.state = state
        self.owners: set[int] = set()
        self.parents: dict[_Node, None] = {}    # dicts as ordered sets
        self.children: dict[_Node, None] = {}

    def link(self, child: _Node) -> None:
        self.children[child] = None
        child.parents[self] = None


def _merge(runs: list[list[float]]) -> list[tuple[float, set[int]]]:
    """One graph of every position's temperatures, reusing a node for the same temperature wherever that can't make
    a cycle, then walked in an order that respects every edge."""
    nodes: list[_Node] = []
    for index, states in enumerate(runs):
        previous: _Node | None = None
        for state in states:
            node = _reusable(state, nodes, previous)
            if node is None:
                node = _Node(state)
                nodes.append(node)
            node.owners.add(index)
            if previous is not None:
                previous.link(node)
            previous = node
    return [(n.state, n.owners) for n in _walk(nodes)]


def _reusable(state: float, nodes: list[_Node], previous: _Node | None) -> _Node | None:
    for candidate in nodes:
        if candidate.state != state:
            continue
        if previous is None or not _reaches(candidate, previous):
            return candidate
    return None


def _reaches(start: _Node, target: _Node) -> bool:
    seen: set[int] = set()
    queue = deque([start])
    while queue:
        node = queue.popleft()
        if node is target:
            return True
        if id(node) in seen:
            continue
        seen.add(id(node))
        queue.extend(node.children)
    return False


def _walk(nodes: list[_Node]) -> list[_Node]:
    """Breadth first from the nodes nothing leads to; a node waits until all its parents are walked."""
    walked: dict[_Node, None] = {}
    queue = deque(n for n in nodes if not n.parents)
    while queue:
        node = queue.popleft()
        if node in walked:
            continue
        if any(parent not in walked for parent in node.parents):
            queue.append(node)
            continue
        walked[node] = None
        queue.extend(node.children)
    return list(walked)
