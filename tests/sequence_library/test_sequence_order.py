"""The four run orders across DUT positions, as the runner's sequence_utils.py builds them (L-6).

Each expected order was worked through by hand against the runner's strategy and reconstructor functions.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from test_sequence import (
    MINIMIZE_NOTHING, MINIMIZE_NUMBER_TRANSITIONS, MINIMIZE_STATES_ASCENDING, MINIMIZE_STATES_DESCENDING, STRATEGIES,
    expand, read_sequence,
)

SAMPLES = Path(__file__).with_name("samples")


def _array(*tables, enabled=None):
    """One position per table, each running one instance, T.A.01."""
    model = read_sequence(SAMPLES / "sequence_library_coverage.xml")
    base = model.sequences[0]
    instance = replace(base.groups[0].instances[0], name="T.A.01", exclude=None)
    sequences = []
    for index, temperatures in enumerate(tables):
        text = "Temperature,Soak Time,VDD_IO\n" + "\n".join(f"{t},1,{3.0 + 0.1 * row}"
                                                         for row, t in enumerate(temperatures))
        conditions = replace(base.conditions, env_preset=replace(base.conditions.env_preset, text=text))
        sequences.append(replace(base, dut_position=index + 1, conditions=conditions,
                                 dut_enabled=True if enabled is None else enabled[index],
                                 groups=(replace(base.groups[0], instances=(instance,)),)))
    return replace(model, sequences=tuple(sequences))


def _order(model, strategy):
    result = expand(model, strategy)
    assert [i for i in result.issues if i.severity == "error"] == []
    return [(s.dut_position, s.condition.temperature_c, s.condition.row) for s in result.steps]


def test_the_runners_four_orders_are_offered():
    assert list(STRATEGIES) == [MINIMIZE_STATES_ASCENDING, MINIMIZE_STATES_DESCENDING, MINIMIZE_NUMBER_TRANSITIONS,
                                MINIMIZE_NOTHING]


def test_minimize_nothing_runs_each_position_in_table_order_one_after_another():
    model = _array([25, 85], [85, 25])
    assert _order(model, MINIMIZE_NOTHING) == [(1, 25, 0), (1, 85, 1), (2, 85, 0), (2, 25, 1)]


@pytest.mark.parametrize("strategy, expected", [
    (MINIMIZE_STATES_ASCENDING, [(1, 25, 0), (1, 25, 2), (2, 25, 1), (1, 85, 1), (2, 85, 0)]),
    (MINIMIZE_STATES_DESCENDING, [(1, 85, 1), (2, 85, 0), (1, 25, 0), (1, 25, 2), (2, 25, 1)]),
])
def test_minimize_states_visits_each_temperature_once_sorted(strategy, expected):
    """At each temperature: position after position, and every one of its rows at that temperature in table order."""
    assert _order(_array([25, 85, 25], [85, 25]), strategy) == expected


def test_minimize_transitions_merges_the_positions_orders():
    model = _array([25, 85], [-40, 25, 85])
    assert _order(model, MINIMIZE_NUMBER_TRANSITIONS) == [
        (2, -40, 0), (1, 25, 0), (2, 25, 1), (1, 85, 1), (2, 85, 2)]


def test_minimize_transitions_keeps_each_positions_own_order():
    """[25, 85] and [85, 25] can't share both: 25, 85, 25, with the first position's order tried first."""
    model = _array([25, 85], [85, 25])
    assert _order(model, MINIMIZE_NUMBER_TRANSITIONS) == [(1, 25, 0), (1, 85, 1), (2, 85, 0), (2, 25, 1)]


def test_minimize_transitions_runs_repeated_rows_together():
    model = _array([25, 25, 85], [85])
    assert _order(model, MINIMIZE_NUMBER_TRANSITIONS) == [(1, 25, 0), (1, 25, 1), (1, 85, 2), (2, 85, 0)]


def test_minimize_transitions_shares_temperatures_across_three_positions():
    """[0, 25], [25, 85] and [0, 85] merge into 0, 25, 85: one visit each."""
    model = _array([0, 25], [25, 85], [0, 85])
    assert [t for _, t, _ in _order(model, MINIMIZE_NUMBER_TRANSITIONS)] == [0, 0, 25, 25, 85, 85]


@pytest.mark.parametrize("strategy", list(STRATEGIES))
def test_a_disabled_position_shapes_the_order_but_doesnt_run(strategy):
    model = _array([25], [85], enabled=[True, False])
    assert {p for p, _, _ in _order(model, strategy)} == {1}


def test_one_position_runs_in_table_order_whatever_the_strategy_except_the_sorting_ones():
    model = _array([85, -40, 25])
    table_order = [(1, 85, 0), (1, -40, 1), (1, 25, 2)]
    assert _order(model, MINIMIZE_NOTHING) == table_order
    assert _order(model, MINIMIZE_NUMBER_TRANSITIONS) == table_order
    assert [t for _, t, _ in _order(model, MINIMIZE_STATES_ASCENDING)] == [-40, 25, 85]
