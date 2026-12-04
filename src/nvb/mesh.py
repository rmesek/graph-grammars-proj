"""Builders of initial meshes (as cp-graphs) used by tests, the CLI and notebooks."""

from collections.abc import Sequence

import networkx as nx

from nvb.graph import (
    BOND,
    INDICES,
    Bond,
    Point,
    T,
    add_triangle,
    bonds,
    connect,
    distance,
    neighbour,
    side,
    triangles,
    vertices,
)


def from_triangles(
    points: Sequence[Point],
    tris: Sequence[tuple[int, int, int]],
    refinement: Sequence[int] | None = None,
    *,
    check_compatible: bool = False,
) -> nx.Graph:
    """Build a cp-graph from point coordinates and triangles given as point indices.

    ``refinement[k]`` is the bond index (1..3) of the refinement edge of triangle ``k``;
    by default the longest side is used. Shared sides are connected, the rest get ``B=1``.
    Set ``check_compatible=True`` to require every triangle to be compatibly divisible (slide 13).
    """
    g = nx.Graph()
    sides: dict[frozenset[int], list[Bond]] = {}
    for k, tri in enumerate(tris):
        pts = [points[v] for v in tri]
        ref = refinement[k] if refinement else _longest(pts)
        t = add_triangle(g, *pts, re=[int(i == ref) for i in INDICES])
        for i in INDICES:
            key = frozenset(v for j, v in enumerate(tri, 1) if j != i)
            sides.setdefault(key, []).append((t, i))
    for owners in sides.values():
        if len(owners) == 2:
            connect(g, *owners)
        else:
            g.nodes[owners[0]]["B"] = 1
    if check_compatible:
        check_compatibly_divisible(g)
    return g


def square(n: int = 1) -> nx.Graph:
    """``n x n`` unit cells, each split by both diagonals into 4 triangles (as on the slides)."""
    if n < 1:
        raise ValueError("n must be >= 1")
    points: list[Point] = [(x, y) for y in range(n + 1) for x in range(n + 1)]
    tris: list[tuple[int, int, int]] = []
    for y in range(n):
        for x in range(n):
            a, b = y * (n + 1) + x, y * (n + 1) + x + 1
            c, d = b + n + 1, a + n + 1
            m = len(points)
            points.append((x + 0.5, y + 0.5))
            tris += [(a, b, m), (b, c, m), (c, d, m), (d, a, m)]
    return from_triangles(points, tris)


def is_compatibly_divisible(g: nx.Graph) -> bool:
    """True if every triangle's RE is on the boundary or shared as RE with its neighbour."""
    for t in triangles(g):
        re_bonds = [b for b in bonds(g, t) if g.nodes[b]["RE"]]
        if len(re_bonds) != 1:
            return False
        re = re_bonds[0]
        other = neighbour(g, re)
        if other is None:
            if g.nodes[re]["B"] != 1:
                return False
        elif g.nodes[other]["RE"] != 1:
            return False
    return True


def check_compatibly_divisible(g: nx.Graph) -> None:
    """Raise ``ValueError`` if ``g`` is not a compatibly divisible initial mesh (slide 13)."""
    if not is_compatibly_divisible(g):
        raise ValueError("initial mesh is not compatibly divisible")


def is_compatible(g: nx.Graph) -> bool:
    """True if ``g`` is a valid conforming (compatible) mesh with no hanging nodes (slide 12)."""
    sides: dict[frozenset[Point], list[Bond]] = {}
    for n, d in g.nodes(data=True):
        label = d.get("label")
        if label == BOND:
            owners = [x for x in g[n] if g.nodes[x].get("label") == T]
            others = [x for x in g[n] if g.nodes[x].get("label") == BOND]
            if len(owners) != 1 or len(others) > 1:
                return False
            if d["RE"] not in (0, 1) or d["B"] not in (0, 1) or d["BR"] not in (0, 1):
                return False
            sides.setdefault(frozenset(side(g, n)), []).append(n)
        elif label != T:
            return False
    for t in triangles(g):
        bs = bonds(g, t)
        if len(g[t]) != 3 or [g.nodes[b]["index"] for b in bs] != list(INDICES):
            return False
        if g.nodes[t]["R"] not in (0, 1):
            return False
        if sum(g.nodes[b]["RE"] for b in bs) != 1:
            return False
        if _area(vertices(g, t)) <= 0:
            return False
    boundary_edges: list[tuple[Point, Point]] = []
    boundary_pts: set[Point] = set()
    for edge_bonds in sides.values():
        if len(edge_bonds) == 2:
            b0, b1 = edge_bonds
            if neighbour(g, b0) != b1 or g.nodes[b0]["B"] != 0 or g.nodes[b1]["B"] != 0:
                return False
        elif len(edge_bonds) == 1:
            (b0,) = edge_bonds
            if neighbour(g, b0) is not None or g.nodes[b0]["B"] != 1:
                return False
            u, v = side(g, b0)
            boundary_edges.append((u, v))
            boundary_pts.update((u, v))
        else:
            return False
    # Any hanging node on an edge leaves that edge and its sub-edges unmatched (B == 1).
    return not any(_on_open_segment(p, u, v) for u, v in boundary_edges for p in boundary_pts)


def _longest(pts: Sequence[Point]) -> int:
    return max(INDICES, key=lambda i: distance(pts[i % 3], pts[(i + 1) % 3]))


def _area(pts: tuple[Point, Point, Point]) -> float:
    (ax, ay), (bx, by), (cx, cy) = pts
    return abs((bx - ax) * (cy - ay) - (by - ay) * (cx - ax)) / 2


def _on_open_segment(p: Point, a: Point, b: Point, eps: float = 1e-12) -> bool:
    if p == a or p == b:
        return False
    cross = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
    if abs(cross) > eps * max(1.0, distance(a, b)):
        return False
    return (
        min(a[0], b[0]) - eps <= p[0] <= max(a[0], b[0]) + eps
        and min(a[1], b[1]) - eps <= p[1] <= max(a[1], b[1]) + eps
    )


MESHES = {"square": square}
