"""P4: bisect a triangle whose refinement edge is on the boundary.

Sections follow the README "Definition of Done".
"""

import operator
from collections.abc import Sized

import networkx as nx
import pytest
from matplotlib.colors import to_hex
from matplotlib.figure import Figure
from typer.testing import CliRunner

from nvb import graph as cg
from nvb import mesh, viz
from nvb.cli import app
from nvb.productions import PRODUCTIONS
from nvb.productions.p4 import P4


def re_bond(g: nx.Graph, t: int) -> cg.Bond:
    (b,) = [b for b in cg.bonds(g, t) if g.nodes[b]["RE"]]
    return b


def area(g: nx.Graph, t: int) -> float:
    (ax, ay), (bx, by), (cx, cy) = cg.vertices(g, t)
    return abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) / 2


def assert_conforming_mesh(g: nx.Graph, expected_area: float) -> None:
    """Verify valid bond-bond connections, boundary flags, and absence of hanging nodes."""
    for n, d in g.nodes(data=True):
        if d["label"] == cg.BOND:
            owners = [x for x in g[n] if g.nodes[x]["label"] == cg.T]
            others = [x for x in g[n] if g.nodes[x]["label"] == cg.BOND]
            assert len(owners) == 1
            assert len(others) <= 1
            if others:
                assert d["B"] == 0
                assert set(cg.side(g, n)) == set(cg.side(g, others[0]))
            else:
                assert d["B"] == 1
    for t in cg.triangles(g):
        bonds = cg.bonds(g, t)
        assert [g.nodes[b]["index"] for b in bonds] == [1, 2, 3]
        assert g.nodes[t]["R"] in (0, 1)
        assert sum(g.nodes[b]["RE"] for b in bonds) == 1
        assert area(g, t) > 0
    assert sum(area(g, t) for t in cg.triangles(g)) == pytest.approx(expected_area)


def broken(g: nx.Graph, t: int, *, r: int = 1) -> nx.Graph:
    """Mark triangle ``t`` with BR=1 on its refinement edge (in place)."""
    g.nodes[t]["R"] = r
    g.nodes[re_bond(g, t)]["BR"] = 1
    return g


def expected_bisected(g: nx.Graph, t: int) -> nx.Graph:
    """Expected RHS for bisecting triangle ``t`` inside ``g`` (compared via isomorphism)."""
    expected = g.copy()
    ref_bond = re_bond(expected, t)
    ref = expected.nodes[ref_bond]["index"]
    ref_b = expected.nodes[ref_bond]["B"]
    children: list[int] = []
    for child in cg.bisect(cg.vertices(expected, t), ref):
        parent_outer = (t, child.outer)
        outer = expected.nodes[parent_outer]
        c_id = cg.add_triangle(
            expected,
            *child.vertices,
            r=0,
            re=(1, 0, 0),
            b=(outer["B"], ref_b, 0),
            br=(outer["BR"], 0, 0),
        )
        cg.rewire(expected, parent_outer, (c_id, 1))
        children.append(c_id)
    cg.connect(expected, (children[0], 3), (children[1], 3))
    cg.remove_triangle(expected, t)
    return expected


def assert_not_applied(g: nx.Graph) -> None:
    before = g.copy()
    assert not P4().apply(g)
    assert nx.utils.graphs_equal(g, before)


# --- LHS-isomorphic graph -------------------------------------------------------------


def test_applies_to_lhs_isomorphic_graph(triangle, viz_save):
    g = broken(triangle, 0)
    expected = nx.Graph()
    c0 = cg.add_triangle(expected, (0.5, 0.5), (0, 0), (1, 0), re=(1, 0, 0), b=(1, 1, 0))
    c1 = cg.add_triangle(expected, (0.5, 0.5), (0, 0), (0, 1), re=(1, 0, 0), b=(1, 1, 0))
    cg.connect(expected, (c0, 3), (c1, 3))

    viz_save(g, "before")
    assert P4().apply(g)
    viz_save(g, "after")

    assert nx.is_isomorphic(g, expected, node_match=operator.eq)
    assert_conforming_mesh(g, 0.5)


def test_applies_when_unmarked_r0(triangle):
    """P4 predicate does not require R=1 (e.g. neighbor marked via P2)."""
    g = broken(triangle, 0, r=0)
    expected = expected_bisected(g, 0)
    assert P4().apply(g)
    assert nx.is_isomorphic(g, expected, node_match=operator.eq)


@pytest.mark.parametrize("ref", cg.INDICES)
def test_bisects_refinement_edge_whatever_its_index(ref):
    """Pattern bond 1 binds to the host RE bond regardless of its host index (1..3)."""
    g = broken(mesh.from_triangles([(0, 0), (1, 0), (0, 1)], [(1, 2, 0)], [ref]), 0)
    expected = expected_bisected(g, 0)
    assert P4().apply(g)
    assert nx.is_isomorphic(g, expected, node_match=operator.eq)
    assert_conforming_mesh(g, 0.5)


def test_rhs_is_complete_and_inherits_outer_br(triangle):
    """Exact nodes, bonds, edges, attributes, coordinates, and inherited outer BR."""
    g = broken(triangle, 0)
    # Outer bond 2 ((0, 0)-(1, 0)) carries BR=1 and must be inherited by its child.
    g.nodes[(0, 2)]["BR"] = 1

    expected = nx.Graph()
    c0 = cg.add_triangle(
        expected, (0.5, 0.5), (0, 0), (1, 0), re=(1, 0, 0), b=(1, 1, 0), br=(1, 0, 0)
    )
    c1 = cg.add_triangle(expected, (0.5, 0.5), (0, 0), (0, 1), re=(1, 0, 0), b=(1, 1, 0))
    cg.connect(expected, (c0, 3), (c1, 3))

    assert P4().apply(g)
    assert len(cg.triangles(g)) == 2
    assert sum(1 for _, lbl in g.nodes(data="label") if lbl == cg.BOND) == 6
    assert g.number_of_edges() == 7
    assert nx.is_isomorphic(g, expected, node_match=operator.eq)


