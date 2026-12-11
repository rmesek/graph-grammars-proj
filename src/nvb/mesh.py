"""Builders of initial meshes (as cp-graphs) used by tests, the CLI and notebooks."""

import math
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
    owner,
    side,
    triangles,
    vertices,
)


def from_triangles(
    points: Sequence[Point],
    tris: Sequence[tuple[int, int, int]],
    refinement: Sequence[int] | None = None,
    *,
    start_id: int = 0,
    check_compatible: bool = False,
) -> nx.Graph:
    """Build a cp-graph from point coordinates and triangles given as point indices.

    ``refinement[k]`` is the bond index (1..3) of the refinement edge of triangle ``k``;
    by default the longest side is used. Shared sides are connected, the rest get ``B=1``.
    ``start_id`` sets the first assigned triangle id (default ``0``).
    Set ``check_compatible=True`` to require a conforming, compatibly divisible mesh (slide 13).
    """
    if start_id < 0:
        raise ValueError("start_id must be >= 0")
    if refinement is not None and len(refinement) != len(tris):
        raise ValueError("refinement must have the same length as tris")
    for p in points:
        if not _is_point(p):
            raise ValueError(f"point coordinates must be finite numbers, got {p!r}")
    g = nx.Graph(next_id=start_id)
    sides: dict[frozenset[int], list[Bond]] = {}
    for k, tri in enumerate(tris):
        if len(set(tri)) != 3:
            raise ValueError("triangle must have three distinct vertex indices")
        pts = [points[v] for v in tri]
        ref = refinement[k] if refinement is not None else _longest(pts)
        if ref not in INDICES:
            raise ValueError(f"refinement index must be in 1..3, got {ref}")
        t = add_triangle(g, *pts, re=[int(i == ref) for i in INDICES])
        for i in INDICES:
            key = frozenset(v for j, v in enumerate(tri, 1) if j != i)
            sides.setdefault(key, []).append((t, i))
    for owners in sides.values():
        if len(owners) == 2:
            connect(g, *owners)
        elif len(owners) == 1:
            g.nodes[owners[0]]["B"] = 1
        else:
            raise ValueError("non-manifold mesh: more than two triangles share an edge")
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
    """True if ``g`` is conforming and every triangle's RE is boundary or mutual RE."""
    if not is_compatible(g):
        return False
    for t in triangles(g):
        (re,) = (b for b in bonds(g, t) if g.nodes[b]["RE"] == 1)
        other = neighbour(g, re)
        if other is not None and g.nodes[other]["RE"] != 1:
            return False
    return True


def check_compatibly_divisible(g: nx.Graph) -> None:
    """Raise ``ValueError`` if ``g`` is not a compatibly divisible initial mesh (slide 13)."""
    if not is_compatibly_divisible(g):
        raise ValueError("initial mesh is not compatibly divisible")


def is_compatible(g: nx.Graph) -> bool:
    """True if ``g`` is a valid conforming (compatible) mesh with no hanging nodes (slide 12)."""
    bond_nodes: list[Bond] = []
    for n, d in g.nodes(data=True):
        label = d.get("label")
        if label == BOND:
            owners = [x for x in g[n] if g.nodes[x].get("label") == T]
            others = [x for x in g[n] if g.nodes[x].get("label") == BOND]
            if len(owners) != 1 or len(others) > 1 or len(g[n]) != len(owners) + len(others):
                return False
            if (
                not _is_index(d.get("index"))
                or not _is_bit(d.get("RE"))
                or not _is_bit(d.get("B"))
                or not _is_bit(d.get("BR"))
            ):
                return False
            bond_nodes.append(n)
        elif label == T:
            if not _is_bit(d.get("R")) or not all(_is_point(d.get(k)) for k in ("P1", "P2", "P3")):
                return False
        else:
            return False

    tris = triangles(g)
    if not tris:
        return False
    for t in tris:
        bs = bonds(g, t)
        if len(g[t]) != 3 or [g.nodes[b]["index"] for b in bs] != list(INDICES):
            return False
        if sum(g.nodes[b]["RE"] for b in bs) != 1:
            return False
        if not (_area(vertices(g, t)) > 0):
            return False

    sides: dict[frozenset[Point], list[Bond]] = {}
    for b in bond_nodes:
        sides.setdefault(frozenset(side(g, b)), []).append(b)

    boundary_edges: list[tuple[Point, Point]] = []
    boundary_pts: set[Point] = set()
    for edge_bonds in sides.values():
        if len(edge_bonds) == 2:
            b0, b1 = edge_bonds
            if neighbour(g, b0) != b1 or g.nodes[b0]["B"] != 0 or g.nodes[b1]["B"] != 0:
                return False
            u, v = side(g, b0)
            p0 = vertices(g, owner(g, b0))[g.nodes[b0]["index"] - 1]
            p1 = vertices(g, owner(g, b1))[g.nodes[b1]["index"] - 1]
            if not (_cross(u, v, p0) * _cross(u, v, p1) < 0):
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


def _is_bit(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v in (0, 1)


def _is_index(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v in INDICES


def _is_point(v: object) -> bool:
    return (
        isinstance(v, tuple)
        and len(v) == 2
        and all(
            isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in v
        )
    )


def _longest(pts: Sequence[Point]) -> int:
    return max(INDICES, key=lambda i: distance(pts[i % 3], pts[(i + 1) % 3]))


def _cross(a: Point, b: Point, p: Point) -> float:
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def _area(pts: tuple[Point, Point, Point]) -> float:
    return abs(_cross(pts[0], pts[1], pts[2])) / 2


def _on_open_segment(p: Point, a: Point, b: Point, rel_eps: float = 1e-11) -> bool:
    if p == a or p == b:
        return False
    dx, dy = b[0] - a[0], b[1] - a[1]
    len_sq = dx * dx + dy * dy
    if len_sq == 0:
        return False
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len_sq
    if not (rel_eps < t < 1.0 - rel_eps):
        return False
    length = math.sqrt(len_sq)
    scale = max(length, abs(a[0]), abs(a[1]), abs(b[0]), abs(b[1]), abs(p[0]), abs(p[1]))
    tol = min(1e-3 * length, max(rel_eps * length, 64 * math.ulp(scale)))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy)) <= tol


MESHES = {"square": square}
