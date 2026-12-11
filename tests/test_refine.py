"""Tests for RefineTriangle control, mesh conformity/divisibility validation, and CLI."""

import time

import networkx as nx
import pytest
from typer.testing import CliRunner

from nvb import graph as cg
from nvb import mesh
from nvb.cli import app
from nvb.productions.base import Step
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

    # Hanging-node mesh must also be rejected by check_compatible=True.
    hn_pts = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0), (0.5, 0.5)]
    with pytest.raises(ValueError, match="compatibly divisible"):
        mesh.from_triangles(hn_pts, [(0, 1, 2), (0, 4, 3), (4, 2, 3)], check_compatible=True)


def test_from_triangles_start_id():
    points = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    g = mesh.from_triangles(points, [(0, 1, 2), (0, 2, 3)], start_id=1)
    assert sorted(cg.triangles(g)) == [1, 2]
    assert g.graph["next_id"] == 3
    with pytest.raises(ValueError, match="start_id"):
        mesh.from_triangles(points, [(0, 1, 2)], start_id=-1)


def test_from_triangles_validates_refinement_and_manifold_edges():
    points = [(0.0, 0.0), (1.0, 0.0), (0.5, 1.0), (0.5, -1.0), (0.5, 2.0)]
    with pytest.raises(ValueError, match="same length"):
        mesh.from_triangles(points, [(0, 1, 2)], refinement=[])
    with pytest.raises(ValueError, match="same length"):
        mesh.from_triangles(points, [(0, 1, 2)], refinement=[1, 2])
    with pytest.raises(ValueError, match="1..3"):
        mesh.from_triangles(points, [(0, 1, 2)], refinement=[4])
    with pytest.raises(ValueError, match="non-manifold"):
        mesh.from_triangles(points, [(0, 1, 2), (0, 1, 3), (0, 1, 4)])
    with pytest.raises(ValueError, match="distinct vertex indices"):
        mesh.from_triangles(points, [(0, 0, 1)])
    with pytest.raises(ValueError, match="finite"):
        mesh.from_triangles([(float("nan"), 0.0), (1.0, 0.0), (0.0, 1.0)], [(0, 1, 2)])


def test_non_compatibly_divisible_meshes_fail_check():
    for g in (fan_mesh(), pinwheel_cycle_mesh(), hanging_node_mesh()):
        assert not mesh.is_compatibly_divisible(g)
        with pytest.raises(ValueError, match="compatibly divisible"):
            mesh.check_compatibly_divisible(g)

    # Connected RE bond wrongly marked B=1 or non-binary RE=2 must fail.
    g_bad_b = mesh.square(2)
    (re,) = [b for b in cg.bonds(g_bad_b, 7) if g_bad_b.nodes[b]["RE"] == 1]
    g_bad_b.nodes[re]["B"] = 1
    assert not mesh.is_compatibly_divisible(g_bad_b)

    g_bad_re = mesh.square(1)
    (re1,) = [b for b in cg.bonds(g_bad_re, 0) if g_bad_re.nodes[b]["RE"] == 1]
    g_bad_re.nodes[re1]["RE"] = 2
    assert not mesh.is_compatibly_divisible(g_bad_re)


