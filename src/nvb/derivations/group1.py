"""Group 1 derivations from ``docs/NewestVertex_part2.pdf`` (slide 9) and ``GRUPA1_Zadanie2.pdf``.

Derivation 1: ``uv run nvb refine --mesh group1-d1 --at 5 --steps-dir out/group1-d1``.
Derivation 2: ``uv run nvb refine --mesh group1-d2 --at 0 --at 9 --at 16 --steps-dir out/d2``.
"""

import networkx as nx

from nvb.graph import Point, midpoint
from nvb.mesh import from_triangles


def derivation1_mesh() -> nx.Graph:
    """Initial 6-triangle mesh (T2..T7) for Group 1, Derivation 1 (part 2, slide 9).

    Four sectors around ``C``; the two upper ones are already bisected into ``T4..T7`` along
    ``top-C``. Every triangle lists its peak first, so bond 1 is the refinement edge, and the
    remaining order makes ``bisect()`` number the children ``T8..T15`` as on the slide.
    """
    # Coordinates traced from the slide 9 drawing, with C moved to the origin.
    center: Point = (0.0, 0.0)
    left: Point = (-3.2, 0.13)
    right: Point = (2.8, 0.13)
    top: Point = (-0.2, 1.65)
    bottom: Point = (-0.2, -1.68)
    mid = midpoint(top, center)
    points = [center, left, right, top, bottom, mid]
    c, lt, r, t, b, m = range(len(points))
    tris = [
        (lt, b, c),  # T2: RE = bottom-C (mate T3)
        (r, b, c),  # T3: RE = bottom-C (mate T2)
        (m, r, t),  # T4: RE = right-top (boundary)
        (m, r, c),  # T5: RE = right-C (facing T3)
        (m, lt, t),  # T6: RE = left-top (boundary)
        (m, lt, c),  # T7: RE = left-C (facing T2)
    ]
    return from_triangles(points, tris, refinement=[1] * len(tris), start_id=2)


def derivation2_mesh() -> nx.Graph:
    """Initial 8-triangle fan (T0..T7) around ``O`` for Group 1, Derivation 2 (Zadanie 2).

    Mates share their refinement edge: T0-T1, T2-T3, T4-T5, T6-T7. Every triangle lists its
    peak first, so bond 1 is the refinement edge.
    """
    # Coordinates traced from the first page of GRUPA1_Zadanie2.pdf, with O at the origin.
    points: list[Point] = [
        (0.0, 0.0),  # O: centre
        (2.67, 0.42),  # C
        (1.85, 2.25),  # B
        (-0.62, 2.9),  # A
        (-2.64, 1.76),  # H
        (-3.89, 0.0),  # G
        (-2.42, -1.68),  # F
        (-0.09, -2.23),  # E
        (2.38, -1.58),  # D
    ]
    o, c, b, a, h, g, f, e, d = range(len(points))
    tris = [
        (c, b, o),  # T0: RE = B-O (mate T1)
        (a, b, o),  # T1
        (a, h, o),  # T2: RE = H-O (mate T3)
        (g, h, o),  # T3
        (g, f, o),  # T4: RE = F-O (mate T5)
        (e, f, o),  # T5
        (e, d, o),  # T6: RE = D-O (mate T7)
        (c, d, o),  # T7
    ]
    return from_triangles(points, tris, refinement=[1] * len(tris))


MESHES = {
    "group1-d1": lambda _n=1: derivation1_mesh(),
    "group1-d2": lambda _n=1: derivation2_mesh(),
}
