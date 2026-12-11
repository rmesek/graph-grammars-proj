import pytest
from matplotlib.figure import Figure
from typer.testing import CliRunner

from nvb import graph as cg
from nvb import mesh, viz
from nvb.cli import app


def test_save_writes_png(square, tmp_path):
    path = viz.save(square, tmp_path / "g.png")
    assert path.read_bytes().startswith(b"\x89PNG")


@pytest.mark.parametrize(("n", "graph"), [(2, True), (5, False)])
def test_cp_graph_drawn_only_for_small_meshes_by_default(n, graph):
    g = mesh.square(n)  # 16 and 100 triangles
    ax = viz.draw(g, Figure().subplots())
    sides = 3 * len(cg.triangles(g))
    assert len(ax.lines) == sides + (g.number_of_edges() if graph else 0)
    assert len(ax.texts) == (len(cg.triangles(g)) if graph else 0)  # T labels
    assert len(ax.patches) == len(cg.triangles(g))  # attributes are always drawn


def test_graph_flag_overrides_default():
    g = mesh.square(5)
    assert len(viz.draw(g, Figure().subplots(), graph=True).texts) == len(cg.triangles(g))
    assert not viz.draw(mesh.square(1), Figure().subplots(), graph=False).texts


def test_cli_draw(tmp_path):
    out = tmp_path / "mesh.png"
    result = CliRunner().invoke(app, ["draw", "-n", "8", "--no-graph", "-o", str(out)])
    assert result.exit_code == 0, result.output
    assert out.exists()


def test_cli_apply_rejects_unknown_production(tmp_path):
    result = CliRunner().invoke(app, ["apply", "NOPE", "-o", str(tmp_path / "x.png")])
    assert result.exit_code != 0


def legend_rows(ax) -> list[str]:
    return [t.get_text() for t in ax.get_legend().get_texts() if t.get_text()]


def test_legend_groups_graph_element_and_edge():
    rows = legend_rows(viz.draw(mesh.square(1), Figure().subplots()))
    assert rows[:3] == ["$\\bf{Graph\\ structure}$", "(node T or bond)", "(id of node T)"]
    assert "R==1 (element to refine)" in rows
    assert "RE==1 and B==1 (refinement and boundary edge)" in rows
    assert rows[-1] == "BR==1 (edge to be broken)"


def test_legend_without_cp_graph_drops_graph_group():
    rows = legend_rows(viz.draw(mesh.square(1), Figure().subplots(), graph=False))
    assert rows[0] == "$\\bf{Element\\ (node\\ T)}$"
    assert not any("node T or bond" in r or "id of node T" in r for r in rows)
    assert len(rows) == 9  # Element: header + 2, Edge: header + 5


def test_triangle_id_sits_towards_the_peak():
    g = mesh.square(1)  # T0: P3 = (0.5, 0.5) is the peak (RE is the bottom side)
    (label,) = [t for t in viz.draw(g, Figure().subplots()).texts if t.get_text() == "T0"]
    x, y = label.get_position()
    assert x == pytest.approx(0.5) and y > 1 / 6  # above the centroid (0.5, 1/6)


def test_draw_handles_empty_graph_and_malformed_test_graphs(square):
    viz.draw(cg.nx.Graph(), Figure().subplots())

    # Detached bond still holding a bond-bond edge and out-of-range R must not crash draw().
    square.remove_edge(0, (0, 1))
    square.nodes[1]["R"] = 99
    ax = viz.draw(square, Figure().subplots())
    assert len(ax.patches) == 4


def test_cli_list_and_invalid_mesh_options(tmp_path):
    res = CliRunner().invoke(app, ["list"])
    assert res.exit_code == 0, res.output
    for name in ("P0", "P1", "P2", "P3", "P4"):
        assert name in res.output

    for args in (
        ["draw", "-n", "0"],
        ["draw", "--mesh", "unknown"],
        ["apply", "P0", "--mesh", "unknown"],
    ):
        err = CliRunner().invoke(app, [*args, "-o", str(tmp_path / "x.png")])
        assert err.exit_code != 0


