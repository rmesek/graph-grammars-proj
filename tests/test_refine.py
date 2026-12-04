"""Tests for RefineTriangle control, mesh conformity/divisibility validation, and CLI."""

import time

import networkx as nx
import pytest
from typer.testing import CliRunner

from nvb import graph as cg
from nvb import mesh
from nvb.cli import app
from nvb.productions.p0 import contains, everywhere
from nvb.refine import in_circle, refine, refine_triangle


def total_area(g: nx.Graph) -> float:
    return sum(_tri_area(cg.vertices(g, t)) for t in cg.triangles(g))


def _tri_area(pts: cg.Vertices) -> float:
    (ax, ay), (bx, by), (cx, cy) = pts
    return abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) / 2


def assert_clean_conforming(g: nx.Graph, expected_area: float) -> None:
    """Conforming mesh (no hanging nodes), area preserved, no stray R=1 or BR=1 marks."""
    assert mesh.is_compatible(g)
    assert total_area(g) == pytest.approx(expected_area)
    assert all(g.nodes[t]["R"] == 0 for t in cg.triangles(g))
    assert all(g.nodes[b]["BR"] == 0 for t in cg.triangles(g) for b in cg.bonds(g, t))


def fan_mesh() -> nx.Graph:
    """Unit square split around center with RE chain T0 -> T1 -> T2 (boundary)."""
    points = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0), (0.5, 0.5)]
    tris = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    return mesh.from_triangles(points, tris, [1, 1, 3, 3])


def pinwheel_cycle_mesh() -> nx.Graph:
    """Non-compatibly-divisible mesh with an RE cycle T0 -> T1 -> T2 -> T3 -> T0."""
    points = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0), (0.5, 0.5)]
    tris = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]
    return mesh.from_triangles(points, tris, [1, 1, 1, 1])


def hanging_node_mesh() -> nx.Graph:
    """Non-conforming mesh: one big triangle next to two half-triangles (hanging node)."""
    points = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0), (0.5, 0.5)]
    tris = [(0, 1, 2), (0, 4, 3), (4, 2, 3)]
    return mesh.from_triangles(points, tris)


# --- mesh validation (slides 9, 12, 13) ---------------------------------------------------


@pytest.mark.parametrize("n", [1, 2, 4])
def test_square_is_compatibly_divisible_and_compatible(n):
    g = mesh.square(n)
    assert mesh.is_compatibly_divisible(g)
    mesh.check_compatibly_divisible(g)
    assert mesh.is_compatible(g)


def test_square_rejects_non_positive_size():
    with pytest.raises(ValueError, match="n must be >= 1"):
        mesh.square(0)


def test_from_triangles_check_compatible_accepts_valid_and_rejects_invalid():
    points = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    ok = mesh.from_triangles(points, [(0, 1, 2), (0, 2, 3)], check_compatible=True)
    assert mesh.is_compatibly_divisible(ok)

    with pytest.raises(ValueError, match="compatibly divisible"):
        mesh.from_triangles(points, [(0, 1, 2), (0, 2, 3)], [2, 1], check_compatible=True)


def test_non_compatibly_divisible_meshes_fail_check():
    for g in (fan_mesh(), pinwheel_cycle_mesh()):
        assert not mesh.is_compatibly_divisible(g)
        with pytest.raises(ValueError, match="compatibly divisible"):
            mesh.check_compatibly_divisible(g)


def test_is_compatible_rejects_hanging_node_and_broken_topology():
    assert not mesh.is_compatible(hanging_node_mesh())

    g = mesh.square(1)
    # Break a shared bond-bond edge while leaving B=0 -> inconsistent topology.
    shared = next(e for e in g.edges if all(g.nodes[n]["label"] == cg.BOND for n in e))
    g.remove_edge(*shared)
    assert not mesh.is_compatible(g)


# --- RefineTriangle control & stack unwinding (slides 11, 19, 28) -------------------------


def test_refine_single_boundary_triangle():
    g = mesh.square(1)
    applied = refine_triangle(g, 0)
    assert applied == ["P0", "P1", "P4"]
    assert len(cg.triangles(g)) == 5
    assert_clean_conforming(g, expected_area=1.0)


