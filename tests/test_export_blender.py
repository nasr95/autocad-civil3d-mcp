"""``drawing_export_blender``: the plan as scene data, and Blender building it.

The data is checked on DXF drawings made here. The Blender route runs on a fake executable (a
Python script that writes the files Blender would); the last test uses the installed Blender,
when there is one.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import pytest_asyncio
from fastmcp import Client

import server
from engineering.blender import run
from engineering.blender.scene import (
    Ground,
    build_scene,
    classify,
    grid_from_levels,
    sample_points,
    set_ground,
)
from engineering.errors import InvalidArgsError
from engineering.understand.snapshot import take_snapshot

SQUARE = [(0, 0), (10, 0), (10, 10), (0, 10)]


def _box(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


async def _draw(backend, items, unit: int | None = 6):
    """``items``: (layer, points) closed polylines, or (layer, (x, y), radius) circles."""
    await backend.drawing_new()
    if unit is not None:
        await backend.system_set_variable("INSUNITS", unit)
    for layer in {item[0] for item in items}:
        await backend.layer_create(layer)
    for layer, *shape in items:
        if len(shape) == 1:
            await backend.entity_create_polyline(shape[0], closed=True, layer=layer)
        else:
            await backend.entity_create_circle(*shape[0], shape[1], layer=layer)


async def _scene(backend, items, unit: int | None = 6, **kwargs) -> dict:
    await _draw(backend, items, unit)
    return build_scene(await take_snapshot(backend), **kwargs)


# ── the class of a layer ─────────────────────────────────────────────────────


@pytest.mark.parametrize(
    ("layer", "kind"),
    [
        ("A-BLDG", "building"),
        ("المباني", None),
        ("مباني", "building"),
        ("ROAD-ASPHALT", "road"),
        ("C-WALK", "paving"),
        ("شوارع", "road"),
        ("L-LAKE", "water"),
        ("PLOTS", "plot"),
        ("L-TREE", "tree"),
        ("PARK", "green"),
        ("L-VILLA", "maybe_building"),
        ("ROAD-CL", None),
        ("PLOT-TEXT", None),
        ("A-ANNO-DIMS", None),
        ("0", None),
    ],
)
def test_a_layer_name_gives_its_class(layer, kind):
    assert classify(layer) == kind


@pytest.mark.asyncio
async def test_land_use_words_are_buildings_only_when_no_layer_says_building(backend):
    alone = await _scene(backend, [("L-VILLA", SQUARE)])
    assert alone["layers"] == {"L-VILLA": "building"} and alone["guessed"] is True

    both = await _scene(backend, [("L-VILLA", _box(0, 0, 40, 40)), ("L-BLDG", SQUARE)])
    assert both["layers"] == {"L-BLDG": "building"}
    (row,) = both["omitted"]
    assert row["layer"] == "L-VILLA" and "name it in layers" in row["reason"]


# ── shapes ───────────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_shapes_are_metres_around_a_local_origin(backend):
    scene = await _scene(backend, [("BLDG", _box(500_000_000, 0, 10_000, 8_000))], unit=4)
    (shape,) = scene["shapes"]
    assert scene["scale"] == 0.001 and scene["origin"] == pytest.approx([500_005_000, 4_000])
    assert shape["ring"] == [[-5, -4], [5, -4], [5, 4], [-5, 4]]


@pytest.mark.asyncio
async def test_a_drawing_without_a_unit_is_refused_until_told(backend):
    with pytest.raises(InvalidArgsError, match="does not say its unit"):
        await _scene(backend, [("BLDG", SQUARE)], unit=0)
    told = build_scene(await take_snapshot(backend), unit="cm")
    assert told["scale"] == 0.01
    with pytest.raises(InvalidArgsError, match="'mile'"):
        build_scene(await take_snapshot(backend), unit="mile")


@pytest.mark.asyncio
async def test_what_is_drawn_later_lies_on_top_and_a_copy_is_dropped(backend):
    scene = await _scene(
        backend,
        [("ROAD", _box(0, 0, 50, 50)), ("PARK", _box(5, 5, 20, 20)), ("BLDG", SQUARE)]
        + [("BLDG", SQUARE)],
    )
    assert [s["class"] for s in scene["shapes"]] == ["road", "green", "building"]
    assert scene["omitted"] == [
        {"layer": "BLDG", "count": 1, "reason": "the same outline is there already"}
    ]


@pytest.mark.asyncio
async def test_an_open_line_and_an_unknown_layer_are_named(backend):
    await _draw(backend, [("BLDG", SQUARE), ("FURN", SQUARE)])
    await backend.entity_create_line(0, 0, 5, 5, layer="BLDG")
    scene = build_scene(await take_snapshot(backend))
    reasons = {(row["layer"], row["reason"]) for row in scene["omitted"]}
    assert reasons == {
        ("BLDG", "a LINE that encloses no area"),
        ("FURN", "no class for this layer"),
    }


@pytest.mark.asyncio
async def test_a_polyline_arc_becomes_points_on_the_arc(backend):
    await _draw(backend, [("BLDG", SQUARE)])
    # a half circle of radius 5 on a base of 10
    await backend.entity_create_polyline(
        [(100, 0), (110, 0)], closed=True, layer="BLDG", bulges=[1.0, 0.0]
    )
    scene = build_scene(await take_snapshot(backend))
    ring = scene["shapes"][1]["ring"]
    middle = 105 - scene["origin"][0], 0 - scene["origin"][1]
    assert len(ring) > 10
    for x, y in ring:
        assert ((x - middle[0]) ** 2 + (y - middle[1]) ** 2) ** 0.5 == pytest.approx(5, abs=1e-3)


@pytest.mark.asyncio
async def test_heights_come_from_the_caller_or_are_counted_as_assumed(backend):
    items = [("BLDG-A", SQUARE), ("BLDG-B", _box(20, 0, 5, 5))]
    scene = await _scene(backend, items, heights={"*-a": 21}, default_height=4)
    assert [s["height"] for s in scene["shapes"]] == [21.0, 4.0]
    assert scene["assumed_heights"] == 1


@pytest.mark.asyncio
async def test_named_layers_replace_the_guess(backend):
    items = [("X1", SQUARE), ("BLDG", _box(30, 0, 5, 5))]
    scene = await _scene(backend, items, layers={"building": ["x*"]})
    assert scene["layers"] == {"X1": "building"} and scene["guessed"] is False
    snap = await take_snapshot(backend)
    with pytest.raises(InvalidArgsError, match="no layer of the model space matches 'NOPE'"):
        build_scene(snap, layers={"road": ["NOPE"]})
    with pytest.raises(InvalidArgsError, match="unknown class"):
        build_scene(snap, layers={"castle": ["X1"]})


@pytest.mark.asyncio
async def test_trees_are_circles_with_their_radius(backend):
    scene = await _scene(backend, [("BLDG", SQUARE), ("TREES", (30, 5), 1.5)])
    (tree,) = scene["trees"]
    assert tree["r"] == 1.5 and scene["counts"] == {"building": 1, "tree": 1}


@pytest.mark.asyncio
async def test_nothing_to_model_says_how_to_name_layers(backend):
    with pytest.raises(InvalidArgsError, match="nothing to model.*Name the layers"):
        await _scene(backend, [("FURN", SQUARE)])


# ── levels ───────────────────────────────────────────────────────────────────


def test_the_ground_is_bilinear():
    ground = Ground(0, 0, 10, [[0, 10], [20, 30]])
    assert ground.at(5, 5) == pytest.approx(15) and ground.at(0, 0) == 0
    assert Ground(0, 0, 10, None).at(3, 3) == 0


def test_spot_levels_on_a_plane_give_the_plane_back():
    points = [[x, y, 100 + 0.02 * x - 0.01 * y] for x in range(0, 101, 20) for y in (0, 50, 100)]
    x0, y0, step, columns, rows = sample_points((0, 0, 100, 100), 10)
    grid = grid_from_levels(points, x0, y0, step, columns, rows)
    for j, row in enumerate(grid):
        for i, z in enumerate(row):
            assert z == pytest.approx(100 + 0.02 * i * step - 0.01 * j * step, abs=1e-6)


def test_levels_on_one_line_and_a_single_level_still_give_a_ground():
    x0, y0, step, columns, rows = sample_points((0, 0, 100, 100), 5)
    line = grid_from_levels([[0, 0, 100], [100, 0, 102]], x0, y0, step, columns, rows)
    assert all(100 <= z <= 102 for row in line for z in row)
    one = grid_from_levels([[30, 40, 7.5]], x0, y0, step, columns, rows)
    assert {round(z, 9) for row in one for z in row} == {7.5}


def test_the_ground_stays_between_the_levels_given():
    levels = [[0, 0, 100], [10, 0, 101], [0, 10, 101], [10, 10, 102]]
    grid = grid_from_levels(levels, -50, -50, 10, 12, 12)
    assert min(map(min, grid)) == 100 and max(map(max, grid)) == 102


@pytest.mark.asyncio
async def test_a_building_stands_on_its_highest_corner(backend):
    scene = await _scene(backend, [("BLDG", SQUARE)])
    x0, y0, step, columns, rows = sample_points(scene["box"])
    grid = [[102.5 + 0.1 * (x0 + i * step) for i in range(columns)] for _ in range(rows)]
    grid[0][0] = None
    set_ground(scene, grid, step)
    (shape,) = scene["shapes"]
    datum = scene["ground"]["datum"]
    assert datum + shape["base"] == pytest.approx(103.5, abs=0.02)
    assert datum + shape["foot"] == pytest.approx(102.2, abs=0.02)
    assert scene["ground"]["outside_surface"] == 1


# ── the tool ─────────────────────────────────────────────────────────────────


async def _payload(client, **args):
    result = await client.call_tool("drawing_export_blender", args, raise_on_error=False)
    return result.is_error, result.structured_content


@pytest_asyncio.fixture
async def client():
    async with Client(server.mcp) as connected:
        yield connected


@pytest_asyncio.fixture
async def plan(client):
    """The server's own drawing with two buildings and a road, in metres."""
    await client.call_tool("drawing_new", {})
    await client.call_tool("system_set_variable", {"name": "INSUNITS", "value": 6})
    for name in ("BLDG", "ROAD"):
        await client.call_tool("layer_create", {"name": name})
    for layer, points in (
        ("ROAD", _box(0, 0, 60, 8)),
        ("BLDG", _box(5, 12, 10, 10)),
        ("BLDG", _box(25, 12, 12, 9)),
    ):
        await client.call_tool(
            "entity_create_polyline", {"points": points, "closed": True, "layer": layer}
        )
    return client