def test_cli_manual_derivation_with_per_step_anchors_and_steps_dir(tmp_path):
    """Full P0-P4 derivation on square(1): P4 on T0, then P2->P4->P3 from child T4."""
    steps_dir = tmp_path / "steps"
    out = tmp_path / "final.png"
    res = CliRunner().invoke(
        app,
        [
            "apply",
            "P0@0",
            "P1@0",
            "P4@0",
            "P0@4",
            "P1@4",
            "P2@4",
            "P4@3",
            "P3@4",
            "-n",
            "1",
            "--steps-dir",
            str(steps_dir),
            "-o",
            str(out),
        ],
    )
    assert res.exit_code == 0, res.output
    assert "P4: applied (T0 -> T4, T5)" in res.output
    assert "P2: applied (T4, T3)" in res.output
    assert "P3: applied (T4, T7 -> T8, T9, T10, T11)" in res.output
    assert out.exists()

    pngs = sorted(p.name for p in steps_dir.glob("*.png"))
    assert pngs == [
        "00_init.png",
        "01_P0_T0.png",
        "02_P1_T0.png",
        "03_P4_T0.png",
        "04_P0_T4.png",
        "05_P1_T4.png",
        "06_P2_T4_T3.png",
        "07_P4_T3.png",
        "08_P3_T4_T7.png",
    ]


def test_cli_apply_stops_with_nonzero_exit_on_no_match(tmp_path):
    out = tmp_path / "fail.png"
    # After P4@0 removes T0, a second P0@0 fails; command must stop and exit 1.
    res = CliRunner().invoke(
        app,
        ["apply", "P0@0", "P1@0", "P4@0", "P0@0", "P1@4", "-n", "1", "-o", str(out)],
    )
    assert res.exit_code == 1
    assert "P0: no match (at T0)" in res.output
    assert res.output.count("P1: applied") == 1
    assert not out.exists()


def test_cli_validates_step_anchors(tmp_path):
    runner = CliRunner()
    for token in ("P0@abc", "P0@-1", "P0@"):
        err = runner.invoke(app, ["apply", token, "-o", str(tmp_path / "x.png")])
        assert err.exit_code != 0, f"expected failure for {token}: {err.output}"


def test_cli_steps_dir_clears_stale_step_pngs_only(tmp_path):
    runner = CliRunner()
    steps_dir = tmp_path / "steps"
    out = tmp_path / "out.png"

    first = runner.invoke(
        app,
        ["apply", "P0@0", "P1@0", "P4@0", "-n", "1", "--steps-dir", str(steps_dir), "-o", str(out)],
    )
    assert first.exit_code == 0, first.output
    unrelated = steps_dir / "keep.png"
    unrelated.write_bytes(b"keep")

    second = runner.invoke(
        app, ["apply", "P0@1", "-n", "1", "--steps-dir", str(steps_dir), "-o", str(out)]
    )
    assert second.exit_code == 0, second.output
    assert sorted(p.name for p in steps_dir.iterdir()) == [
        "00_init.png",
        "01_P0_T1.png",
        "keep.png",
    ]


def test_cli_rejects_invalid_output_and_steps_dir_paths(tmp_path):
    runner = CliRunner()
    regular_file = tmp_path / "file.txt"
    regular_file.write_text("x")

    err_dir = runner.invoke(app, ["draw", "-o", str(tmp_path)])
    assert err_dir.exit_code != 0
    assert "directory" in err_dir.output

    err_steps = runner.invoke(
        app,
        ["refine", "--at", "0", "--steps-dir", str(regular_file), "-o", str(tmp_path / "x.png")],
    )
    assert err_steps.exit_code != 0
    assert "directory" in err_steps.output


def test_viz_scales_labels_and_markers_for_small_deeply_refined_triangles():
    from nvb.refine import refine_triangle

    g = mesh.square(1)
    refine_triangle(g, 0)
    refine_triangle(g, 4)
    refine_triangle(g, 8)
    ax = viz.draw(g, Figure().subplots())
    sizes = [float(t.get_fontsize()) for t in ax.texts]
    assert len(sizes) == len(cg.triangles(g))
    assert min(sizes) < max(sizes) <= 7.0


def test_derivations_reject_duplicate_mesh_name(monkeypatch):
    from types import SimpleNamespace

    from nvb import derivations

    mod_a = SimpleNamespace(MESHES={"dup": lambda _n=1: mesh.square(1)})
    mod_b = SimpleNamespace(MESHES={"dup": lambda _n=1: mesh.square(1)})
    fake_mods = [SimpleNamespace(name="a"), SimpleNamespace(name="b")]
    monkeypatch.setattr(derivations.pkgutil, "iter_modules", lambda _p: fake_mods)
    monkeypatch.setattr(
        derivations.importlib,
        "import_module",
        lambda name: mod_a if name.endswith(".a") else mod_b,
    )
    with pytest.raises(ValueError, match="duplicate derivation mesh name"):
        derivations.load_meshes()