def test_refine_single_interior_shared_re_triangle():
    g = mesh.square(2)
    applied = refine_triangle(g, 7)
    assert applied == ["P0", "P1", "P3"]
    assert len(cg.triangles(g)) == 18
    assert_clean_conforming(g, expected_area=4.0)


def test_refine_compatibility_chain_ending_at_boundary(viz_save):
    g = fan_mesh()
    viz_save(g, "before")
    applied = refine_triangle(g, 0)
    viz_save(g, "after")
    assert applied == ["P0", "P1", "P2", "P2", "P4", "P3", "P3"]
    assert len(cg.triangles(g)) == 9
    assert_clean_conforming(g, expected_area=1.0)


def test_refine_cycle_raises_value_error():
    g = pinwheel_cycle_mesh()
    with pytest.raises(ValueError, match="compatibly divisible"):
        refine_triangle(g, 0)


def test_refine_unknown_triangle_raises():
    g = mesh.square(1)
    with pytest.raises(ValueError, match="unknown triangle id"):
        refine_triangle(g, 99)


def test_uniform_refinement_doubles_triangles_without_parallel_deadlock():
    g = mesh.square(2)
    applied = refine(g, everywhere, steps=2)
    assert len(cg.triangles(g)) == 64
    assert "P4" in applied and "P3" in applied
    assert_clean_conforming(g, expected_area=4.0)


def test_point_refinement_stays_conforming_over_multiple_steps(viz_save):
    g = mesh.square(2)
    p = (0.35, 0.4)
    viz_save(g, "step0")
    applied: list[str] = []
    for step in range(1, 6):
        applied.extend(refine(g, contains(p), steps=1))
        assert_clean_conforming(g, expected_area=4.0)
        viz_save(g, f"step{step}")
    assert {"P0", "P1", "P2", "P3", "P4"} <= set(applied)
    assert any(contains(p)(g, t) for t in cg.triangles(g))


def test_circle_refinement_adapts_local_region(viz_save):
    g = mesh.square(4)
    before = len(cg.triangles(g))
    applied = refine(g, in_circle((2.0, 2.0), 0.7), steps=3)
    viz_save(g, "after")
    assert applied
    assert len(cg.triangles(g)) > before
    assert_clean_conforming(g, expected_area=16.0)
    # Far corner triangle at (0, 0)-(1, 0)-(0.5, 0.5) should remain untouched.
    assert any(
        frozenset(cg.vertices(g, t)) == frozenset({(0, 0), (1, 0), (0.5, 0.5)})
        for t in cg.triangles(g)
    )


def test_steps_zero_and_invalid_parameters():
    g = mesh.square(1)
    before = g.copy()
    assert refine(g, everywhere, steps=0) == []
    assert nx.utils.graphs_equal(g, before)
    with pytest.raises(ValueError, match="steps"):
        refine(g, everywhere, steps=-1)
    with pytest.raises(ValueError, match="radius"):
        in_circle((0.0, 0.0), -0.1)


# --- slide 14 & slide 27: exact compatibility chain ---------------------------------------


