"""Tests for Group 2, Derivation 1 initial mesh (``docs/NewestVertex_part2.pdf``, slide 10)."""

import networkx as nx
import pytest
from typer.testing import CliRunner

from nvb import graph as cg
from nvb import mesh
from nvb.cli import app
from nvb.derivations.group2 import derivation1_mesh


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


def test_derivation1_initial_mesh_structure_and_attributes(viz_save):
    g = derivation1_mesh()
    viz_save(g, "init")

    assert sorted(cg.triangles(g)) == [1, 2, 3, 4, 5, 6, 7]
    assert g.graph["next_id"] == 8
    assert mesh.is_compatible(g)
    assert not mesh.is_compatibly_divisible(g)

    assert all(g.nodes[t]["R"] == 0 for t in cg.triangles(g))
    assert all(g.nodes[b]["BR"] == 0 for t in cg.triangles(g) for b in cg.bonds(g, t))

    # Cyclic adjacency around O = (0, 0) matching slide 10.
    assert _adjacent_pairs(g) == {
        frozenset({1, 2}),
        frozenset({2, 3}),
        frozenset({3, 4}),
        frozenset({4, 5}),
        frozenset({5, 6}),
        frozenset({6, 7}),
        frozenset({7, 1}),
    }

    # Exact refinement-edge topology from slide 10.
    assert _re_partner(g, 1) == (2, True)
    assert _re_partner(g, 2) == (1, True)
    assert _re_partner(g, 3) == (4, True)
    assert _re_partner(g, 4) == (3, True)
    assert _re_partner(g, 5) is None
    assert g.nodes[_re_bond(g, 5)]["B"] == 1
    assert _re_partner(g, 6) == (5, False)
    assert _re_partner(g, 7) == (1, False)

    # Exact triangle areas; T6 and T7 are the two equal halves of sector O-B-D.
    areas = {1: 2.3, 2: 2.03, 3: 2.11, 4: 2.33, 5: 2.495, 6: 1.19, 7: 1.19}
    for t, a in areas.items():
        assert _area(g, t) == pytest.approx(a)
    assert sum(_area(g, t) for t in cg.triangles(g)) == pytest.approx(13.645)


def test_cli_draws_group2_d1_initial_mesh(tmp_path):
    out = tmp_path / "group2_d1.png"
    res = CliRunner().invoke(app, ["draw", "--mesh", "group2-d1", "-o", str(out)])
    assert res.exit_code == 0, res.output
    assert out.read_bytes().startswith(b"\x89PNG")
