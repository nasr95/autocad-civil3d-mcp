"""The ``blender_*`` tools and the add-on's listener.

The protocol runs for real between ``bridge`` and the add-on's own ``link.py``, with a stand-in for
the commands. The last test runs the add-on inside the installed Blender, when there is one.
"""

from __future__ import annotations

import base64
import importlib.util
import json
import re
import socket
import subprocess
import sys
import threading
import time
import tomllib
import zipfile
from pathlib import Path

import pytest
import pytest_asyncio
from fastmcp import Client

from backends.capability import UnsupportedCapabilityError
from blender_link import bridge, pack, tools
from engineering.blender.run import BlenderError, blender_exe
from engineering.errors import InvalidArgsError

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def private_tokens(tmp_path, monkeypatch):
    monkeypatch.setenv("URBAN_CAD_BLENDER_DIR", str(tmp_path / "tokens"))
    monkeypatch.delenv("BLENDER_LINK_PORT", raising=False)


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.fixture
def blender(monkeypatch):
    """The add-on's listener with ``run`` replaced; its "main thread" is a thread that drains."""
    seen: list = []

    def run(command, args):
        seen.append((command, args))
        if command == "status":
            return {"blender": "9.9", "program": "blender", "file": None}
        if command == "slow":
            time.sleep(args["seconds"])
        if command == "wrong":
            raise bridge.link.CommandError("no object named ['x']")
        if command == "broken":
            raise SystemExit("bye")
        return {"echo": args}

    listener = bridge.link.Listener(run)
    port = _free_port()
    listener.start(port)
    monkeypatch.setenv("BLENDER_LINK_PORT", str(port))
    stop = threading.Event()

    def pump():
        while not stop.is_set():
            listener.drain()
            time.sleep(0.01)

    thread = threading.Thread(target=pump, daemon=True)
    thread.start()
    listener.seen = seen
    yield listener
    stop.set()
    thread.join()
    listener.stop()


# ── the wire ─────────────────────────────────────────────────────────────────


def test_a_request_runs_and_answers(blender):
    assert bridge.call("anything", {"name": "مبنى"}) == {"echo": {"name": "مبنى"}}


def test_the_listener_is_on_this_computer_only(blender):
    assert blender.socket.getsockname()[0] == "127.0.0.1"


def test_a_wrong_token_runs_nothing(blender):
    bridge.link.token_file(blender.port).write_text("0" * 64, encoding="ascii")
    with pytest.raises(BlenderError, match="wrong token"):
        bridge.call("anything")
    assert blender.seen == []


def test_every_start_has_its_own_token_and_stop_removes_it():
    listener = bridge.link.Listener(lambda c, a: None)
    tokens = []
    for _ in range(2):
        port = listener.start(_free_port())
        path = bridge.link.token_file(port)
        tokens.append(path.read_text(encoding="ascii"))
        listener.stop()
        assert not path.exists()
    assert len(set(tokens)) == 2 and all(len(t) == 64 for t in tokens)


def test_what_the_caller_can_correct_is_invalid_args(blender):
    with pytest.raises(InvalidArgsError, match="no object named"):
        bridge.call("wrong")


def test_an_exit_in_blender_is_an_answer_and_the_link_goes_on(blender):
    with pytest.raises(BlenderError, match="SystemExit: bye"):
        bridge.call("broken")
    assert bridge.call("next") == {"echo": {}}


def test_a_caller_that_gave_up_does_not_change_the_scene(blender):
    slow = threading.Thread(target=lambda: bridge.call("slow", {"seconds": 1.0}))
    slow.start()
    time.sleep(0.2)
    with pytest.raises(BlenderError, match="did not answer late in 0.3 s"):
        bridge.call("late", timeout=0.3)
    slow.join()
    time.sleep(0.2)
    assert [name for name, _ in blender.seen] == ["slow"]


def test_no_blender_says_how_to_get_one():
    with pytest.raises(UnsupportedCapabilityError) as refused:
        bridge.call("status")
    assert refused.value.capability == "blender"
    assert "blender-addon" in str(refused.value) and "drawing_export_blender" in str(refused.value)


def test_a_token_left_by_a_closed_blender_is_no_blender():
    path = bridge.link.token_file(bridge.link.BASE_PORT + 9)
    path.parent.mkdir(parents=True)
    path.write_text("0" * 64, encoding="ascii")
    with pytest.raises(UnsupportedCapabilityError):
        bridge.call("status")


def test_two_blenders_are_named_and_nothing_runs(monkeypatch):
    monkeypatch.setattr(bridge, "_candidates", lambda: [1, 2])
    rows = [{"port": 1, "file": None}, {"port": 2, "file": "C:/a.blend"}]
    monkeypatch.setattr(bridge, "instances", lambda: rows)
    with pytest.raises(InvalidArgsError, match="port 1: unsaved scene; port 2: C:/a.blend"):
        bridge.call("save")


