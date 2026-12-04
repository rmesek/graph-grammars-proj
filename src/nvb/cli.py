"""Command line interface: ``uv run nvb --help``."""

import math
from collections import Counter
from pathlib import Path
from typing import Annotated

import networkx as nx
import typer

from nvb import graph as cg
from nvb import refine as nvb_refine
from nvb import viz
from nvb.mesh import MESHES, check_compatibly_divisible
from nvb.productions import PRODUCTIONS
from nvb.productions.p0 import contains, everywhere

app = typer.Typer(no_args_is_help=True, help="Newest Vertex Bisection as a cp-graph grammar.")

MeshOpt = Annotated[str, typer.Option(help=f"Initial mesh: {', '.join(MESHES)}.")]
SizeOpt = Annotated[int, typer.Option("-n", min=1, help="Mesh size (cells per side).")]
OutOpt = Annotated[Path, typer.Option("--out", "-o", help="Output PNG.")]
GraphOpt = Annotated[
    bool | None,
    typer.Option(
        "--graph/--no-graph",
        help=f"Draw the cp-graph (default: up to {viz.GRAPH_LIMIT} triangles).",
    ),
]


def _build_mesh(name: str, n: int) -> nx.Graph:
    if name not in MESHES:
        raise typer.BadParameter(f"unknown mesh: {name!r}; expected one of {', '.join(MESHES)}")
    return MESHES[name](n)


@app.command("list")
def list_productions() -> None:
    """List registered productions."""
    for name, p in PRODUCTIONS.items():
        typer.echo(f"{name}: {(type(p).__doc__ or '').strip()}")


@app.command()
def draw(
    mesh: MeshOpt = "square",
    n: SizeOpt = 1,
    out: OutOpt = Path("out/mesh.png"),
    graph: GraphOpt = None,
) -> None:
    """Draw an initial mesh with its cp-graph."""
    typer.echo(viz.save(_build_mesh(mesh, n), out, title=f"{mesh} n={n}", graph=graph))


@app.command()
def apply(
    names: Annotated[list[str], typer.Argument(help="Productions to apply in order, e.g. P0 P1.")],
    mesh: MeshOpt = "square",
    n: SizeOpt = 1,
    at: Annotated[int | None, typer.Option(help="Anchor triangle id.")] = None,
    out: OutOpt = Path("out/apply.png"),
    graph: GraphOpt = None,
) -> None:
    """Apply productions to an initial mesh and draw the result."""
    if unknown := [x for x in names if x not in PRODUCTIONS]:
        raise typer.BadParameter(f"unknown productions: {unknown}; see `nvb list`")
    g = _build_mesh(mesh, n)
    for name in names:
        typer.echo(f"{name}: {'applied' if PRODUCTIONS[name].apply(g, at) else 'no match'}")
    typer.echo(viz.save(g, out, title=" -> ".join(names), graph=graph))


@app.command()
def refine(
    mesh: MeshOpt = "square",
    n: SizeOpt = 1,
    steps: Annotated[int, typer.Option("-s", "--steps", min=1, help="Refinement rounds.")] = 1,
    point: Annotated[
        tuple[float, float] | None,
        typer.Option("--point", "-p", help="Refine triangles containing point (x, y)."),
    ] = None,
    circle: Annotated[
        tuple[float, float, float] | None,
        typer.Option("--circle", "-c", help="Refine triangles overlapping circle (x, y, radius)."),
    ] = None,
    at: Annotated[int | None, typer.Option(help="Refine a single triangle id.")] = None,
    out: OutOpt = Path("out/refine.png"),
    graph: GraphOpt = None,
) -> None:
    """Refine a mesh with P0-P4 (RefineTriangle) and draw the result."""
    chosen = sum(opt is not None for opt in (point, circle, at))
    if chosen > 1:
        raise typer.BadParameter("choose at most one of --point, --circle, --at")
    if at is not None and steps != 1:
        raise typer.BadParameter("--at only applies to a single step (--steps 1)")
    if circle is not None and (not math.isfinite(circle[2]) or circle[2] < 0):
        raise typer.BadParameter("circle radius must be finite and >= 0")

    g = _build_mesh(mesh, n)
    try:
        check_compatibly_divisible(g)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    before = len(cg.triangles(g))

    if at is not None:
        if at not in g or g.nodes[at].get("label") != cg.T:
            raise typer.BadParameter(f"unknown triangle id: {at}")
        applied = nvb_refine.refine_triangle(g, at)
        title = f"{mesh} n={n}, refine T{at}"
    elif point is not None:
        applied = nvb_refine.refine(g, contains(point), steps=steps)
        title = f"{mesh} n={n}, point={point}, steps={steps}"
    elif circle is not None:
        cx, cy, r = circle
        applied = nvb_refine.refine(g, nvb_refine.in_circle((cx, cy), r), steps=steps)
        title = f"{mesh} n={n}, circle=({cx}, {cy}, r={r}), steps={steps}"
    else:
        applied = nvb_refine.refine(g, everywhere, steps=steps)
        title = f"{mesh} n={n}, uniform, steps={steps}"

    counts = Counter(applied)
    summary = ", ".join(
        f"{name}={counts[name]}" for name in ("P0", "P1", "P2", "P3", "P4") if counts[name]
    )
    after = len(cg.triangles(g))
    typer.echo(f"triangles: {before} -> {after} ({summary or 'no changes'})")
    typer.echo(viz.save(g, out, title=title, graph=graph))
