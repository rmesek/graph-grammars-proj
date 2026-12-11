"""Command line interface: ``uv run nvb --help``."""

import math
import re
from collections import Counter
from pathlib import Path
from typing import Annotated

import networkx as nx
import typer

from nvb import graph as cg
from nvb import refine as nvb_refine
from nvb import viz
from nvb.derivations import MeshBuilder, load_meshes
from nvb.mesh import MESHES as _BASE_MESHES
from nvb.mesh import is_compatible
from nvb.productions import PRODUCTIONS
from nvb.productions.base import Step
from nvb.productions.p0 import contains, everywhere


def _load_all_meshes() -> dict[str, MeshBuilder]:
    meshes: dict[str, MeshBuilder] = dict(_BASE_MESHES)
    for name, builder in load_meshes().items():
        if name in meshes:
            raise ValueError(f"derivation mesh collides with built-in mesh: {name!r}")
        meshes[name] = builder
    return meshes


MESHES = _load_all_meshes()

app = typer.Typer(no_args_is_help=True, help="Newest Vertex Bisection as a cp-graph grammar.")

MeshOpt = Annotated[str, typer.Option(help=f"Initial mesh: {', '.join(MESHES)}.")]
SizeOpt = Annotated[int, typer.Option("-n", min=1, help="Mesh size (cells per side).")]
StepsDirOpt = Annotated[
    Path | None,
    typer.Option("--steps-dir", help="Save a PNG after init and every applied step."),
]
OutOpt = Annotated[Path, typer.Option("--out", "-o", help="Output PNG.")]
GraphOpt = Annotated[
    bool | None,
    typer.Option(
        "--graph/--no-graph",
        help=f"Draw the cp-graph (default: up to {viz.GRAPH_LIMIT} triangles).",
    ),
]


def _mesh_label(name: str, n: int) -> str:
    return f"{name} n={n}" if name in _BASE_MESHES else name


def _build_mesh(name: str, n: int) -> nx.Graph:
    if name not in MESHES:
        raise typer.BadParameter(f"unknown mesh: {name!r}; expected one of {', '.join(MESHES)}")
    return MESHES[name](n)