# --- wrong attributes / invalid LHS -----------------------------------------------------


@pytest.mark.parametrize(
    "corrupt",
    [
        lambda g: g.nodes[(0, 3)].__setitem__("BR", 0),  # BR1 == 0
        lambda g: g.nodes[(0, 3)].__setitem__("B", 0),  # B1 == 0 (interior edge)
        lambda g: g.nodes[(0, 3)].__setitem__("RE", 0),  # RE1 == 0
        lambda g: (
            g.nodes[(0, 3)].__setitem__("BR", 0),
            g.nodes[(0, 1)].__setitem__("BR", 1),
        ),  # BR=1 on non-RE boundary bond
    ],
    ids=["BR1=0", "B1=0", "RE1=0", "BR-on-non-RE"],
)
def test_wrong_attribute_is_not_applied(triangle, corrupt):
    g = broken(triangle, 0)
    corrupt(g)
    assert_not_applied(g)


def test_is_not_applied_twice(triangle):
    g = broken(triangle, 0)
    assert P4().apply(g)
    assert_not_applied(g)


@pytest.mark.parametrize("i", cg.INDICES)
def test_triangle_without_all_bonds_does_not_match(triangle, i):
    """Single-triangle LHS has no bond-bond edge; the analogue is a missing T-bond edge."""
    g = broken(triangle, 0)
    g.remove_edge(0, (0, i))
    assert not list(P4().matches(g))
    assert_not_applied(g)


def test_interior_refinement_edge_does_not_match():
    """Shared interior RE (case for P3) has B=0 and must not match P4."""
    g = broken(mesh.square(2), 7)
    assert_not_applied(g)


# --- LHS inside a bigger graph -----------------------------------------------------------


@pytest.mark.parametrize("t", range(4))
def test_in_square_rewires_embedding_and_keeps_rest_intact(square, t):
    g = broken(square, t)
    expected = expected_bisected(g, t)
    assert P4().apply(g, at=t)
    assert len(cg.triangles(g)) == 5
    assert nx.is_isomorphic(g, expected, node_match=operator.eq)
    assert_conforming_mesh(g, 1.0)


def test_in_square_hardcoded_embedding_and_coordinates(square):
    """Hand-built RHS on square(1) bisecting T0, checking exact coordinates and rewiring."""
    g = broken(square, 0)
    # Interior side shared with T1 also carries BR=1 to verify B=0/BR=1 inheritance.
    g.nodes[(0, 1)]["BR"] = 1

    expected = square.copy()
    c_left = cg.add_triangle(
        expected, (0.5, 0.0), (0.5, 0.5), (0, 0), re=(1, 0, 0), b=(0, 1, 0), br=(0, 0, 0)
    )
    c_right = cg.add_triangle(
        expected, (0.5, 0.0), (0.5, 0.5), (1, 0), re=(1, 0, 0), b=(0, 1, 0), br=(1, 0, 0)
    )
    cg.connect(expected, (c_left, 3), (c_right, 3))
    cg.connect(expected, (c_left, 1), (3, 1))
    cg.connect(expected, (c_right, 1), (1, 2))
    cg.remove_triangle(expected, 0)

    assert P4().apply(g, at=0)
    assert nx.is_isomorphic(g, expected, node_match=operator.eq)
    assert_conforming_mesh(g, 1.0)


def test_in_bigger_graph_anchored_and_keeps_rest_intact(viz_save):
    g = broken(mesh.square(2), 0)
    expected = expected_bisected(g, 0)
    assert not P4().apply(g, at=5)  # unmarked interior triangle

    viz_save(g, "before")
    assert P4().apply(g, at=0)
    viz_save(g, "after")

    assert len(cg.triangles(g)) == 17
    assert nx.is_isomorphic(g, expected, node_match=operator.eq)
    assert_conforming_mesh(g, 4.0)


# --- drawing, CLI, registration ----------------------------------------------------------


def test_drawing_renders_bisected_triangles(square):
    g = broken(square, 0)
    assert P4().apply(g, at=0)
    ax = viz.draw(g, Figure().subplots())
    fills = [to_hex(p.get_facecolor()) for p in ax.patches]
    assert len(fills) == 5
    assert all(f == viz.FILL[0] for f in fills)
    assert len(ax.lines) == 3 * len(fills) + g.number_of_edges()
    offsets = ax.collections[0].get_offsets()
    assert isinstance(offsets, Sized) and len(offsets) == g.number_of_nodes()
    assert len(ax.texts) == 5
    assert not [line for line in ax.lines if line.get_linestyle() == "--"]


def test_cli_applies_p4_after_p0_p1(tmp_path):
    out = tmp_path / "p4.png"
    result = CliRunner().invoke(app, ["apply", "P0", "P1", "P4", "--at", "0", "-o", str(out)])
    assert result.exit_code == 0, result.output
    assert "P0: applied" in result.output
    assert "P1: applied" in result.output
    assert "P4: applied" in result.output
    assert out.exists()


def test_registered():
    assert isinstance(PRODUCTIONS["P4"], P4)
