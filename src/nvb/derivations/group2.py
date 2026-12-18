"""Group 2 derivations (``NewestVertex_part2.pdf`` slide 10 & ``GRUPA2_Zadanie2.pdf``)."""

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


def derivation2_mesh() -> nx.Graph:
    """Initial 6-triangle mesh (T0..T5) for Group 2, Task 2 (``docs/GRUPA2_Zadanie2.pdf``).

    Six-sector star around ``O = (0, 0)`` with all triangles at generation ``g = 1``:
    ``T0`` and ``T5`` have boundary refinement edges; ``(T1, T2)`` and ``(T3, T4)`` are
    mutual mates. Running ``refine`` with ``--at 0 --at 7 --at 12`` reproduces all three
    adaptations from the PDF (15 production steps; ``T12`` corresponds to PDF ``T13``
    due to ``graph.bisect()`` sibling order).
    """
    # Coordinates extracted from page 1 of docs/GRUPA2_Zadanie2.pdf, centered at O and
    # normalized to average radius 2.0.
    points: list[Point] = [
        (0.0, 0.0),  # 0: O (center)
        (-1.28, 1.29),  # 1: A (top-left)
        (0.66, 2.08),  # 2: B (top-right)
        (2.08, 0.68),  # 3: D (right)
        (1.89, -1.19),  # 4: E (bottom-right)
        (-0.20, -1.57),  # 5: F (bottom)
        (-1.94, -0.49),  # 6: G (left)
    ]
    # Bond 1 (opposite P1) is the refinement edge (RE) of every triangle:
    # T0 has boundary D-B; T1, T2 share A-O (mates); T3, T4 share F-O (mates);
    # T5 has boundary D-E.
    tris = [
        (0, 3, 2),  # T0: (O, D, B), RE = D-B (boundary)
        (2, 1, 0),  # T1: (B, A, O), RE = A-O
        (6, 1, 0),  # T2: (G, A, O), RE = A-O
        (6, 5, 0),  # T3: (G, F, O), RE = F-O
        (4, 5, 0),  # T4: (E, F, O), RE = F-O
        (0, 3, 4),  # T5: (O, D, E), RE = D-E (boundary)
    ]
    return from_triangles(points, tris, refinement=[1] * len(tris), start_id=0)


MESHES = {
    "group2-d1": lambda _n=1: derivation1_mesh(),
    "group2-d2": lambda _n=1: derivation2_mesh(),
}