def _validate_paths(out: Path, steps_dir: Path | None) -> None:
    if out.exists() and out.is_dir():
        raise typer.BadParameter(f"output path is a directory: {out}")
    if steps_dir is not None and steps_dir.exists() and not steps_dir.is_dir():
        raise typer.BadParameter(f"steps-dir is not a directory: {steps_dir}")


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
    _validate_paths(out, None)
    typer.echo(viz.save(_build_mesh(mesh, n), out, title=_mesh_label(mesh, n), graph=graph))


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
        typer.Option(min=0, help="Default anchor triangle id when omitted from a step."),
    ] = None,
    steps_dir: StepsDirOpt = None,
    out: OutOpt = Path("out/apply.png"),
    graph: GraphOpt = None,
) -> None:
    """Apply productions to an initial mesh and draw the result."""
    _validate_paths(out, steps_dir)
    parsed = [_parse_step(token, at) for token in names]
    g = _build_mesh(mesh, n)
    label = _mesh_label(mesh, n)
    width = max(2, len(str(len(parsed))))
    if steps_dir is not None:
        _prepare_steps_dir(steps_dir)
        viz.save(
            g,
            steps_dir / f"{0:0{width}d}_init.png",
            title=f"0. init ({label})",
            graph=graph,
        )
    for idx, (name, step_at) in enumerate(parsed, 1):
        step = PRODUCTIONS[name].apply_step(g, step_at)
        if step is None:
            where = f" (at T{step_at})" if step_at is not None else ""
            typer.echo(f"{name}: no match{where}", err=True)
            raise typer.Exit(code=1)
        lhs = ", ".join(f"T{t}" for t in step.matched)
        rhs = f" -> {', '.join(f'T{t}' for t in step.created)}" if step.created else ""
        typer.echo(f"{step.production}: applied ({lhs}{rhs})")
        if steps_dir is not None:
            _save_step_image(g, steps_dir, idx, width, step, graph)
    title = (
        " -> ".join(names)
        if len(names) <= 6
        else f"{names[0]} -> ... -> {names[-1]} ({len(names)} steps)"
    )
    typer.echo(viz.save(g, out, title=title, graph=graph))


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
    at: Annotated[
        list[int] | None,
        typer.Option(help="Refine triangle id(s) in order (repeatable)."),
    ] = None,
    steps_dir: StepsDirOpt = None,
    out: OutOpt = Path("out/refine.png"),
    graph: GraphOpt = None,
) -> None:
    """Refine a mesh with P0-P4 (RefineTriangle) and draw the result."""
    _validate_paths(out, steps_dir)
    chosen = sum(opt is not None for opt in (point, circle, at))
    if chosen > 1:
        raise typer.BadParameter("choose at most one of --point, --circle, --at")
    if at is not None and steps != 1:
        raise typer.BadParameter("--at only applies to a single step (--steps 1)")
    if at is not None and any(tid < 0 for tid in at):
        raise typer.BadParameter("triangle id must be >= 0")
    if point is not None and not all(math.isfinite(v) for v in point):
        raise typer.BadParameter("point coordinates must be finite")
    if circle is not None and (not all(math.isfinite(v) for v in circle) or circle[2] < 0):
        raise typer.BadParameter("circle center and radius must be finite, with radius >= 0")

    g = _build_mesh(mesh, n)
    if not is_compatible(g):
        raise typer.BadParameter("initial mesh is not compatible")
    if at and (at[0] not in g or g.nodes[at[0]].get("label") != cg.T):
        raise typer.BadParameter(f"unknown triangle id: {at[0]}")
    before = len(cg.triangles(g))
    label = _mesh_label(mesh, n)

    init_snap = g.copy() if steps_dir is not None else None
    steps_dir_ready = False
    step_idx = 0

    def ensure_init_image() -> None:
        nonlocal steps_dir_ready
        if steps_dir is None or steps_dir_ready or init_snap is None:
            return
        _prepare_steps_dir(steps_dir)
        viz.save(init_snap, steps_dir / "00_init.png", title=f"0. init ({label})", graph=graph)
        steps_dir_ready = True

    on_step: nvb_refine.StepHook | None = None
    if steps_dir is not None or at:

        def record(cur_g: nx.Graph, step: Step) -> None:
            nonlocal step_idx
            if steps_dir is not None:
                ensure_init_image()
            step_idx += 1
            typer.echo(f"{step_idx}. {step}")
            if steps_dir is not None:
                _save_step_image(cur_g, steps_dir, step_idx, 2, step, graph)

        on_step = record

    try:
        if at:
            applied: list[str] = []
            for tid in at:
                applied.extend(nvb_refine.refine_triangle(g, tid, on_step=on_step))
            ids = ", ".join(f"T{tid}" for tid in at)
            title = f"{label}, refine {ids}"
        elif point is not None:
            applied = nvb_refine.refine(g, contains(point), steps=steps, on_step=on_step)
            title = f"{label}, point={point}, steps={steps}"
        elif circle is not None:
            cx, cy, r = circle
            applied = nvb_refine.refine(
                g, nvb_refine.in_circle((cx, cy), r), steps=steps, on_step=on_step
            )
            title = f"{label}, circle=({cx}, {cy}, r={r}), steps={steps}"
        else:
            applied = nvb_refine.refine(g, everywhere, steps=steps, on_step=on_step)
            title = f"{label}, uniform, steps={steps}"
    except ValueError as exc:
        typer.echo(str(exc), err=True)
        raise typer.Exit(1) from exc

    if steps_dir is not None:
        ensure_init_image()

    counts = Counter(applied)
    summary = ", ".join(
        f"{name}={counts[name]}" for name in ("P0", "P1", "P2", "P3", "P4") if counts[name]
    )
    after = len(cg.triangles(g))
    typer.echo(f"triangles: {before} -> {after} ({summary or 'no changes'})")
    typer.echo(viz.save(g, out, title=title, graph=graph))