# ── the tools ────────────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def linked():
    """A second copy of server.py with these tools on; the suite's own copy stays without them."""
    import config

    was = config.settings.blender_tools
    config.settings.blender_tools = "on"
    try:
        spec = importlib.util.spec_from_file_location("server_with_blender", ROOT / "server.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        yield module
    finally:
        from discovery.aliases import PLUGIN_ALIASES

        PLUGIN_ALIASES.clear()
        sys.modules.pop("server_with_blender", None)
        config.settings.blender_tools = was


@pytest_asyncio.fixture
async def client(linked):
    async with Client(linked.mcp) as connected:
        await connected.call_tool("drawing_new", {})
        yield connected


async def _call(client, name, /, **args):
    result = await client.call_tool(name, args, raise_on_error=False)
    return result.is_error, result.structured_content


def test_the_catalogue(linked):
    registered = {t.name: t for t in linked._local_tool_components()}
    names = linked.BLENDER_TOOL_NAMES
    assert len(names) == 17 and all(name.startswith("blender_") for name in names)
    assert {linked._tool_pack(name) for name in names} == {"blender"}
    cost = {name: registered[name].meta["cad"]["cost"] for name in names}
    assert cost["blender_look"] == cost["blender_status"] == "read"
    assert cost["blender_object_delete"] == "destructive"
    assert [n for n, c in cost.items() if c == "escape"] == ["blender_run_code"]


def test_the_add_on_has_every_command_the_tools_ask_for():
    asked = set(re.findall(r'_ask\(\s*"(\w+)"', Path(tools.__file__).read_text(encoding="utf-8")))
    commands = (pack.ADDON / "commands.py").read_text(encoding="utf-8")
    known = set(re.findall(r'^    "(\w+)": \w+,$', commands, re.M)) | {"save", "undo"}
    assert len(asked) == 16 and asked <= known, asked - known


@pytest.mark.asyncio
async def test_a_tool_sends_only_what_was_given(client, blender):
    failed, payload = await _call(client, "blender_light_set", elevation=30, sky="#9FC4E8")
    assert not failed and payload["ok"] is True
    assert blender.seen == [("light_set", {"elevation": 30.0, "sky": "#9FC4E8"})]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("name", "args"),
    [
        ("blender_export", {"path": "{dir}/scene.py"}),
        ("blender_render", {"path": "{dir}/picture.exe"}),
        ("blender_save", {"path": "{dir}/scene.scr"}),
    ],
)
async def test_a_writer_keeps_to_its_kinds(client, blender, tmp_path, name, args):
    failed, payload = await _call(client, name, path=args["path"].format(dir=tmp_path.as_posix()))
    assert failed and payload["kind"] == "path_refused" and blender.seen == []


@pytest.mark.asyncio
async def test_an_import_is_a_model_that_exists(client, blender, tmp_path):
    failed, payload = await _call(client, "blender_import_file", path=str(tmp_path / "a.blend"))
    assert failed and payload["kind"] == "invalid_args"
    failed, payload = await _call(client, "blender_import_file", path=str(tmp_path / "a.glb"))
    assert failed and payload["kind"] == "file_not_found" and blender.seen == []


@pytest.mark.asyncio
async def test_a_rolled_back_batch_does_not_take_blender_along(client, blender):
    steps = [{"tool": "blender_light_set", "args": {"strength": 2}}]
    failed, payload = await _call(client, "cad_batch", steps=steps)
    assert failed and "does not undo" in payload["message"] and blender.seen == []
    failed, payload = await _call(client, "cad_batch", steps=steps, on_error="stop")
    assert not failed and payload["succeeded"] == 1


@pytest.mark.asyncio
async def test_a_picture_comes_as_a_picture(client, blender, monkeypatch):
    png = base64.b64encode(b"\x89PNG data").decode()
    blender.run = lambda command, args: {"view": "viewport", "width": 4, "height": 3, "png": png}
    result = await client.call_tool("blender_look", {})
    assert result.content[0].type == "image" and result.content[0].data == png
    assert "png" not in result.structured_content


@pytest.mark.asyncio
async def test_arabic_finds_the_tools(client):
    for query, wanted in (
        ("رندر بلندر", "blender_render"),
        ("نقل المخطط إلى بلندر", "blender_plan_import"),
    ):
        result = await client.call_tool("search_tools", {"query": query})
        assert wanted in result.content[0].text, query


# ── the add-on's zip ─────────────────────────────────────────────────────────


def test_the_zip_is_the_add_on(tmp_path):
    first = pack.write_zip(tmp_path / "a", "1.2.3").read_bytes()
    path = pack.write_zip(tmp_path / "b", "1.2.3")
    assert path.name == "blender-addon-1.2.3.zip" and path.read_bytes() == first
    with zipfile.ZipFile(path) as made:
        names = {name.split("/", 1)[1] for name in made.namelist()}
        licence = made.read("urban_cad_civil_link/LICENSE.txt").decode()
    assert names == {*pack.FILES, "LICENSE.txt"}
    assert "Siddharth Ahuja" in licence and "Mohamed Mahmoud Nasrallah" in licence


