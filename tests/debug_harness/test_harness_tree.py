"""core/test_tree: suite > group > class > instance, flattened; folders start closed."""

from __future__ import annotations

from debug_harness.core.test_tree import ancestors, reveal, rows
from debug_harness.models.tests import InstanceSummary


def inst(name, cls, suite, group=""):
    return InstanceSummary(name, cls, suite, group, "LPW", "", "")


A = inst("T.A.01", "ATest", "s1")
B = inst("T.B.01", "BTest", "s2", "lpw")
B2 = inst("T.B.02", "BTest", "s2", "lpw")


def labels(rs):
    return [(r["depth"], r["label"]) for r in rs]


def test_everything_starts_closed():
    assert labels(rows([A, B, B2], set(), "")) == [(0, "s1"), (0, "s2")]


def test_a_closed_folder_shows_how_many_instances_it_holds():
    assert [r["count"] for r in rows([A, B, B2], set(), "")] == [1, 2]


def test_opening_folders_shows_their_contents_in_order():
    open_ = {"s2", "s2/lpw", "s2/lpw/BTest"}
    assert labels(rows([A, B, B2], open_, "")) == [(0, "s1"), (0, "s2"), (1, "lpw"), (2, "BTest"),
                                                   (3, "T.B.01"), (3, "T.B.02")]


def test_a_closed_parent_hides_an_open_child():
    assert labels(rows([B], {"s2/lpw"}, "")) == [(0, "s2")]


def test_the_current_instance_is_marked():
    current = [r["key"] for r in rows([A], reveal(A, set()), "T.A.01") if r["current"]]
    assert current == ["T.A.01"]


def test_ancestors_skip_an_empty_group():
    assert ancestors(A) == ["s1", "s1/ATest"]
    assert ancestors(B) == ["s2", "s2/lpw", "s2/lpw/BTest"]