def test_is_compatible_rejects_hanging_node_duplicate_degenerate_and_malformed():
    assert not mesh.is_compatible(hanging_node_mesh())

    # Hanging node at large coordinates (1e8) must still be caught.
    shift = 1e8
    pts = [(shift + x, shift + y) for x, y in [(0, 0), (1, 0), (1, 1), (0, 1), (0.5, 0.5)]]
    assert not mesh.is_compatible(mesh.from_triangles(pts, [(0, 1, 2), (0, 4, 3), (4, 2, 3)]))

    # Duplicate / folded triangles sharing an edge on the same side.
    dup_pts = [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)]
    dup = mesh.from_triangles(dup_pts, [(0, 1, 2), (0, 1, 2)])
    assert not mesh.is_compatible(dup)
    assert not mesh.is_compatibly_divisible(dup)

    # Degenerate zero-area triangle.
    degen = mesh.from_triangles([(0.0, 0.0), (1.0, 0.0), (2.0, 0.0)], [(0, 1, 2)])
    assert not mesh.is_compatible(degen)

    # Broken shared bond-bond edge while B=0.
    g = mesh.square(1)
    shared = next(e for e in g.edges if all(g.nodes[n]["label"] == cg.BOND for n in e))
    g.remove_edge(*shared)
    assert not mesh.is_compatible(g)

    # Structurally malformed node attributes return False without raising KeyError/TypeError.
    malformed = nx.Graph()
    malformed.add_node(0, label=cg.T)
    malformed.add_node((0, 1), label=cg.BOND)
    malformed.add_edge(0, (0, 1))
    assert not mesh.is_compatible(malformed)

    # Empty graph, NaN/inf coordinates, non-tuple P1, and bool flags must all fail cleanly.
    assert not mesh.is_compatible(nx.Graph())
    g_nan = mesh.square(1)
    g_nan.nodes[0]["P1"] = (float("nan"), 0.0)
    assert not mesh.is_compatible(g_nan)
    assert not mesh.is_compatibly_divisible(g_nan)

    g_bad_pt = mesh.square(1)
    g_bad_pt.nodes[0]["P1"] = None
    assert not mesh.is_compatible(g_bad_pt)

    g_bool = mesh.square(1)
    g_bool.nodes[0]["R"] = True
    assert not mesh.is_compatible(g_bool)


def test_is_compatible_handles_small_and_deeply_refined_meshes(triangle):
    tiny = mesh.from_triangles([(0.0, 0.0), (1e-6, 1e-6), (0.0, 1e-6)], [(0, 1, 2)])
    assert mesh.is_compatible(tiny)
    assert mesh.is_compatibly_divisible(tiny)

    g = triangle.copy()
    refine(g, contains((0.0, 1.0)), steps=40)
    assert len(cg.triangles(g)) == 41
    assert_clean_conforming(g, expected_area=0.5)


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


def test_refine_cycle_raises_value_error_and_rolls_back():
    g = pinwheel_cycle_mesh()
    before = g.copy()
    seen_steps: list[Step] = []
    with pytest.raises(ValueError, match="cycle"):
        refine_triangle(g, 0, on_step=lambda _g, s: seen_steps.append(s))
    assert nx.utils.graphs_equal(g, before)
    assert seen_steps == []


def test_refine_dirty_graph_rolls_back_own_marks():
    g = mesh.square(2)
    (re1,) = [b for b in cg.bonds(g, 1) if g.nodes[b]["RE"] == 1]
    g.nodes[re1]["BR"] = 1  # pre-existing dirty mark on P3 partner of T7
    before = g.copy()
    seen_steps: list[Step] = []
    with pytest.raises(ValueError, match="BR=1"):
        refine_triangle(g, 7, on_step=lambda _g, s: seen_steps.append(s))
    assert nx.utils.graphs_equal(g, before)
    assert seen_steps == []

    # Pre-existing R=1 mark must also raise rather than silently returning [].
    g_r1 = mesh.square(1)
    g_r1.nodes[0]["R"] = 1
    before_r1 = g_r1.copy()
    with pytest.raises(ValueError, match="R=1"):
        refine_triangle(g_r1, 0)
    assert nx.utils.graphs_equal(g_r1, before_r1)


def test_refine_triangle_criterion_false_and_unknown_id():
    g = mesh.square(1)
    before = g.copy()
    assert refine_triangle(g, 0, criterion=lambda _g, _t: False) == []
    assert nx.utils.graphs_equal(g, before)

    with pytest.raises(ValueError, match="unknown triangle id"):
        refine_triangle(g, 99)

    g.add_node(999, label="not_a_triangle")
    with pytest.raises(ValueError, match="unknown triangle id"):
        refine_triangle(g, 999)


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


def test_point_on_shared_edge_and_vertex_refines_cleanly():
    for point in [(1.0, 1.0), (1.0, 0.5)]:
        g = mesh.square(2)
        applied = refine(g, contains(point), steps=2)
        assert applied
        assert_clean_conforming(g, expected_area=4.0)


