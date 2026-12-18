"""Tests for Group 2, Task 2 (``docs/GRUPA2_Zadanie2.pdf``, pages 1–8).

Every intermediate graph across all three consecutive adaptations (15 production steps) is
compared by hand against the full cp-graph produced by ``RefineTriangle``: nodes, edges,
attributes (``R``, ``RE``, ``B``, ``BR``) and coordinates.
"""

import networkx as nx
import pytest
from typer.testing import CliRunner

from nvb import graph as cg
from nvb import mesh
from nvb.cli import app
from nvb.derivations.group2 import derivation2_mesh
from nvb.productions.base import Step
from nvb.refine import refine_triangle

# Initial vertices (O + outer hexagon A..G) and the six bisection midpoints (C, M1..M5).
_BASE_POINTS: dict[str, cg.Point] = {
    "O": (0.0, 0.0),
    "A": (-1.28, 1.29),
    "B": (0.66, 2.08),
    "D": (2.08, 0.68),
    "E": (1.89, -1.19),
    "F": (-0.20, -1.57),
    "G": (-1.94, -0.49),
}
POINTS: dict[str, cg.Point] = {
    **_BASE_POINTS,
    "C": cg.midpoint(_BASE_POINTS["D"], _BASE_POINTS["B"]),
    "M1": cg.midpoint(_BASE_POINTS["A"], _BASE_POINTS["O"]),
    "M2": cg.midpoint(_BASE_POINTS["O"], _BASE_POINTS["B"]),
    "M3": cg.midpoint(_BASE_POINTS["D"], _BASE_POINTS["E"]),
    "M4": cg.midpoint(_BASE_POINTS["O"], _BASE_POINTS["D"]),
}
POINTS["M5"] = cg.midpoint(POINTS["C"], POINTS["O"])

# Triangle id -> (P1, P2, P3) with P1 = peak, so bond 1 (P2-P3) is the refinement edge.
# Sibling pairs (12/13, 18/19, 20/21, 22/23, 24/25) follow ``graph.bisect()`` order
# (e.g. T12 here is the triangle labelled T13 on pages 4–8 of ``docs/GRUPA2_Zadanie2.pdf``).
PANEL_0: dict[int, tuple[str, str, str]] = {
    0: ("O", "D", "B"),
    1: ("B", "A", "O"),
    2: ("G", "A", "O"),
    3: ("G", "F", "O"),
    4: ("E", "F", "O"),
    5: ("O", "D", "E"),
}
PANEL_1 = {
    **{k: PANEL_0[k] for k in (1, 2, 3, 4, 5)},
    6: ("C", "O", "D"),
    7: ("C", "O", "B"),
}
PANEL_2 = {
    **{k: PANEL_1[k] for k in (3, 4, 5, 6, 7)},
    8: ("M1", "B", "A"),
    9: ("M1", "B", "O"),
    10: ("M1", "G", "A"),
    11: ("M1", "G", "O"),
}
PANEL_3 = {
    **{k: PANEL_2[k] for k in (3, 4, 5, 6, 8, 10, 11)},
    12: ("M2", "C", "O"),
    13: ("M2", "C", "B"),
    14: ("M2", "M1", "B"),
    15: ("M2", "M1", "O"),
}
PANEL_4 = {
    **{k: PANEL_3[k] for k in (3, 4, 6, 8, 10, 11, 12, 13, 14, 15)},
    16: ("M3", "O", "D"),
    17: ("M3", "O", "E"),
}
PANEL_5 = {
    **{k: PANEL_4[k] for k in (3, 4, 8, 10, 11, 12, 13, 14, 15, 17)},
    18: ("M4", "C", "O"),
    19: ("M4", "C", "D"),
    20: ("M4", "M3", "O"),
    21: ("M4", "M3", "D"),
}
PANEL_6 = {
    **{k: PANEL_5[k] for k in (3, 4, 8, 10, 11, 13, 14, 15, 17, 19, 20, 21)},
    22: ("M5", "M2", "C"),
    23: ("M5", "M2", "O"),
    24: ("M5", "M4", "C"),
    25: ("M5", "M4", "O"),
}