@pytest.mark.asyncio
async def test_json_needs_no_blender_and_leaves_the_drawing_alone(plan, tmp_path):
    before = (await plan.call_tool("drawing_info", {})).structured_content["revision"]
    out = tmp_path / "scene.json"
    levels = [[0, 0, 100.0], [60, 0, 101.0], [0, 30, 100.0], [60, 30, 101.0]]
    failed, payload = await _payload(plan, output=str(out), levels=levels, heights={"BLDG": 9})
    assert not failed, payload
    assert payload["counts"] == {"road": 1, "building": 2} and payload["assumed_heights"] == 0
    assert payload["ground"]["source"] == "levels" and payload["ground"]["lowest_m"] == 100
    scene = json.loads(out.read_text(encoding="utf-8"))
    assert scene["schema"] == "urban-cad-civil3d-mcp/blender-scene/1"
    first, second = [s for s in scene["shapes"] if s["class"] == "building"]
    assert first["height"] == 9 and second["base"] > first["base"]
    after = (await plan.call_tool("drawing_info", {})).structured_content["revision"]
    assert after == before


@pytest.mark.asyncio
async def test_without_blender_the_refusal_names_the_json_route(plan, tmp_path):
    failed, payload = await _payload(plan, output=str(tmp_path / "s.blend"))
    assert failed and payload["kind"] == "unsupported" and payload["capability"] == "blender"
    assert ".json" in payload["message"] and not any(tmp_path.iterdir())