def test_slide_27_compatibility_chain(viz_save):
    """Reproduce the exact 4-panel compatibility chain from slides 14 and 27."""
    # Start from compatibly divisible square(1): 1 uniform step gives the 8-triangle base mesh.
    g = mesh.square(1)
    refine(g, everywhere, steps=1)
    assert len(cg.triangles(g)) == 8
    # Two refinements in the top-left sub-region produce Panel 1 (14 triangles).
    refine(g, contains((0.3, 0.55)), steps=2)
    assert len(cg.triangles(g)) == 14
    assert_clean_conforming(g, expected_area=1.0)

    target_verts = frozenset({(0.25, 0.5), (0.25, 0.25), (0.5, 0.5)})
    (target,) = [t for t in cg.triangles(g) if frozenset(cg.vertices(g, t)) == target_verts]

    viz_save(g, "panel1")
    panel_counts: list[int] = [len(cg.triangles(g))]
    new_edges: list[set[frozenset[cg.Point]]] = []
    prev_edges = {frozenset(cg.side(g, b)) for t in cg.triangles(g) for b in cg.bonds(g, t)}

    def record(graph: nx.Graph, prod: str) -> None:
        nonlocal prev_edges
        if prod in ("P3", "P4"):
            assert mesh.is_compatible(graph)
            panel = len(panel_counts) + 1
            viz_save(graph, f"panel{panel}")
            panel_counts.append(len(cg.triangles(graph)))
            cur_edges = {
                frozenset(cg.side(graph, b))
                for t in cg.triangles(graph)
                for b in cg.bonds(graph, t)
            }
            new_edges.append(cur_edges - prev_edges)
            prev_edges = cur_edges

    applied = refine_triangle(g, target, on_step=record)
    assert applied == ["P0", "P1", "P2", "P2", "P3", "P3", "P3"]
    assert panel_counts == [14, 16, 18, 20]
    assert_clean_conforming(g, expected_area=1.0)

    # Exact green bisection segments added in Panels 2, 3 and 4 (scaled to [0, 1]^2).
    assert {frozenset({(0.5, 0.0), (0.75, 0.25)}), frozenset({(1.0, 0.5), (0.75, 0.25)})} <= (
        new_edges[0]
    )
    assert {frozenset({(0.25, 0.25), (0.5, 0.25)}), frozenset({(0.75, 0.25), (0.5, 0.25)})} <= (
        new_edges[1]
    )
    assert {
        frozenset({(0.25, 0.5), (0.375, 0.375)}),
        frozenset({(0.5, 0.25), (0.375, 0.375)}),
    } <= new_edges[2]


# --- large mesh (~10k triangles) ----------------------------------------------------------


def test_large_mesh_10k_triangles_local_refinement():
    """Local multi-step adaptation on a 10,000-triangle mesh stays conforming and fast."""
    t0 = time.perf_counter()
    g = mesh.square(50)  # 50 * 50 * 4 = 10,000 triangles
    assert len(cg.triangles(g)) == 10_000
    applied = refine(g, in_circle((25.3, 25.3), 2.5), steps=3)
    elapsed = time.perf_counter() - t0

    assert len(cg.triangles(g)) > 10_500
    assert {"P0", "P1", "P2", "P3"} <= set(applied)
    assert_clean_conforming(g, expected_area=2500.0)
    assert elapsed < 10.0, f"10k-mesh refinement took too long: {elapsed:.2f}s"


# --- CLI `nvb refine` ---------------------------------------------------------------------


def test_cli_refine_uniform(tmp_path):
    out = tmp_path / "uniform.png"
    res = CliRunner().invoke(app, ["refine", "-n", "1", "--steps", "2", "-o", str(out)])
    assert res.exit_code == 0, res.output
    assert "triangles: 4 -> 16" in res.output
    assert out.read_bytes().startswith(b"\x89PNG")


def test_cli_refine_at_single_triangle(tmp_path):
    out = tmp_path / "at.png"
    res = CliRunner().invoke(app, ["refine", "-n", "2", "--at", "7", "-o", str(out)])
    assert res.exit_code == 0, res.output
    assert "triangles: 16 -> 18" in res.output
    assert "P3=1" in res.output
    assert out.exists()


def test_cli_refine_point_and_circle(tmp_path):
    out_p = tmp_path / "point.png"
    res_p = CliRunner().invoke(
        app, ["refine", "-n", "2", "--point", "0.35", "0.4", "--steps", "3", "-o", str(out_p)]
    )
    assert res_p.exit_code == 0, res_p.output
    assert out_p.exists()

    out_c = tmp_path / "circle.png"
    res_c = CliRunner().invoke(
        app,
        ["refine", "-n", "4", "--circle", "2.0", "2.0", "0.8", "--steps", "2", "-o", str(out_c)],
    )
    assert res_c.exit_code == 0, res_c.output
    assert out_c.exists()


@pytest.mark.parametrize(
    "args",
    [
        ["refine", "--point", "0.5", "0.5", "--at", "0"],
        ["refine", "--at", "0", "--steps", "2"],
        ["refine", "--at", "999"],
        ["refine", "--mesh", "unknown"],
        ["refine", "--circle", "0.5", "0.5", "-1.0"],
    ],
)
def test_cli_refine_rejects_invalid_options(args, tmp_path):
    res = CliRunner().invoke(app, [*args, "-o", str(tmp_path / "err.png")])
    assert res.exit_code != 0
