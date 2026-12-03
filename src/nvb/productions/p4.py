import networkx as nx

from nvb.graph import add_triangle, bisect, connect, remove_triangle, rewire, vertices
from nvb.productions.base import Match, Production, pattern


class P4(Production):
    """Bisect a triangle whose refinement edge is on the boundary."""

    name = "P4"
    lhs = pattern(1)

    def predicate(self, g: nx.Graph, m: Match) -> bool:
        b1 = g.nodes[m[(0, 1)]]
        return b1["BR"] == 1 and b1["B"] == 1 and b1["RE"] == 1

    def transform(self, g: nx.Graph, m: Match) -> None:
        t, ref_bond = m[0], m[(0, 1)]
        ref = g.nodes[ref_bond]["index"]
        ref_b = g.nodes[ref_bond]["B"]

        children: list[int] = []
        for child in bisect(vertices(g, t), ref):
            parent_outer = (t, child.outer)
            outer = g.nodes[parent_outer]
            c_id = add_triangle(
                g,
                *child.vertices,
                r=0,
                re=(1, 0, 0),
                b=(outer["B"], ref_b, 0),
                br=(outer["BR"], 0, 0),
            )
            rewire(g, parent_outer, (c_id, 1))
            children.append(c_id)

        c0, c1 = children
        connect(g, (c0, 3), (c1, 3))
        remove_triangle(g, t)
