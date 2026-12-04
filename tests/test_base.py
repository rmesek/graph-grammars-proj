"""Behaviour of the Production base class, shown on toy productions."""

import networkx as nx

from nvb import graph as cg
from nvb.productions.base import Production, Step, pattern
from nvb.productions.p4 import P4


class MarkAll(Production):
    """Toy single-triangle production: R 0 -> 1."""

    name = "mark"
    lhs = pattern(1)

    def predicate(self, g, m):
        return g.nodes[m[0]]["R"] == 0

    def transform(self, g, m):
        g.nodes[m[0]]["R"] = 1


class SharedRefinementEdge(Production):
    """Toy two-triangle production: both sides of a shared edge are refinement edges."""

    name = "shared"
    lhs = pattern(2, [((0, 1), (1, 1))])

    def predicate(self, g, m):
        return g.nodes[m[(0, 1)]]["RE"] == 1 and g.nodes[m[(1, 1)]]["RE"] == 1

    def transform(self, g, m):
        pass


def test_applies_to_lhs_isomorphic_graph(triangle, viz_save):
    viz_save(triangle, "before")
    assert MarkAll().apply(triangle)
    viz_save(triangle, "after")
    assert triangle.nodes[0]["R"] == 1


def test_predicate_blocks_application(triangle):
    triangle.nodes[0]["R"] = 1
    assert not MarkAll().apply(triangle)


def test_anchor_inside_bigger_graph(square):
    assert MarkAll().apply(square, at=2)
    assert [square.nodes[t]["R"] for t in cg.triangles(square)] == [0, 0, 1, 0]


def test_anchor_on_removed_triangle_does_not_match(square):
    cg.remove_triangle(square, 2)
    assert not MarkAll().apply(square, at=2)


def test_two_triangle_pattern_requires_edge():
    g = nx.Graph()
    a = cg.add_triangle(g, (0, 0), (1, 0), (0, 1), re=(1, 0, 0))
    b = cg.add_triangle(g, (1, 1), (0, 1), (1, 0), re=(1, 0, 0))
    assert not list(SharedRefinementEdge().matches(g))  # missing bond-bond edge
    cg.connect(g, (a, 1), (b, 1))
    assert list(SharedRefinementEdge().matches(g))


def test_two_triangle_anchor_works_from_outer_bond_node():
    """Outer non-shared bond is at distance 5 from the neighbour's outer bonds."""
    g = nx.Graph()
    a = cg.add_triangle(g, (0, 0), (1, 0), (0, 1), re=(1, 0, 0))
    b = cg.add_triangle(g, (1, 1), (0, 1), (1, 0), re=(1, 0, 0))
    cg.connect(g, (a, 1), (b, 1))
    for node in [a, b, (a, 1), (a, 2), (a, 3), (b, 1), (b, 2), (b, 3)]:
        assert list(SharedRefinementEdge().matches(g, at=node)), f"missed match at {node}"


def test_matching_requires_induced_isomorphism_and_ignores_unlabeled_nodes(triangle):
    # Unlabeled extra node in host must not crash node_match.
    triangle.add_node("extra")
    assert list(MarkAll().matches(triangle))

    # Illegal extra edge between two bonds of the same triangle breaks induced LHS isomorphism.
    triangle.add_edge((0, 1), (0, 2))
    assert not list(MarkAll().matches(triangle))

    # Illegal second bond-bond edge between a pair of triangles breaks two-triangle LHS isomorphism.
    g = nx.Graph()
    a = cg.add_triangle(g, (0, 0), (1, 0), (0, 1), re=(1, 0, 0))
    b = cg.add_triangle(g, (1, 1), (0, 1), (1, 0), re=(1, 0, 0))
    cg.connect(g, (a, 1), (b, 1))
    cg.connect(g, (a, 2), (b, 2))
    assert not list(SharedRefinementEdge().matches(g))


def test_match_triangles_and_apply_step(square):
    step = MarkAll().apply_step(square, at=2)
    assert step == Step("mark", (2,), ())
    assert str(step) == "mark(T2)"
    assert MarkAll().apply_step(square, at=2) is None

    # Bisection step records both the matched parent and newly created children.
    re = next(b for b in cg.bonds(square, 0) if square.nodes[b]["RE"] == 1)
    square.nodes[re]["BR"] = 1
    bisect_step = P4().apply_step(square, at=0)
    assert bisect_step == Step("P4", (0,), (4, 5))
    assert str(bisect_step) == "P4(T0) -> T4, T5"

    # Two-triangle pattern returns matched triangle ids in pattern order (0, 1).
    g = nx.Graph()
    a = cg.add_triangle(g, (0, 0), (1, 0), (0, 1), re=(1, 0, 0))
    b = cg.add_triangle(g, (1, 1), (0, 1), (1, 0), re=(1, 0, 0))
    cg.connect(g, (a, 1), (b, 1))
    m = next(SharedRefinementEdge().matches(g))
    assert set(m.triangles) == {a, b}
    assert len(m.triangles) == 2
