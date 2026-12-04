"""P2: propagation of refinement. Sections follow the README "Definition of Done".

``mesh.square`` is compatibly divisible everywhere (P2 never fits there), so the graphs are
built with ``mesh.from_triangles(..., refinement=...)``. P2 keeps node ids, so the whole
graph is compared with ``nx.utils.graphs_equal`` against a hand-built expected graph.
"""

from collections.abc import Sized

import networkx as nx
import pytest
from matplotlib.colors import to_hex
from matplotlib.figure import Figure

from nvb import graph as cg
from nvb import mesh, viz
from nvb.productions import PRODUCTIONS
from nvb.productions.p2 import P2

SQUARE = [(0, 0), (1, 0), (0, 1), (1, 1)]


def re_bond(g: nx.Graph, t: int) -> cg.Bond:
    (b,) = [b for b in cg.bonds(g, t) if g.nodes[b]["RE"]]
    return b


def broken(g: nx.Graph, t: int) -> nx.Graph:
    """State after P0 and P1 on ``t``: R=1, BR=1 on its refinement edge."""
    g.nodes[t]["R"] = 1
    g.nodes[re_bond(g, t)]["BR"] = 1
    return g


def pair(refinement: tuple[int, int] = (1, 1)) -> nx.Graph:
    """T0 and T1 sharing the diagonal; RE of T0 = diagonal (marked), RE of T1 = top side."""
    return broken(mesh.from_triangles(SQUARE, [(0, 1, 2), (1, 3, 2)], refinement), 0)


def fan() -> nx.Graph:
    """Unit square split into 4 triangles around its centre; RE chain T0 -> T1 -> T2 -> boundary.

    T0 (bottom) and T1 (right) have RE on the inner side towards the next triangle,
    T2 (top) and T3 (left) on the boundary. T0 is marked.
    """
    points = [(0, 0), (1, 0), (1, 1), (0, 1), (0.5, 0.5)]
    tris = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    return broken(mesh.from_triangles(points, tris, [1, 1, 3, 3]), 0)


def propagated(g: nx.Graph, t: int) -> nx.Graph:
    """Expected RHS: copy of ``g`` with the refinement edge of ``t`` marked (BR=1)."""
    expected = g.copy()
    expected.nodes[re_bond(g, t)]["BR"] = 1
    return expected


def dashed(g: nx.Graph) -> int:
    ax = viz.draw(g, Figure().subplots())
    return sum(1 for line in ax.lines if line.get_linestyle() == "--")


# LHS-isomorphic graph


def test_applies_to_lhs_isomorphic_graph(viz_save):
    g = pair()
    expected = propagated(g, 1)
    viz_save(g, "before")
    assert P2().apply(g)
    viz_save(g, "after")
    assert nx.utils.graphs_equal(g, expected)


@pytest.mark.parametrize("at", [0, 1])
def test_applies_anchored_at_either_triangle(at):
    g = pair()
    expected = propagated(g, 1)
    assert P2().apply(g, at=at)
    assert nx.utils.graphs_equal(g, expected)


def test_rhs_is_complete():
    """Same nodes, edges and coordinates; only BR of the neighbour's RE bond changes."""
    g = pair()
    before = g.copy()
    P2().apply(g)
    assert set(g.nodes) == set(before.nodes)
    assert set(g.edges) == set(before.edges)
    for t in cg.triangles(g):
        assert g.nodes[t] == before.nodes[t]  # R and P1..P3 untouched (no new vertices)
    changed = [b for b in g if g.nodes[b] != before.nodes[b]]
    assert changed == [re_bond(g, 1)]
    assert g.nodes[re_bond(g, 1)] == {**before.nodes[re_bond(g, 1)], "BR": 1}
    assert cg.neighbour(g, re_bond(g, 0)) not in changed  # shared side stays BR=0 at T1


def test_does_not_apply_again():
    g = pair()
    assert P2().apply(g)
    after = g.copy()
    assert not P2().apply(g)
    assert nx.utils.graphs_equal(g, after)


# wrong attributes / invalid LHS


def shared_not_marked() -> nx.Graph:
    g = pair()
    g.nodes[re_bond(g, 0)]["BR"] = 0  # BR6 == 0
    return g