@pytest.mark.asyncio
async def test_a_surface_needs_civil_3d(plan, tmp_path):
    failed, payload = await _payload(plan, output=str(tmp_path / "s.json"), surface="EG")
    assert failed and payload["capability"] == "civil3d" and not any(tmp_path.iterdir())


@pytest.mark.parametrize(
    ("args", "words"),
    [
        ({"surface": "EG", "levels": [[0, 0, 1]]}, "not both"),
        ({"preview": "{dir}/p.png"}, "needs a .blend"),
        ({"levels": [[0, 0]]}, "[x, y, z]"),
    ],
)
@pytest.mark.asyncio
async def test_arguments_that_cannot_go_together(plan, tmp_path, args, words):
    args = {k: v.format(dir=tmp_path.as_posix()) if k == "preview" else v for k, v in args.items()}
    failed, payload = await _payload(plan, output=str(tmp_path / "s.json"), **args)
    assert failed and payload["kind"] == "invalid_args" and words in payload["message"]


FAKE = """
import json, os, sys, time
mode = os.environ["FAKE_BLENDER"]
data, blend, *picture = sys.argv[1:]
scene = json.load(open(data, encoding="utf-8"))
print("fake blender", mode, flush=True)
if mode == "hang":
    time.sleep(60)
if mode == "crash":
    sys.exit(3)
open(blend, "wb").write(b"BLENDER" + str(len(scene["shapes"])).encode())
if picture and mode != "no picture":
    open(picture[0], "wb").write(b"PNG")
print("SCENE " + json.dumps({"blender": "9.9.9", "objects": {"building": 2}}))
"""


