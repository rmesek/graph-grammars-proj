"""RefineTriangle control over productions P0-P4 (slides 11-14, 19, 27-28).

Elements are refined one at a time: ``P0`` marks a single triangle, ``P1`` marks its
refinement edge, ``P2`` propagates along the compatibility chain (tracked on a stack),
and ``P4`` / ``P3`` unwind the stack back to the starting element. Anchoring every
production at the current stack top keeps each step O(1) in the size of the mesh.
"""

from collections.abc import Callable

import networkx as nx

from nvb.graph import Point, T, bonds, distance, neighbour, owner, triangles, vertices
from nvb.productions.p0 import P0, Criterion, contains, everywhere
from nvb.productions.p1 import P1
from nvb.productions.p2 import P2
from nvb.productions.p3 import P3
from nvb.productions.p4 import P4

type StepHook = Callable[[nx.Graph, str], None]

_P1 = P1()
_P2 = P2()
_P3 = P3()
_P4 = P4()


def in_circle(center: Point, radius: float) -> Criterion:
    """Criterion: triangles containing ``center`` or with centroid/vertex within ``radius``."""
    if radius < 0:
        raise ValueError("radius must be >= 0")
    inside = contains(center)

    def criterion(g: nx.Graph, t: int) -> bool:
        pts = vertices(g, t)
        cx = sum(p[0] for p in pts) / 3
        cy = sum(p[1] for p in pts) / 3
        return (
            inside(g, t)
            or distance((cx, cy), center) <= radius
            or any(distance(p, center) <= radius for p in pts)
        )

    return criterion


def refine_triangle(
    g: nx.Graph,
    t: int,
    *,
    criterion: Criterion | None = None,
    on_step: StepHook | None = None,
) -> list[str]:
    """Refine triangle ``t`` via P0, then P1-P4 along its compatibility chain on a stack."""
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
    """Run ``steps`` refinement rounds: mark one element at a time (P0), then P1-P4 on a stack."""
    if steps < 0:
        raise ValueError("steps must be >= 0")
    p0 = P0(criterion)
    applied: list[str] = []
    for _ in range(steps):
        targets = [t for t in triangles(g) if criterion(g, t)]
        for t in targets:
            if t in g:
                applied.extend(_refine_one(g, t, p0, on_step))
    return applied


def _refine_one(g: nx.Graph, t: int, p0: P0, on_step: StepHook | None) -> list[str]:
    if not p0.apply(g, at=t):
        return []
    applied = ["P0"]
    if on_step is not None:
        on_step(g, "P0")

    if not _P1.apply(g, at=t):
        raise ValueError(f"cannot start compatibility chain at T{t}: P1 did not apply")
    applied.append("P1")
    if on_step is not None:
        on_step(g, "P1")

    stack = [t]
    seen = {t}
    while stack:
        cur = stack[-1]
        if _P4.apply(g, at=cur):
            applied.append("P4")
            if on_step is not None:
                on_step(g, "P4")
            stack.pop()
        elif _P3.apply(g, at=cur):
            applied.append("P3")
            if on_step is not None:
                on_step(g, "P3")
            stack.pop()
        else:
            nxt = _re_neighbour(g, cur)
            if nxt is None or nxt in seen or not _P2.apply(g, at=cur):
                raise ValueError(
                    f"cannot complete compatibility chain at T{cur} "
                    "(cycle or invalid mesh; initial mesh must be compatibly divisible)"
                )
            applied.append("P2")
            if on_step is not None:
                on_step(g, "P2")
            stack.append(nxt)
            seen.add(nxt)

    return applied


def _re_neighbour(g: nx.Graph, t: int) -> int | None:
    re_bonds = [b for b in bonds(g, t) if g.nodes[b]["RE"]]
    if len(re_bonds) != 1:
        return None
    other = neighbour(g, re_bonds[0])
    return None if other is None else owner(g, other)
