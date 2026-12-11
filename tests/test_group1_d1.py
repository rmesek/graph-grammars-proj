"""Tests for Group 1, Derivation 1 (``docs/NewestVertex_part2.pdf``, slide 9).

The slide's panels are written down by hand, with the slide's triangle ids, and compared with
the whole graphs produced by the driver: nodes, edges, attributes and coordinates.
"""

import networkx as nx
from typer.testing import CliRunner

from nvb import graph as cg
from nvb import mesh
from nvb.cli import app
from nvb.derivations.group1 import derivation1_mesh
from nvb.productions.base import Step
from nvb.refine import refine_triangle

# Mesh vertices: Left, Right, Top, Bottom, Center; M, N, S = midpoints of T-C, B-C, R-C.
POINTS: dict[str, cg.Point] = {
    "C": (0.0, 0.0),
    "L": (-3.2, 0.13),
    "R": (2.8, 0.13),
    "T": (-0.2, 1.65),
    "B": (-0.2, -1.68),
    "M": (-0.1, 0.825),
    "N": (-0.1, -0.84),
    "S": (1.4, 0.065),
}

# Slide id -> vertices P1 P2 P3. P1 is the peak, so bond 1 (P2-P3) is the refinement edge.
PANEL_1 = {2: "LBC", 3: "RBC", 4: "MRT", 5: "MRC", 6: "MLT", 7: "MLC"}
PANEL_3 = {
    **{4: "MRT", 5: "MRC", 6: "MLT", 7: "MLC"},
    **{8: "NLB", 9: "NLC", 10: "NRB", 11: "NRC"},
}
PANEL_4 = {
    **{4: "MRT", 6: "MLT", 7: "MLC", 8: "NLB", 9: "NLC", 10: "NRB"},
    **{12: "SMR", 13: "SMC", 14: "SNR", 15: "SNC"},
}

EXPECTED_STEPS = [
    Step("P0", (5,)),
    Step("P1", (5,)),
    Step("P2", (5, 3)),
    Step("P3", (3, 2), (8, 9, 10, 11)),
    Step("P3", (5, 11), (12, 13, 14, 15)),
]


def _panel(tris: dict[int, str], next_id: int, *, r: tuple = (), br: tuple = ()) -> nx.Graph:
    """Graph of a slide panel; ``r`` / ``br`` = ids with ``R=1`` / ``BR=1`` on their RE."""
    names = list(POINTS)
    g = mesh.from_triangles(
        list(POINTS.values()),
        [(names.index(x), names.index(y), names.index(z)) for x, y, z in tris.values()],
        refinement=[1] * len(tris),
    )
    ids = dict(enumerate(tris))
    g = nx.relabel_nodes(g, lambda n: (ids[n[0]], n[1]) if isinstance(n, tuple) else ids[n])
    g.graph["next_id"] = next_id
    for t in r:
        g.nodes[t]["R"] = 1
    for t in br:
        g.nodes[(t, 1)]["BR"] = 1
    return g


def test_initial_mesh_matches_panel_1():
    g = derivation1_mesh()
    assert nx.utils.graphs_equal(g, _panel(PANEL_1, next_id=8))
    assert mesh.is_compatible(g)
    # T5 (RE facing T3) starts the compatibility chain, so the mesh is not divisible as it is.
    assert not mesh.is_compatibly_divisible(g)


def test_derivation_matches_slide_9_step_by_step(viz_save):
    g = derivation1_mesh()
    viz_save(g, "0-init")
    steps: list[Step] = []
    graphs: list[nx.Graph] = []

    def record(cur: nx.Graph, step: Step) -> None:
        steps.append(step)
        graphs.append(cur.copy())
        viz_save(cur, f"{len(steps)}-{step.production}")

    assert refine_triangle(g, 5, on_step=record) == ["P0", "P1", "P2", "P3", "P3"]
    assert steps == EXPECTED_STEPS

    expected = [
        _panel(PANEL_1, 8, r=(5,)),  # P0: T5 marked for refinement
        _panel(PANEL_1, 8, r=(5,), br=(5,)),  # P1: its refinement edge right-C
        _panel(PANEL_1, 8, r=(5,), br=(5, 3)),  # P2 (panel 2): chain T5 -> T3, mate T2
        _panel(PANEL_3, 12, r=(5,), br=(5,)),  # P3 (panel 3): T2, T3 bisected
        _panel(PANEL_4, 16),  # P3 (panel 4): T5, T11 bisected, no marks left
    ]
    for step, actual, want in zip(steps, graphs, expected, strict=True):
        assert nx.utils.graphs_equal(actual, want), f"graph after {step} differs from the slide"
        assert mesh.is_compatible(actual)  # no hanging nodes at any stage


def test_cli_runs_derivation_and_saves_every_step(tmp_path):
    steps_dir = tmp_path / "steps"
    args = ["refine", "--mesh", "group1-d1", "--at", "5", "--steps-dir", str(steps_dir)]
    res = CliRunner().invoke(app, [*args, "-o", str(tmp_path / "final.png")])
    assert res.exit_code == 0, res.output
    assert "triangles: 6 -> 10 (P0=1, P1=1, P2=1, P3=2)" in res.output
    assert sorted(p.name for p in steps_dir.iterdir()) == [
        "00_init.png",
        "01_P0_T5.png",
        "02_P1_T5.png",
        "03_P2_T5_T3.png",
        "04_P3_T3_T2.png",
        "05_P3_T5_T11.png",
    ]
