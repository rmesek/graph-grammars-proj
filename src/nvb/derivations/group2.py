"""Group 2 derivations from ``docs/NewestVertex_part2.pdf`` (slide 10)."""

import networkx as nx

from nvb.graph import Point
from nvb.mesh import from_triangles


def derivation1_mesh() -> nx.Graph:
    """Initial 7-triangle mesh (T1..T7) for Group 2, Derivation 1 (part 2, slide 10).

    Six-sector star around ``O = (0, 0)`` with the upper-right sector already bisected
    into ``T6`` and ``T7`` along its boundary edge. Vertex order puts bond 1 on each
    triangle's refinement edge so ``bisect()`` reproduces ``T8..T15`` from slide 10.
    """
    # Coordinates traced from the slide 10 drawing (irregular star, D far to the right).
    points: list[Point] = [
        (0.0, 0.0),  # 0: O (center)
        (-1.6, 1.7),  # 1: A (top-left)
        (1.2, 1.6),  # 2: B (top-right)
        (2.2, 0.95),  # 3: C (midpoint of B-D)
        (3.2, 0.3),  # 4: D (right)
        (1.7, -1.4),  # 5: E (bottom-right)
        (-0.9, -2.0),  # 6: F (bottom)
        (-2.2, -0.2),  # 7: G (left)
    ]
    # Bond 1 (opposite P1) is the refinement edge (RE) of every triangle:
    # T1, T2 share O-A (mates); T3, T4 share O-F (mates);
    # T5 has boundary E-D; T6 has O-D (facing T5); T7 has O-B (facing T1).
    tris = [
        (2, 1, 0),  # T1: (B, A, O), RE = A-O
        (7, 1, 0),  # T2: (G, A, O), RE = A-O
        (7, 6, 0),  # T3: (G, F, O), RE = F-O
        (5, 6, 0),  # T4: (E, F, O), RE = F-O
        (0, 5, 4),  # T5: (O, E, D), RE = E-D (boundary)
        (3, 4, 0),  # T6: (C, D, O), RE = D-O
        (3, 2, 0),  # T7: (C, B, O), RE = B-O
    ]
    return from_triangles(points, tris, refinement=[1] * len(tris), start_id=1)


MESHES = {
    "group2-d1": lambda _n=1: derivation1_mesh(),
}