def test_the_add_on_has_the_project_s_version():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    manifest = tomllib.loads((pack.ADDON / "blender_manifest.toml").read_text(encoding="utf-8"))
    assert manifest["version"] == version["version"]
    numbers = ", ".join(version["version"].split("."))
    assert f'"version": ({numbers})' in (pack.ADDON / "__init__.py").read_text(encoding="utf-8")


def test_the_licence_copies_are_the_same():
    ours = ROOT / "third_party" / "licenses" / "MCP-for-Blender-2.3.4-MIT.txt"
    assert (pack.ADDON / "LICENSE-MCP-for-Blender.txt").read_bytes() == ours.read_bytes()


# ── inside the installed Blender ─────────────────────────────────────────────

SERVE = """
import importlib.util, sys, time
root, stop = sys.argv[-2:]
spec = importlib.util.spec_from_file_location("cad_link", root + "/__init__.py", submodule_search_locations=[root])
addon = importlib.util.module_from_spec(spec); sys.modules["cad_link"] = addon; spec.loader.exec_module(addon)
addon.register(); addon.start()
end = time.time() + 90
import os
while time.time() < end and not os.path.exists(stop):
    addon.LISTENER.drain(); time.sleep(0.02)
addon.unregister()
"""


@pytest.fixture
def real_blender(tmp_path, monkeypatch):
    monkeypatch.delenv("BLENDER_PATH")
    exe, why = blender_exe()
    if exe is None:
        pytest.skip(why)
    script, stop = tmp_path / "serve.py", tmp_path / "stop"
    script.write_text(SERVE, encoding="utf-8")
    argv = [exe, "-b", "--factory-startup", "-P", str(script), "--", pack.ADDON.as_posix()]
    process = subprocess.Popen(
        [*argv, stop.as_posix()], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    end = time.monotonic() + 40
    while not bridge.instances(1.0) and time.monotonic() < end:
        time.sleep(0.2)
    yield exe
    stop.write_text("", encoding="ascii")
    process.wait(20)


@pytest.mark.asyncio
async def test_the_plan_goes_into_a_real_blender_and_is_renewed(client, real_blender, tmp_path):
    await client.call_tool("system_set_variable", {"name": "INSUNITS", "value": 6})
    for layer in ("BLDG", "ROAD"):
        await client.call_tool("layer_create", {"name": layer})
    for layer, x, y, w, h in (
        ("ROAD", 0, 0, 60, 8),
        ("BLDG", 5, 12, 10, 10),
        ("BLDG", 25, 12, 9, 9),
    ):
        points = [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]
        await client.call_tool(
            "entity_create_polyline", {"points": points, "closed": True, "layer": layer}
        )
    levels = [[0, 0, 100.0], [60, 0, 101.0], [0, 30, 100.0], [60, 30, 101.0]]
    plan = {"name": "site", "levels": levels, "heights": {"BLDG": 9}}
    failed, first = await _call(client, "blender_plan_import", **plan)
    assert not failed, first
    assert first["objects"] == {"ground": 1, "buildings": 2, "trees": 0}
    assert first["ground"]["source"] == "levels" and first["replaced"] == 0

    failed, painted = await _call(
        client,
        "blender_material_set",
        material="stone",
        layer="bldg",
        part="walls",
        colour="#D8B48A",
    )
    assert not failed and painted["objects"] == 2
    failed, second = await _call(client, "blender_plan_import", **{**plan, "heights": {"BLDG": 12}})
    assert not failed and second["replaced"] == 3 and second["materials_kept"] == 2
    assert second["box"][1][2] == pytest.approx(first["box"][1][2] + 3, abs=0.01)

    _, listed = await _call(client, "blender_scene_list", query="building")
    assert listed["total"] == 2 and all("." not in row["name"] for row in listed["objects"])
    name = listed["objects"][0]["name"]
    _, info = await _call(client, "blender_object_info", names=[name])
    assert info["objects"][0]["materials"][0] == "stone"

    await _call(client, "blender_camera_set", frame=[])
    picture = tmp_path / "r.png"
    failed, made = await _call(
        client, "blender_render", path=str(picture), width=160, height=90, engine="workbench"
    )
    assert not failed, made
    assert picture.read_bytes()[:4] == b"\x89PNG"
    failed, refused = await _call(client, "blender_run_code", code="print(1)")
    assert failed and "not allowed" in refused["message"]
    failed, refused = await _call(client, "blender_object_delete", names=[name, "nobody"])
    assert failed and json.dumps(refused).count("nobody")
    _, listed = await _call(client, "blender_scene_list", query="building")
    assert listed["total"] == 2