def test_in_circle_detects_edge_crossing_and_zero_radius():
    g = mesh.from_triangles([(0.0, 0.0), (10.0, 0.0), (5.0, 10.0)], [(0, 1, 2)])
    # Circle crosses bottom edge without containing center, centroid, or any vertex.
    assert in_circle((5.0, -0.5), 1.0)(g, 0)
    assert not in_circle((5.0, -1.5), 1.0)(g, 0)
    # Zero radius degrades to exact point containment.
    assert in_circle((5.0, 2.0), 0.0)(g, 0)
    assert not in_circle((5.0, -0.1), 0.0)(g, 0)


def test_steps_zero_and_invalid_parameters():
    g = mesh.square(1)
    before = g.copy()
    assert refine(g, everywhere, steps=0) == []
    assert nx.utils.graphs_equal(g, before)
    assert refine(g, contains((99.0, 99.0)), steps=10) == []
    assert nx.utils.graphs_equal(g, before)
    with pytest.raises(ValueError, match="steps"):
        refine(g, everywhere, steps=-1)
    for bad_r in (-0.1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="radius"):
            in_circle((0.0, 0.0), bad_r)
    with pytest.raises(ValueError, match="finite"):
        in_circle((float("nan"), 0.0), 1.0)
    with pytest.raises(ValueError, match="finite"):
        contains((float("inf"), 0.0))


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

    recorded_steps: list[Step] = []

    def record(graph: nx.Graph, step: Step) -> None:
        nonlocal prev_edges
        recorded_steps.append(step)
        if step.production in ("P3", "P4"):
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
    assert [s.production for s in recorded_steps] == applied
    assert recorded_steps[0] == Step("P0", (target,), ())
    assert all(len(s.matched) == 2 and len(s.created) == 4 for s in recorded_steps[4:])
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


def test_cli_refine_at_single_and_repeated_triangles(tmp_path):
    out = tmp_path / "at.png"
    res = CliRunner().invoke(app, ["refine", "-n", "2", "--at", "7", "-o", str(out)])
    assert res.exit_code == 0, res.output
    assert "1. P0(T7)" in res.output
    assert "triangles: 16 -> 18" in res.output
    assert "P3=1" in res.output
    assert out.exists()

    steps_dir = tmp_path / "seq"
    res_seq = CliRunner().invoke(
        app,
        [
            "refine",
            "-n",
            "1",
            "--at",
            "0",
            "--at",
            "4",
            "--at",
            "8",
            "--steps-dir",
            str(steps_dir),
            "-o",
            str(tmp_path / "seq.png"),
        ],
    )
    assert res_seq.exit_code == 0, res_seq.output
    assert "triangles: 4 -> 13 (P0=3, P1=3, P2=3, P3=3, P4=3)" in res_seq.output
    assert len(list(steps_dir.glob("*.png"))) == 16

    # Re-running into the same --steps-dir with fewer steps clears stale step PNGs only.
    keep = steps_dir / "keep.png"
    keep.write_bytes(b"keep")
    res_short = CliRunner().invoke(
        app,
        ["refine", "-n", "1", "--at", "0", "--steps-dir", str(steps_dir), "-o", str(out)],
    )
    assert res_short.exit_code == 0, res_short.output
    assert sorted(p.name for p in steps_dir.iterdir()) == [
        "00_init.png",
        "01_P0_T0.png",
        "02_P1_T0.png",
        "03_P4_T0.png",
        "keep.png",
    ]

    res_bad = CliRunner().invoke(
        app, ["refine", "-n", "1", "--at", "0", "--at", "999", "-o", str(tmp_path / "bad.png")]
    )
    assert res_bad.exit_code == 1
    assert "unknown triangle id: 999" in res_bad.output


