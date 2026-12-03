"""P2 (slide 22): propagation of refinement - mark the refinement edge of the neighbour.

LHS: two triangles sharing a side, bond 6 of the marked triangle (``(0, 3)``) connected to
bond 3 of the neighbour (``(1, 3)``); bonds 1, 2, 3 of the slide are ``(1, 1..3)``.
Predicate: ``(BR6 == 1) and (BR1 == BR2 == BR3 == 0) and (RE1 == 1)``, i.e. the shared side
is marked but is not the neighbour's refinement edge (that case is P3). RHS: the same graph
with ``BR1 = 1``; no node, edge or coordinate changes, so the embedding stays untouched.
"""

import networkx as nx

from nvb.productions.base import Match, Production, pattern


class P2(Production):
    """Propagate refinement: BR6==1 and BR1..3==0 and RE1==1 -> BR1=1 at the neighbour."""

    name = "P2"
    lhs = pattern(2, [((0, 3), (1, 3))])

    def predicate(self, g: nx.Graph, m: Match) -> bool:
        def br(b: tuple[int, int]) -> int:
            return g.nodes[m[b]]["BR"]

        return (
            br((0, 3)) == 1
            and br((1, 1)) == br((1, 2)) == br((1, 3)) == 0
            and g.nodes[m[(1, 1)]]["RE"] == 1
        )

    def transform(self, g: nx.Graph, m: Match) -> None:
        g.nodes[m[(1, 1)]]["BR"] = 1
