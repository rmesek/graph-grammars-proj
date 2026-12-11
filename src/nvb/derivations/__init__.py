"""Per-group derivation meshes and helpers.

Every module in this package may export ``MESHES: dict[str, MeshBuilder]``; ``load_meshes()``
discovers them automatically so parallel group branches never edit shared source files.
"""

import importlib
import pkgutil
from collections.abc import Callable

import networkx as nx

type MeshBuilder = Callable[[int], nx.Graph]


def load_meshes() -> dict[str, MeshBuilder]:
    meshes: dict[str, MeshBuilder] = {}
    for mod in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
        loaded = importlib.import_module(f"{__name__}.{mod.name}")
        meshes.update(getattr(loaded, "MESHES", {}))
    return meshes
