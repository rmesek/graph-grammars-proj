"""Base class of all productions: LHS pattern + applicability predicate + transformation.

A match ``m`` maps pattern nodes to host nodes: triangle ``k`` (0, 1, ...) and its bonds
``(k, 1)``, ``(k, 2)``, ``(k, 3)``. On two-triangle slides, bonds 4,5,6 map to ``(0, 1..3)``
and 1,2,3 to ``(1, 1..3)``. Pattern bond numbers are free (any host bond may match bond 1);
for geometry (e.g. ``bisect``) always read the host bond's ``g.nodes[bond]["index"]``.
"""

from abc import ABC, abstractmethod
from collections.abc import Hashable, Iterator, Sequence
from typing import ClassVar, NamedTuple, overload

import networkx as nx
from networkx.algorithms.isomorphism import GraphMatcher

from nvb.graph import BOND, INDICES, Bond, T


class Match(dict[int | Bond, int | Bond]):
    """Mapping from LHS pattern nodes (triangle ``k`` or bond ``(k, i)``) to host nodes."""

    @overload
    def __getitem__(self, key: int, /) -> int: ...
    @overload
    def __getitem__(self, key: Bond, /) -> Bond: ...
    def __getitem__(self, key: int | Bond, /) -> int | Bond:
        return super().__getitem__(key)

    @property
    def triangles(self) -> tuple[int, ...]:
        """Matched host triangle ids in pattern order (0, 1, ...)."""
        return tuple(self[k] for k in sorted(k for k in self if isinstance(k, int)))


class Step(NamedTuple):
    """Record of a single applied production."""

    production: str
    matched: tuple[int, ...]
    created: tuple[int, ...] = ()

    def __str__(self) -> str:
        lhs = ", ".join(f"T{t}" for t in self.matched)
        rhs = ", ".join(f"T{t}" for t in self.created)
        return f"{self.production}({lhs}) -> {rhs}" if rhs else f"{self.production}({lhs})"


def pattern(n: int, links: Sequence[tuple[tuple[int, int], tuple[int, int]]] = ()) -> nx.Graph:
    """LHS graph with ``n`` triangles; ``links`` connect bonds, e.g. ``[((0, 3), (1, 1))]``."""
    p = nx.Graph()
    for k in range(n):
        p.add_node(k, label=T)
        for i in INDICES:
            p.add_node((k, i), label=BOND)
            p.add_edge(k, (k, i))
    p.add_edges_from(links)
    return p


class Production(ABC):
    name: ClassVar[str]
    lhs: ClassVar[nx.Graph]
    _radius: ClassVar[int | None] = None

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        if "lhs" in cls.__dict__:
            cls._radius = (
                nx.diameter(cls.lhs) if len(cls.lhs) and nx.is_connected(cls.lhs) else None
            )

    def predicate(self, g: nx.Graph, m: Match) -> bool:
        """Applicability predicate on attributes of the matched host nodes."""
        return True

    @abstractmethod
    def transform(self, g: nx.Graph, m: Match) -> None:
        """Rewrite ``g`` in place for match ``m`` (LHS -> RHS, keep embedding)."""

    def matches(self, g: nx.Graph, at: Hashable | None = None) -> Iterator[Match]:
        """Yield induced LHS matches satisfying the predicate; ``at`` anchors to that node."""
        if at is not None and at not in g:
            return
        if at is None or self._radius is None:
            host = g
        else:
            host = g.subgraph(nx.single_source_shortest_path_length(g, at, cutoff=self._radius))
        gm = GraphMatcher(host, self.lhs, node_match=lambda h, p: h.get("label") == p["label"])
        for host_to_lhs in gm.subgraph_isomorphisms_iter():
            m = Match((p, h) for h, p in host_to_lhs.items())
            if (at is None or at in host_to_lhs) and self.predicate(g, m):
                yield m

    def apply(self, g: nx.Graph, at: Hashable | None = None) -> bool:
        """Apply to the first match (optionally anchored at node ``at``); ``False`` if none."""
        if (m := next(self.matches(g, at), None)) is None:
            return False
        self.transform(g, m)
        return True

    def apply_step(self, g: nx.Graph, at: Hashable | None = None) -> Step | None:
        """Apply to the first match and return a ``Step`` with matched and newly created ids."""
        if (m := next(self.matches(g, at), None)) is None:
            return None
        next_id = g.graph.get("next_id", 0)
        first_free = next_id
        while first_free in g:
            first_free += 1
        n_before = g.number_of_nodes()
        self.transform(g, m)
        new_next = g.graph.get("next_id", next_id)
        if g.number_of_nodes() == n_before and new_next == next_id:
            created: tuple[int, ...] = ()
        else:
            created = tuple(
                t for t in range(first_free, new_next) if t in g and g.nodes[t].get("label") == T
            )
        return Step(self.name, m.triangles, created)
