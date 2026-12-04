"""Command line interface: ``uv run nvb --help``."""

import re
from pathlib import Path
from typing import Annotated

import networkx as nx
import typer

from nvb import viz
from nvb.mesh import MESHES
from nvb.productions import PRODUCTIONS
from nvb.productions.base import Step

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


def _parse_step(token: str, default_at: int | None) -> tuple[str, int | None]:
    name, sep, anchor = token.partition("@")
    if name not in PRODUCTIONS:
        raise typer.BadParameter(f"unknown production: {name!r}; see `nvb list`")
    if not sep:
        return name, default_at
    try:
        tid = int(anchor)
    except ValueError as exc:
        raise typer.BadParameter(
            f"invalid anchor in {token!r}: expected non-negative integer after '@', e.g. {name}@0"
        ) from exc
    if tid < 0:
        raise typer.BadParameter(
            f"invalid anchor in {token!r}: expected non-negative integer after '@', e.g. {name}@0"
        )
    return name, tid


_STEP_PNG = re.compile(r"^\d+_(?:init|P\d+(?:_T\d+)+)\.png$")


def _prepare_steps_dir(steps_dir: Path) -> None:
    if not steps_dir.is_dir():
        return
    for path in steps_dir.iterdir():
        if path.is_file() and _STEP_PNG.match(path.name):
            path.unlink()


def _save_step_image(
    g: nx.Graph,
    steps_dir: Path,
    index: int,
    width: int,
    step: Step,
    graph: bool | None,
) -> Path:
    tag = "_".join(f"T{t}" for t in step.matched)
    path = steps_dir / f"{index:0{width}d}_{step.production}_{tag}.png"
    return viz.save(g, path, title=f"{index}. {step}", graph=graph)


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
    names: Annotated[
        list[str],
        typer.Argument(help="Productions in order, optionally anchored per step, e.g. P0@0 P1@0."),
    ],
    mesh: MeshOpt = "square",
    n: SizeOpt = 1,
    at: Annotated[
        int | None,
        typer.Option(help="Default anchor triangle id when omitted from a step."),
    ] = None,
    steps_dir: Annotated[
        Path | None,
        typer.Option("--steps-dir", help="Save a PNG after init and every applied step."),
    ] = None,
    out: OutOpt = Path("out/apply.png"),
    graph: GraphOpt = None,
) -> None:
    """Apply productions to an initial mesh and draw the result."""
    parsed = [_parse_step(token, at) for token in names]
    g = _build_mesh(mesh, n)
    width = max(2, len(str(len(parsed))))
    if steps_dir is not None:
        _prepare_steps_dir(steps_dir)
        viz.save(
            g,
            steps_dir / f"{0:0{width}d}_init.png",
            title=f"0. init ({mesh} n={n})",
            graph=graph,
        )
    for idx, (name, step_at) in enumerate(parsed, 1):
        step = PRODUCTIONS[name].apply_step(g, step_at)
        if step is None:
            where = f" (at T{step_at})" if step_at is not None else ""
            typer.echo(f"{name}: no match{where}")
            raise typer.Exit(code=1)
        lhs = ", ".join(f"T{t}" for t in step.matched)
        rhs = f" -> {', '.join(f'T{t}' for t in step.created)}" if step.created else ""
        typer.echo(f"{step.production}: applied ({lhs}{rhs})")
        if steps_dir is not None:
            _save_step_image(g, steps_dir, idx, width, step, graph)
    typer.echo(viz.save(g, out, title=" -> ".join(names), graph=graph))