EXPECTED_STEPS = [
    # Adaptation 1: refine(T0) — boundary refinement edge (page 1)
    Step("P0", (0,)),
    Step("P1", (0,)),
    Step("P4", (0,), (6, 7)),
    # Adaptation 2: refine(T7) — chain T7 -> T1 -> T2, mates (pages 2–4)
    Step("P0", (7,)),
    Step("P1", (7,)),
    Step("P2", (7, 1)),
    Step("P3", (1, 2), (8, 9, 10, 11)),
    Step("P3", (7, 9), (12, 13, 14, 15)),
    # Adaptation 3: refine(T12) [PDF T13] — chain T12 -> T6 -> T5, boundary (pages 5–8)
    Step("P0", (12,)),
    Step("P1", (12,)),
    Step("P2", (12, 6)),
    Step("P2", (6, 5)),
    Step("P4", (5,), (16, 17)),
    Step("P3", (6, 16), (18, 19, 20, 21)),
    Step("P3", (12, 18), (22, 23, 24, 25)),
]


def _area(g: nx.Graph, t: int) -> float:
    (ax, ay), (bx, by), (cx, cy) = cg.vertices(g, t)
    return abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) / 2


def _re_bond(g: nx.Graph, t: int) -> cg.Bond:
    (re,) = [b for b in cg.bonds(g, t) if g.nodes[b]["RE"] == 1]
    return re


def _re_partner(g: nx.Graph, t: int) -> tuple[int, bool] | None:
    """Return ``(neighbour_triangle_id, is_mutual_re)`` across ``t``'s RE, or ``None``."""
    other = cg.neighbour(g, _re_bond(g, t))
    if other is None:
        return None
    return cg.owner(g, other), g.nodes[other]["RE"] == 1


def _adjacent_pairs(g: nx.Graph) -> set[frozenset[int]]:
    pairs: set[frozenset[int]] = set()
    for t in cg.triangles(g):
        for b in cg.bonds(g, t):
            if (other := cg.neighbour(g, b)) is not None:
                pairs.add(frozenset({t, cg.owner(g, other)}))
    return pairs


def _panel(
    tris: dict[int, tuple[str, str, str]],
    next_id: int,
    *,
    r: tuple[int, ...] = (),
    br: tuple[int, ...] = (),
) -> nx.Graph:
    """Expected cp-graph for a derivation stage; ``r``/``br`` mark ``R=1`` and RE ``BR=1``."""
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


def test_derivation2_initial_mesh_structure_and_attributes(viz_save):
    g = derivation2_mesh()
    viz_save(g, "init")

    assert nx.utils.graphs_equal(g, _panel(PANEL_0, next_id=6))
    assert sorted(cg.triangles(g)) == [0, 1, 2, 3, 4, 5]
    assert g.graph["next_id"] == 6
    assert mesh.is_compatible(g)
    assert mesh.is_compatibly_divisible(g)

    assert all(g.nodes[t]["R"] == 0 for t in cg.triangles(g))
    assert all(g.nodes[b]["BR"] == 0 for t in cg.triangles(g) for b in cg.bonds(g, t))

    # Cyclic adjacency around O = (0, 0) matching page 1 of GRUPA2_Zadanie2.pdf.
    assert _adjacent_pairs(g) == {
        frozenset({0, 1}),
        frozenset({1, 2}),
        frozenset({2, 3}),
        frozenset({3, 4}),
        frozenset({4, 5}),
        frozenset({5, 0}),
    }

    # Exact refinement-edge topology from page 1.
    assert _re_partner(g, 0) is None
    assert g.nodes[_re_bond(g, 0)]["B"] == 1
    assert _re_partner(g, 1) == (2, True)
    assert _re_partner(g, 2) == (1, True)
    assert _re_partner(g, 3) == (4, True)
    assert _re_partner(g, 4) == (3, True)
    assert _re_partner(g, 5) is None
    assert g.nodes[_re_bond(g, 5)]["B"] == 1

    areas = {0: 1.9388, 1: 1.7569, 2: 1.5649, 3: 1.4739, 4: 1.60265, 5: 1.8802}
    for t, a in areas.items():
        assert _area(g, t) == pytest.approx(a)
    assert sum(_area(g, t) for t in cg.triangles(g)) == pytest.approx(10.21735)


