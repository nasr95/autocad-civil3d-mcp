"""The plugin's tools inside the one server: names, packs, policy, search and what they answer without AutoCAD."""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def merged():
    """A second copy of server.py with the plugin's tools on; the suite's own copy stays without them."""
    import os

    saved = os.environ.get("PLUGIN_TOOLS")
    os.environ["PLUGIN_TOOLS"] = "on"
    import config

    was = config.settings.plugin_tools
    config.settings.plugin_tools = "on"
    try:
        spec = importlib.util.spec_from_file_location(
            "server_with_plugin_tools", ROOT / "server.py"
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        yield module
    finally:
        from discovery.aliases import PLUGIN_ALIASES

        PLUGIN_ALIASES.clear()
        sys.modules.pop("server_with_plugin_tools", None)
        config.settings.plugin_tools = was
        os.environ["PLUGIN_TOOLS"] = saved or "off"


def _tools(merged) -> dict:
    return {tool.name: tool for tool in merged._local_tool_components()}


def test_one_catalogue_with_prefixes(merged):
    tools = _tools(merged)
    plugin = merged.PLUGIN_TOOL_NAMES
    civil = merged.CIVIL_COM_TOOL_NAMES
    assert len(tools) - len(plugin) - len(civil) == 260
    assert len(civil) == 18 and all(name.startswith("civil_") for name in civil)
    assert {merged._tool_pack(name) for name in civil} == {"civil3d_com"}
    assert len(plugin) == 438
    assert all(re.fullmatch(r"(c3d|aca|acad)_[a-z0-9_]{1,58}", name) for name in plugin)
    assert {"c3d_guide", "c3d_surface_create", "aca_create_door", "acad_check_block"} <= plugin


def test_every_plugin_tool_has_a_card_and_a_pack(merged):
    packs = set()
    for name in merged.PLUGIN_TOOL_NAMES:
        tool = _tools(merged)[name]
        cad = tool.meta["cad"]
        assert cad["cost"] in merged.CAD_TOOL_COSTS and cad["summary"]
        assert (cad["cost"] == "read") <= bool(tool.annotations.readOnlyHint), name
        packs.add(merged._tool_pack(name))
    assert packs == {"civil3d", "civil3d_cad", "acad_plugin", "aca"}


def test_costs_match_what_the_tool_can_do(merged):
    cost = {name: tool.meta["cad"]["cost"] for name, tool in _tools(merged).items()}
    assert cost["c3d_doc_info"] == cost["acad_check_block"] == "read"
    assert cost["c3d_surface_create"] == cost["aca_create_door"] == "mutate"
    assert cost["c3d_entity_delete"] == cost["acad_delete_entities"] == "destructive"
    assert cost["c3d_code_execute"] == cost["c3d_code_query"] == cost["c3d_lisp_run"] == "escape"


def test_a_batch_refuses_only_the_ones_that_run_code(merged):
    """Up to 0.0.2 it refused them all."""
    denied = merged._batch_denied_tools()
    cost = {name: tool.meta["cad"]["cost"] for name, tool in _tools(merged).items()}
    for name in merged.PLUGIN_TOOL_NAMES | merged.CIVIL_COM_TOOL_NAMES:
        assert (name in denied) == (cost[name] == "escape"), name


class _Bridge:
    """The plugin's side of ``engine.plugin_call``: what each tool answers, and what was asked."""

    def __init__(self, answers):
        self.answers, self.asked = answers, []

    def __call__(self, tool, args, dry_run=False, read_only=False):
        self.asked.append((tool, args))
        answer = self.answers[tool]
        if isinstance(answer, Exception):
            raise answer
        return dict(answer) if isinstance(answer, dict) else answer, None


async def _batch(merged, monkeypatch, answers, steps, **options):
    from fastmcp import Client

    from civil3d import engine

    bridge = _Bridge(answers)
    monkeypatch.setenv("AUTOCAD_MCP_BACKEND", "ezdxf")
    monkeypatch.setattr(engine, "plugin_call", bridge)
    monkeypatch.setattr(engine, "_active_dwg_path", lambda: None)
    async with Client(merged.mcp) as client:
        await client.call_tool("drawing_new", {})
        result = await client.call_tool(
            "cad_batch", {"steps": steps, **options}, raise_on_error=False
        )
    return bridge, result


LINE = {"tool": "c3d_drafting_line", "args": {"start": [0, 0], "end": [1, 1]}, "bind": "l"}


def _edit(merged):
    """A plugin edit and a plugin read that take a handle, whatever they are called."""
    names = merged.PLUGIN_TOOL_NAMES
    assert {"c3d_drafting_line", "c3d_surface_info", "c3d_modify_move"} <= names


@pytest.mark.asyncio
async def test_a_plugin_edit_needs_the_caller_to_give_up_the_rollback(merged, monkeypatch):
    for options in ({}, {"on_error": "rollback"}, {"dry_run": True}):
        bridge, result = await _batch(merged, monkeypatch, {}, [LINE], **options)
        text = str(result.structured_content)
        assert "on_error='stop'" in text and bridge.asked == [], options


@pytest.mark.asyncio
async def test_plugin_steps_run_feed_each_other_and_report_whole(merged, monkeypatch):
    _edit(merged)
    answers = {
        "drafting.line": {"handle": "2A3", "length": 1.41},
        "modify.move": {"moved": 1},
        "surface.info": {"handle": "7", "min": 99.0},
    }
    move = {
        "tool": "c3d_modify_move",
        "args": {"handles": ["$l"], "from": [0, 0], "to": [1, 0]},
    }
    look = {"tool": "c3d_surface_info", "args": {"surface": "EG"}}
    bridge, result = await _batch(merged, monkeypatch, answers, [LINE, move, look], on_error="stop")
    payload = result.structured_content
    assert payload["ok"] is True, payload
    assert bridge.asked[1][1]["handles"] == ["2A3"]
    assert payload["results"][0]["result"]["length"] == 1.41
    assert payload["results"][2]["result"]["min"] == 99.0
    assert payload["atomicity"]["rolled_back"] is False


@pytest.mark.asyncio
async def test_a_plugin_read_runs_in_any_batch(merged, monkeypatch):
    look = {"tool": "c3d_surface_info", "args": {"surface": "EG"}}
    _, result = await _batch(merged, monkeypatch, {"surface.info": {"min": 99.0}}, [look])
    assert result.structured_content["ok"] is True


@pytest.mark.asyncio
async def test_a_plugin_failure_keeps_its_kind_and_stops_the_batch(merged, monkeypatch):
    from civil3d import bridge as plugin_bridge

    refused = plugin_bridge.Civil3DError("Drawing lock: nothing was changed.")
    refused.kind = "drawing_changed"
    look = {"tool": "c3d_surface_info", "args": {"surface": "EG"}}
    bridge, result = await _batch(
        merged, monkeypatch, {"drafting.line": refused}, [LINE, look], on_error="stop"
    )
    first, second = result.structured_content["results"]
    assert first["error"]["kind"] == "active_document_changed"
    assert "c3d_doc_info" in first["error"]["hint"]
    assert second["status"] == "skipped" and len(bridge.asked) == 1


@pytest.mark.asyncio
async def test_a_batch_cannot_answer_the_confirm_mode(merged, monkeypatch):
    from civil3d import engine

    monkeypatch.setattr(engine, "CONFIRM_MODE", True)
    bridge, result = await _batch(merged, monkeypatch, {}, [LINE], on_error="stop")
    assert result.is_error and "directly" in str(result.structured_content) and not bridge.asked


def test_a_civil_step_is_left_to_check_its_own_handle(merged):
    """The pre-check reads a DXF copy, which has no surfaces or alignments in it."""
    row = {"i": 0, "status": "valid", "_args": {"handle": "70B8"}}
    civil = {**row, "tool": "civil_alignment_from_polyline"}
    assert merged._batch_handle_refs([civil]) == []
    assert merged._batch_handle_refs([{**row, "tool": "entity_get"}]) != []


def test_the_unguarded_tools_are_not_listed(merged):
    names = set(_tools(merged))
    assert not {"acad_run_csharp", "acad_run_lisp", "acad_send_command"} & names


def test_nodal_catalogue_matches_the_plugin_sources():
    listed = {
        row["name"]
        for row in json.loads((ROOT / "civil3d" / "nodal_tools.json").read_text("utf-8"))
    }
    source = "".join(
        f.read_text("utf-8-sig")
        for f in (ROOT / "civil3d-plugin" / "Nodal" / "Addin" / "Tools").glob("*.cs")
    )
    assert all(f'"{name}"' in source for name in listed)
    assert len(listed) == 182


def test_descriptions_name_the_tools_as_the_client_sees_them(merged):
    text = " ".join(_tools(merged)[n].description for n in merged.PLUGIN_TOOL_NAMES)
    assert "c3d_doc_info" in text
    assert not re.search(
        r"(?<![a-z0-9_])(doc_info|standards_save|skills_search|lisp_run)(?![a-z0-9_])", text
    )


@pytest.mark.parametrize(
    ("query", "tool"),
    [
        ("create a surface from points", "c3d_surface_create"),
        ("gravity pipe network quality check", "c3d_pipes_qc"),
        ("split a block into plots", "c3d_subdivision_split"),
        ("import points csv", "c3d_points_import"),
        ("close a dialog that blocks autocad", "acad_dismiss_dialog"),
        ("check my block definition", "acad_check_block"),
        ("bring to front", "acad_set_draw_order"),
        ("add a door to a wall", "aca_create_door"),
        ("run a dynamo graph", "c3d_dynamo_run"),
        ("محور الطريق", "c3d_alignment_from_polyline"),
        ("كميات الحفر والردم", "c3d_qty_earthwork"),
        # the server's own tools stay first for what they do
        ("dimension radius", "dimension_radius"),
        ("rotate objects", "entity_rotate"),
        ("plot layouts to pdf", "batch_plot"),
    ],
)
def test_search_finds_the_right_family(merged, query, tool):
    from discovery.transform import CadSearchTransform

    transform = CadSearchTransform(pack_of=merged._tool_pack, score_of=merged._plugin_search_score)
    hits = [t.name for t in transform.rank(list(_tools(merged).values()), query).hits]
    assert tool in hits


def test_the_servers_own_ranking_is_unchanged(merged):
    """Plugin tools are scored apart, so the order among the server's own tools is what it was without them."""
    from discovery.transform import CadSearchTransform

    everything = list(_tools(merged).values())
    own = [t for t in everything if t.name not in merged.PLUGIN_TOOL_NAMES]
    for query in ("draw a line", "delete the layer called GEOMETRY", "plot to pdf", "pipe network"):
        with_them = CadSearchTransform(score_of=merged._plugin_search_score).rank(
            everything, query, limit=20
        )
        without = CadSearchTransform().rank(own, query, limit=20)
        kept = [t.name for t in with_them.hits if t.name not in merged.PLUGIN_TOOL_NAMES]
        assert kept == [t.name for t in without.hits][: len(kept)]


async def _call(merged, name, arguments):
    from fastmcp import Client

    async with Client(merged.mcp) as client:
        return await client.call_tool(name, arguments, raise_on_error=False)


@pytest.mark.asyncio
async def test_answers_without_autocad(merged, monkeypatch, tmp_path):
    from civil3d import bridge

    monkeypatch.setattr(bridge, "PORT", 18799)
    monkeypatch.setenv("CIVIL3D_MCP_TOKEN_FILE", str(tmp_path / "none"))
    ramp = await _call(merged, "c3d_grading_ramp", {"rise": 1})
    assert not ramp.is_error and '"runs": 2' in ramp.content[0].text
    down = await _call(merged, "acad_create_box", {"width": 1})
    assert down.is_error and down.structured_content["kind"] == "cad_not_running"
    assert down.structured_content["hint"].startswith("Open Civil 3D")
    wrong = await _call(merged, "c3d_surface_create", {"nme": "EG"})
    assert (
        wrong.structured_content["kind"] == "invalid_args"
        and "unknown nme" in wrong.content[0].text
    )


@pytest.mark.asyncio
async def test_a_lost_reply_of_a_change_is_an_unknown_commit(merged, monkeypatch):
    from civil3d import engine

    async def lost(*_args, **_kwargs):
        raise engine.ToolFailure("timeout", "Civil 3D did not answer in time")

    tool = _tools(merged)["c3d_surface_create"]
    monkeypatch.setattr(tool, "_call", lost)
    result = await _call(merged, "c3d_surface_create", {"name": "EG"})
    assert result.structured_content["kind"] == "timed_out"
    assert result.structured_content["record_state"] == "unknown_commit"


@pytest.mark.asyncio
async def test_read_only_holds_the_plugin_tools_too(merged, monkeypatch):
    import config

    monkeypatch.setattr(config.settings, "read_only", True)
    refused = await _call(merged, "c3d_code_query", {"code": "return 1;"})
    assert refused.is_error
    from fastmcp import Client

    merged._apply_discovery_mode("off")
    try:
        async with Client(merged.mcp) as client:
            listed = {t.name for t in await client.list_tools()}
    finally:
        merged._apply_discovery_mode("search")
    assert "c3d_surface_info" in listed
    assert (
        not {"c3d_surface_create", "acad_create_box", "aca_create_door", "c3d_code_query"} & listed
    )