def test_cli_refine_accepts_conforming_partially_refined_mesh_and_rejects_cycle(
    tmp_path, monkeypatch
):
    from nvb import cli as cli_mod

    monkeypatch.setitem(cli_mod.MESHES, "fan", lambda _n=1: fan_mesh())
    monkeypatch.setitem(cli_mod.MESHES, "cycle", lambda _n=1: pinwheel_cycle_mesh())
    monkeypatch.setitem(cli_mod.MESHES, "hanging", lambda _n=1: hanging_node_mesh())

    res_ok = CliRunner().invoke(
        app, ["refine", "--mesh", "fan", "--at", "0", "-o", str(tmp_path / "fan.png")]
    )
    assert res_ok.exit_code == 0, res_ok.output
    assert "triangles: 4 -> 9 (P0=1, P1=1, P2=2, P3=2, P4=1)" in res_ok.output

    cycle_steps = tmp_path / "cycle_steps"
    res_cycle = CliRunner().invoke(
        app,
        [
            "refine",
            "--mesh",
            "cycle",
            "--at",
            "0",
            "--steps-dir",
            str(cycle_steps),
            "-o",
            str(tmp_path / "cycle.png"),
        ],
    )
    assert res_cycle.exit_code == 1
    assert "cycle" in res_cycle.output
    assert not cycle_steps.exists()

    res_hang = CliRunner().invoke(
        app, ["refine", "--mesh", "hanging", "--at", "0", "-o", str(tmp_path / "hang.png")]
    )
    assert res_hang.exit_code != 0
    assert "not compatible" in res_hang.output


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
        [
            "refine",
            "-n",
            "4",
            "--circle",
            "2.0",
            "2.0",
            "0.8",
            "--steps",
            "2",
            "--no-graph",
            "-o",
            str(out_c),
        ],
    )
    assert res_c.exit_code == 0, res_c.output
    assert out_c.exists()

    out_none = tmp_path / "none.png"
    res_none = CliRunner().invoke(
        app, ["refine", "-n", "1", "--point", "9.0", "9.0", "--steps", "3", "-o", str(out_none)]
    )
    assert res_none.exit_code == 0, res_none.output
    assert "triangles: 4 -> 4 (no changes)" in res_none.output
    assert out_none.exists()


def test_cli_refine_steps_dir_records_full_p0_p4_derivation(tmp_path):
    steps_dir = tmp_path / "steps"
    out = tmp_path / "out.png"
    res = CliRunner().invoke(
        app,
        [
            "refine",
            "-n",
            "1",
            "--point",
            "0.3",
            "0.55",
            "--steps",
            "2",
            "--steps-dir",
            str(steps_dir),
            "-o",
            str(out),
        ],
    )
    assert res.exit_code == 0, res.output
    assert "triangles: 4 -> 8 (P0=2, P1=2, P2=1, P3=1, P4=2)" in res.output
    assert "1. P0(" in res.output
    assert "8. P3(" in res.output
    pngs = sorted(p.name for p in steps_dir.glob("*.png"))
    assert len(pngs) == 9
    assert pngs[0] == "00_init.png"
    assert any("_P2_" in name for name in pngs)
    assert any("_P3_" in name for name in pngs)
    assert any("_P4_" in name for name in pngs)


@pytest.mark.parametrize(
    "args",
    [
        ["refine", "--point", "0.5", "0.5", "--at", "0"],
        ["refine", "--at", "0", "--steps", "2"],
        ["refine", "--at", "999"],
        ["refine", "--at", "0", "--at", "-1"],
        ["refine", "--mesh", "unknown"],
        ["refine", "--point", "nan", "0.5"],
        ["refine", "--circle", "nan", "0.5", "1.0"],
        ["refine", "--circle", "0.5", "0.5", "-1.0"],
        ["refine", "--circle", "0.5", "0.5", "nan"],
        ["apply", "P0", "--at", "-1"],
        ["draw", "-n", "0"],
        ["draw", "--mesh", "unknown"],
        ["apply", "P0", "--mesh", "unknown"],
    ],
)
def test_cli_refine_rejects_invalid_options(args, tmp_path):
    res = CliRunner().invoke(app, [*args, "-o", str(tmp_path / "err.png")])
    assert res.exit_code != 0
