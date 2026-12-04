"""RefineTriangle control over productions P0-P4 (slides 11-14, 19, 27-28).

Elements are refined one at a time: ``P0`` marks a single triangle, ``P1`` marks its
refinement edge, ``P2`` propagates along the compatibility chain (tracked on a stack),
and ``P4`` / ``P3`` unwind the stack back to the starting element. Anchoring every
production at the current stack top keeps each step O(1) in the size of the mesh.
"""

import math
from collections.abc import Callable

import networkx as nx

from nvb.graph import Bond, Point, T, bonds, distance, neighbour, owner, triangles, vertices
from nvb.productions.base import Production, Step
from nvb.productions.p0 import P0, Criterion, contains, everywhere
from nvb.productions.p1 import P1
from nvb.productions.p2 import P2
from nvb.productions.p3 import P3
from nvb.productions.p4 import P4

type StepHook = Callable[[nx.Graph, Step], None]

_P1 = P1()
_P2 = P2()
_P3 = P3()
_P4 = P4()


def in_circle(center: Point, radius: float) -> Criterion:
    """Criterion: triangles intersecting the closed disk of ``radius`` around ``center``."""
    if not math.isfinite(radius) or radius < 0:
        raise ValueError("radius must be finite and >= 0")
    inside = contains(center)

    def criterion(g: nx.Graph, t: int) -> bool:
        a, b, c = vertices(g, t)
        return (
            inside(g, t)
            or _dist_to_segment(center, a, b) <= radius
            or _dist_to_segment(center, b, c) <= radius
            or _dist_to_segment(center, c, a) <= radius
        )

    return criterion


def refine_triangle(
    g: nx.Graph,
    t: int,
    *,
    criterion: Criterion | None = None,
    on_step: StepHook | None = None,
) -> list[str]:
    """Refine triangle ``t`` via P0, then P1-P4 along its compatibility chain on a stack.

    Expects a clean conforming graph (``R=0``, ``BR=0``). On error before bisection, any
    marks added during the call are rolled back.
    """
    if t not in g or g.nodes[t].get("label") != T:
        raise ValueError(f"unknown triangle id: {t}")
    p0 = P0() if criterion is None else P0(criterion)
    return _refine_one(g, t, p0, on_step)


def refine(
    g: nx.Graph,
    criterion: Criterion = everywhere,
    *,
    steps: int = 1,
    on_step: StepHook | None = None,
) -> list[str]:
    """Run ``steps`` refinement rounds: mark one element at a time (P0), then P1-P4 on a stack.

    Expects a clean conforming graph (``R=0``, ``BR=0``).
    """
    if steps < 0:
        raise ValueError("steps must be >= 0")
    p0 = P0(criterion)
    applied: list[str] = []
    for _ in range(steps):
        targets = [t for t in triangles(g) if criterion(g, t)]
        if not targets:
            break
        for t in targets:
            if t in g:
                applied.extend(_refine_one(g, t, p0, on_step))
    return applied


def _apply(prod: Production, g: nx.Graph, at: int, on_step: StepHook | None) -> bool:
    if on_step is None:
        return prod.apply(g, at=at)
    if (step := prod.apply_step(g, at=at)) is None:
        return False
    on_step(g, step)
    return True


def _refine_one(g: nx.Graph, t: int, p0: P0, on_step: StepHook | None) -> list[str]:
    if not _apply(p0, g, t, on_step):
        return []
    applied = ["P0"]
    marked_bonds: list[Bond] = []

    if not _apply(_P1, g, t, on_step):
        _rollback(g, t, marked_bonds)
        raise ValueError(f"cannot start compatibility chain at T{t}: P1 did not apply")
    if (re := _re_bond(g, t)) is not None:
        marked_bonds.append(re)
    applied.append("P1")

    stack = [t]
    seen = {t}
    while stack:
        cur = stack[-1]
        if _apply(_P4, g, cur, on_step):
            applied.append("P4")
            stack.pop()
        elif _apply(_P3, g, cur, on_step):
            applied.append("P3")
            stack.pop()
        else:
            nxt = _re_neighbour(g, cur)
            if nxt is None or nxt in seen or not _apply(_P2, g, cur, on_step):
                _rollback(g, t, marked_bonds)
                reason = (
                    "refinement-edge cycle (initial mesh must be compatibly divisible)"
                    if nxt in seen
                    else "pre-existing BR=1 mark or invalid mesh state"
                )
                raise ValueError(f"cannot complete compatibility chain at T{cur}: {reason}")
            if (nxt_re := _re_bond(g, nxt)) is not None:
                marked_bonds.append(nxt_re)
            applied.append("P2")
            stack.append(nxt)
            seen.add(nxt)

    return applied


def _rollback(g: nx.Graph, t: int, marked_bonds: list[Bond]) -> None:
    if t in g:
        g.nodes[t]["R"] = 0
    for b in marked_bonds:
        if b in g:
            g.nodes[b]["BR"] = 0


def _re_bond(g: nx.Graph, t: int) -> Bond | None:
    re_bonds = [b for b in bonds(g, t) if g.nodes[b]["RE"] == 1]
    return re_bonds[0] if len(re_bonds) == 1 else None


def _re_neighbour(g: nx.Graph, t: int) -> int | None:
    re = _re_bond(g, t)
    if re is None:
        return None
    other = neighbour(g, re)
    return None if other is None else owner(g, other)


def _dist_to_segment(p: Point, a: Point, b: Point) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    len_sq = dx * dx + dy * dy
    if len_sq == 0:
        return distance(p, a)
    t = max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len_sq))
    return math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy))