def neighbour_already_marked() -> nx.Graph:
    g = pair()
    g.nodes[re_bond(g, 1)]["BR"] = 1  # BR1 == 1
    return g


def neighbour_other_side_marked() -> nx.Graph:
    g = pair()
    (other,) = [b for b in cg.bonds(g, 1) if b != re_bond(g, 1) and cg.neighbour(g, b) is None]
    g.nodes[other]["BR"] = 1  # BR2 or BR3 == 1
    return g


def neighbour_shared_side_marked() -> nx.Graph:
    g = pair()
    shared_on_t1 = cg.neighbour(g, re_bond(g, 0))
    assert shared_on_t1 is not None
    g.nodes[shared_on_t1]["BR"] = 1  # BR3 == 1 on T1's shared bond
    return g


def neighbour_re_is_shared_side() -> nx.Graph:
    """RE of T1 is the shared diagonal -> compatibly divisible, a case for P3."""
    return pair((1, 2))


@pytest.mark.parametrize(
    "build",
    [
        shared_not_marked,
        neighbour_already_marked,
        neighbour_other_side_marked,
        neighbour_shared_side_marked,
        neighbour_re_is_shared_side,
    ],
)
def test_wrong_attributes_are_not_applied(build):
    g = build()
    before = g.copy()
    assert not P2().apply(g)
    assert nx.utils.graphs_equal(g, before)


def test_without_bond_bond_edge_does_not_match():
    g = pair()
    g.remove_edge(re_bond(g, 0), cg.neighbour(g, re_bond(g, 0)))
    before = g.copy()
    assert not list(P2().matches(g))
    assert not P2().apply(g)
    assert nx.utils.graphs_equal(g, before)


def test_separate_triangles_do_not_match():
    points = [(0, 0), (1, 0), (0, 1), (2, 0), (3, 0), (2, 1)]
    g = broken(mesh.from_triangles(points, [(0, 1, 2), (3, 4, 5)]), 0)
    before = g.copy()
    assert not list(P2().matches(g))
    assert not P2().apply(g)
    assert nx.utils.graphs_equal(g, before)


def test_in_bigger_graph_changes_only_neighbour(viz_save):
    g = fan()
    expected = propagated(g, 1)
    viz_save(g, "before")
    assert P2().apply(g)
    viz_save(g, "after")
    assert nx.utils.graphs_equal(g, expected)  # rest untouched, embedding (bond-bond) kept


def test_anchor_outside_pair_does_not_apply():
    g = fan()
    before = g.copy()
    assert not P2().apply(g, at=3)  # T3 touches T0 only on an unmarked side
    assert nx.utils.graphs_equal(g, before)


def test_propagates_until_boundary(viz_save):
    g = fan()
    p2 = P2()
    viz_save(g, "step0")
    assert p2.apply(g)
    viz_save(g, "step1")
    expected = propagated(propagated(fan(), 1), 2)
    assert p2.apply(g)
    viz_save(g, "step2")
    assert nx.utils.graphs_equal(g, expected)
    assert g.nodes[re_bond(g, 2)]["B"] == 1  # RE of T2 is on the boundary: P4's job now
    assert not p2.apply(g)


@pytest.mark.parametrize("t", range(16))
def test_compatibly_divisible_square_never_matches(t):
    g = broken(mesh.square(2), t)
    before = g.copy()
    assert not P2().apply(g)
    assert nx.utils.graphs_equal(g, before)


# drawing and registration


def test_drawing_shows_propagated_mark(viz_save):
    g = pair()
    assert dashed(g) == 1
    viz_save(g, "before")
    P2().apply(g)
    viz_save(g, "after")
    ax = viz.draw(g, Figure().subplots())
    fills = [to_hex(p.get_facecolor()) for p in ax.patches]
    assert fills == [viz.FILL[1], viz.FILL[0]]
    assert len(ax.lines) == 3 * len(cg.triangles(g)) + g.number_of_edges()
    assert len(ax.texts) == len(cg.triangles(g))
    offsets = ax.collections[0].get_offsets()
    assert isinstance(offsets, Sized) and len(offsets) == g.number_of_nodes()
    red_dashed = [
        line for line in ax.lines if line.get_linestyle() == "--" and line.get_color() == "tab:red"
    ]
    assert len(red_dashed) == 2


def test_registered():
    assert isinstance(PRODUCTIONS["P2"], P2)