@pytest.fixture
def fake_blender(tmp_path, monkeypatch):
    exe = tmp_path / "bin" / "fake_blender.py"
    exe.parent.mkdir()
    exe.write_text(FAKE, encoding="utf-8")
    monkeypatch.setenv("BLENDER_PATH", str(exe))
    monkeypatch.setenv("FAKE_BLENDER", "ok")
    monkeypatch.setattr(run, "_argv", lambda exe_, files: [sys.executable, exe_, *files])
    return exe


def _staged() -> list[Path]:
    from backends.atomic_write import state_dir

    folder = Path(state_dir()) / "blender"
    return list(folder.iterdir()) if folder.exists() else []


@pytest.mark.asyncio
async def test_blender_builds_the_file_and_the_picture(plan, tmp_path, fake_blender):
    out, picture = tmp_path / "s.blend", tmp_path / "s.png"
    failed, payload = await _payload(plan, output=str(out), preview=str(picture))
    assert not failed, payload
    assert out.read_bytes() == b"BLENDER3" and picture.read_bytes() == b"PNG"
    assert payload["blender"]["version"] == "9.9.9" and payload["preview"] == str(picture)
    assert payload["assumed_heights"] == 2 and _staged() == []


@pytest.mark.parametrize("mode", ["crash", "no picture"])
@pytest.mark.asyncio
async def test_a_failed_blender_leaves_the_old_file(
    plan, tmp_path, fake_blender, monkeypatch, mode
):
    monkeypatch.setenv("FAKE_BLENDER", mode)
    out = tmp_path / "s.blend"
    out.write_bytes(b"mine")
    failed, payload = await _payload(plan, output=str(out), preview=str(tmp_path / "s.png"))
    assert failed and payload["kind"] == "blender_failed" and payload["retryable"] is False
    assert f"fake blender {mode}" in payload["log"]
    assert out.read_bytes() == b"mine" and not (tmp_path / "s.png").exists() and _staged() == []


@pytest.mark.asyncio
async def test_an_overrun_is_stopped(plan, tmp_path, fake_blender, monkeypatch):
    monkeypatch.setenv("FAKE_BLENDER", "hang")
    monkeypatch.setenv("BLENDER_TIMEOUT_S", "1")
    failed, payload = await _payload(plan, output=str(tmp_path / "s.blend"))
    assert failed and payload["kind"] == "blender_failed"
    assert "BLENDER_TIMEOUT_S=1" in payload["message"] and _staged() == []


def test_blender_path_off_a_missing_file_and_the_newest_install(tmp_path, monkeypatch):
    assert run.blender_exe() == (None, "disabled by BLENDER_PATH=off")
    monkeypatch.setenv("BLENDER_PATH", str(tmp_path / "no.exe"))
    assert run.blender_exe()[0] is None and "is not a file" in run.blender_exe()[1]
    if sys.platform != "win32":
        return
    for version in ("4.9", "4.10", "3.6"):
        folder = tmp_path / "Blender Foundation" / f"Blender {version}"
        folder.mkdir(parents=True)
        (folder / "blender.exe").write_bytes(b"MZ")
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    monkeypatch.delenv("BLENDER_PATH")
    assert Path(run.blender_exe()[0]).parent.name == "Blender 4.10"


def test_the_command_line_holds_only_our_script_and_staged_files():
    argv = run._argv("blender", ["scene.json", "scene.blend"])
    assert "--factory-startup" in argv and "--disable-autoexec" in argv
    assert argv[argv.index("-P") + 1] == str(run.SCRIPT) and run.SCRIPT.is_file()


@pytest.mark.asyncio
async def test_the_capability_is_reported(client):
    payload = (await client.call_tool("system_capabilities", {})).structured_content
    row = payload["features"]["blender"]
    assert row["supported"] is False and "BLENDER_PATH=off" in row["reason"]


def test_a_blender_failure_was_attempted():
    assert server._STATE_OF_KIND["blender_failed"] == "failed"


@pytest.mark.asyncio
async def test_the_installed_blender_builds_a_real_scene(plan, tmp_path, monkeypatch):
    monkeypatch.delenv("BLENDER_PATH")
    if run.blender_exe()[0] is None:
        pytest.skip("Blender is not installed here")
    out = tmp_path / "real.blend"
    levels = [[0, 0, 100.0], [60, 0, 101.0], [0, 30, 100.0], [60, 30, 101.0]]
    failed, payload = await _payload(plan, output=str(out), levels=levels)
    assert not failed, payload
    assert out.stat().st_size > 10_000 and payload["objects"]["Buildings"] == 2
