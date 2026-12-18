"""Tests for Group 1, Derivation 2 (``docs/GRUPA1_Zadanie2.pdf``): three adaptations T0, T9, T16.

The meshes after each adaptation are written down from the PDF with its triangle ids. Our P3
numbers the children of the lower-id parent first, the PDF sometimes the other way round, so
eight triangles carry different ids (``SLIDE_TO_OURS``); vertices, refinement edges and the
productions applied are the same.
"""

import networkx as nx
from typer.testing import CliRunner

from nvb import graph as cg
from nvb import mesh
from nvb.cli import app
from nvb.derivations.group1 import derivation2_mesh
from nvb.graph import midpoint
from nvb.productions.base import Step
from nvb.refine import refine_triangle

P: dict[str, cg.Point] = {
    "O": (0.0, 0.0),
    "C": (2.67, 0.42),
    "B": (1.85, 2.25),
    "A": (-0.62, 2.9),
    "H": (-2.64, 1.76),
    "G": (-3.89, 0.0),
    "F": (-2.42, -1.68),
    "E": (-0.09, -2.23),
    "D": (2.38, -1.58),
}
# New vertices v9..v13 of the PDF, in the order they appear.
P["v9"] = midpoint(P["O"], P["B"])
P["v10"] = midpoint(P["O"], P["D"])
P["v11"] = midpoint(P["C"], P["O"])
P["v12"] = midpoint(P["C"], P["B"])
P["v13"] = midpoint(P["v9"], P["C"])

# PDF id -> peak, then the two ends of the refinement edge.
INIT = {0: "C B O", 1: "A B O", 2: "A H O", 3: "G H O", 4: "G F O", 5: "E F O", 6: "E D O"}
INIT[7] = "C D O"
ADAPT_1 = {k: v for k, v in INIT.items() if k > 1} | {
    8: "v9 C B",
    9: "v9 C O",
    10: "v9 A B",
    11: "v9 A O",
}
ADAPT_2 = {k: v for k, v in ADAPT_1.items() if k not in (6, 7, 9)} | {
    12: "v10 C D",
    14: "v10 E D",
    15: "v10 E O",
    16: "v11 v9 C",
    17: "v11 v9 O",
    18: "v11 v10 C",
    19: "v11 v10 O",
}
ADAPT_3 = {k: v for k, v in ADAPT_2.items() if k not in (8, 16)} | {
    21: "v12 v9 B",
    22: "v13 v11 C",
    23: "v13 v11 v9",
    24: "v13 v12 C",
    25: "v13 v12 v9",
}
SLIDE_TO_OURS = {12: 14, 13: 15, 14: 12, 15: 13, 22: 23, 23: 22, 24: 25, 25: 24}

EXPECTED_STEPS = [
    [Step("P0", (0,)), Step("P1", (0,)), Step("P3", (0, 1), (8, 9, 10, 11))],
    [
        Step("P0", (9,)),
        Step("P1", (9,)),
        Step("P2", (9, 7)),
        Step("P3", (7, 6), (12, 13, 14, 15)),
        Step("P3", (9, 15), (16, 17, 18, 19)),  # PDF: P3(T9, T13)
    ],
    [
        Step("P0", (16,)),
        Step("P1", (16,)),
        Step("P2", (16, 8)),
        Step("P4", (8,), (20, 21)),
        Step("P3", (16, 20), (22, 23, 24, 25)),
    ],
]


def _state(g: nx.Graph) -> dict[int, tuple[frozenset, frozenset]]:
    """Triangle id -> (its vertices, the ends of its refinement edge)."""
    out = {}
    for t in cg.triangles(g):
        (re,) = [b for b in cg.bonds(g, t) if g.nodes[b]["RE"] == 1]
        out[t] = frozenset(cg.vertices(g, t)), frozenset(cg.side(g, re))
    return out


def _expected(panel: dict[int, str]) -> dict[int, tuple[frozenset, frozenset]]:
    out = {}
    for t, spec in panel.items():
        peak, *ends = (P[name] for name in spec.split())
        out[SLIDE_TO_OURS.get(t, t)] = frozenset([peak, *ends]), frozenset(ends)
    return out


def _clean(g: nx.Graph) -> bool:
    return all(g.nodes[t]["R"] == 0 for t in cg.triangles(g)) and all(
        g.nodes[b]["BR"] == 0 for t in cg.triangles(g) for b in cg.bonds(g, t)
    )


def test_initial_mesh_matches_pdf():
    g = derivation2_mesh()
    assert _state(g) == _expected(INIT)
    assert mesh.is_compatibly_divisible(g)
    assert _clean(g)


def test_three_adaptations_match_pdf(viz_save):
    g = derivation2_mesh()
    viz_save(g, "0-init")
    recorded: list[Step] = []

    def record(cur: nx.Graph, step: Step) -> None:
        recorded.append(step)
        assert mesh.is_compatible(cur)  # no hanging node after any step

    for k, (t, panel, steps) in enumerate(
        zip((0, 9, 16), (ADAPT_1, ADAPT_2, ADAPT_3), EXPECTED_STEPS, strict=True), 1
    ):
        recorded.clear()
        refine_triangle(g, t, on_step=record)
        viz_save(g, f"{k}-after-T{t}")
        assert recorded == steps
        assert _state(g) == _expected(panel)
        assert _clean(g)


def test_cli_runs_all_adaptations(tmp_path):
    steps_dir = tmp_path / "steps"
    args = ["refine", "--mesh", "group1-d2", "--at", "0", "--at", "9", "--at", "16"]
    res = CliRunner().invoke(
        app, [*args, "--steps-dir", str(steps_dir), "-o", str(tmp_path / "final.png")]
    )
    assert res.exit_code == 0, res.output
    assert "triangles: 8 -> 17 (P0=3, P1=3, P2=2, P3=4, P4=1)" in res.output
    assert len(list(steps_dir.glob("*.png"))) == 1 + 13