def test_cli_draws_group2_d2_initial_mesh(tmp_path):
    out = tmp_path / "group2_d2.png"
    res = CliRunner().invoke(app, ["draw", "--mesh", "group2-d2", "-o", str(out)])
    assert res.exit_code == 0, res.output
    assert out.read_bytes().startswith(b"\x89PNG")


def test_derivation2_matches_pdf_step_by_step(viz_save):
    g = derivation2_mesh()
    viz_save(g, "00-init")
    steps: list[Step] = []
    graphs: list[nx.Graph] = []

    def record(cur: nx.Graph, step: Step) -> None:
        steps.append(step)
        graphs.append(cur.copy())
        viz_save(cur, f"{len(steps):02d}-{step.production}")

    assert refine_triangle(g, 0, on_step=record) == ["P0", "P1", "P4"]
    assert refine_triangle(g, 7, on_step=record) == ["P0", "P1", "P2", "P3", "P3"]
    assert refine_triangle(g, 12, on_step=record) == ["P0", "P1", "P2", "P2", "P4", "P3", "P3"]
    assert steps == EXPECTED_STEPS

    expected = [
        # Adaptation 1
        _panel(PANEL_0, 6, r=(0,)),
        _panel(PANEL_0, 6, r=(0,), br=(0,)),
        _panel(PANEL_1, 8),
        # Adaptation 2
        _panel(PANEL_1, 8, r=(7,)),
        _panel(PANEL_1, 8, r=(7,), br=(7,)),
        _panel(PANEL_1, 8, r=(7,), br=(7, 1)),
        _panel(PANEL_2, 12, r=(7,), br=(7,)),
        _panel(PANEL_3, 16),
        # Adaptation 3
        _panel(PANEL_3, 16, r=(12,)),
        _panel(PANEL_3, 16, r=(12,), br=(12,)),
        _panel(PANEL_3, 16, r=(12,), br=(12, 6)),
        _panel(PANEL_3, 16, r=(12,), br=(12, 6, 5)),
        _panel(PANEL_4, 18, r=(12,), br=(12, 6)),
        _panel(PANEL_5, 22, r=(12,), br=(12,)),
        _panel(PANEL_6, 26),
    ]
    for step, actual, want in zip(steps, graphs, expected, strict=True):
        assert nx.utils.graphs_equal(actual, want), f"graph after {step} differs from PDF"
        assert mesh.is_compatible(actual)

    assert sorted(cg.triangles(g)) == [3, 4, 8, 10, 11, 13, 14, 15, 17, 19, 20, 21, 22, 23, 24, 25]
    assert g.graph["next_id"] == 26
    assert all(g.nodes[t]["R"] == 0 for t in cg.triangles(g))
    assert all(g.nodes[b]["BR"] == 0 for t in cg.triangles(g) for b in cg.bonds(g, t))
    assert sum(_area(g, t) for t in cg.triangles(g)) == pytest.approx(10.21735)


def test_cli_runs_group2_d2_derivation_and_saves_steps(tmp_path):
    steps_dir = tmp_path / "steps"
    res = CliRunner().invoke(
        app,
        [
            "refine",
            "--mesh",
            "group2-d2",
            "--at",
            "0",
            "--at",
            "7",
            "--at",
            "12",
            "--steps-dir",
            str(steps_dir),
            "-o",
            str(tmp_path / "final.png"),
        ],
    )
    assert res.exit_code == 0, res.output
    assert "triangles: 6 -> 16 (P0=3, P1=3, P2=3, P3=4, P4=2)" in res.output
    assert sorted(p.name for p in steps_dir.iterdir()) == [
        "00_init.png",
        "01_P0_T0.png",
        "02_P1_T0.png",
        "03_P4_T0.png",
        "04_P0_T7.png",
        "05_P1_T7.png",
        "06_P2_T7_T1.png",
        "07_P3_T1_T2.png",
        "08_P3_T7_T9.png",
        "09_P0_T12.png",
        "10_P1_T12.png",
        "11_P2_T12_T6.png",
        "12_P2_T6_T5.png",
        "13_P4_T5.png",
        "14_P3_T6_T16.png",
        "15_P3_T12_T18.png",
    ]
