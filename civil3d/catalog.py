"""The plugin's tools as FastMCP tools, for the one MCP server (``server.py``).

Three families, told apart by prefix so no name collides with the server's own tools:

* ``c3d_*``  - Civil 3D and the drawing it is in (from Civil 3D MCP);
* ``aca_*``  - AutoCAD Architecture objects (from Nodal.AcadMcp);
* ``acad_*`` - solids, block authoring and checks, sheets, plotting, dialogs, drafting checks (from Nodal.AcadMcp).

Every one of them runs inside AutoCAD / Civil 3D through the C# plugin; the server's other tools drive AutoCAD over
COM or edit a DXF with ezdxf. Listing them needs neither: the Nodal catalogue is ``nodal_tools.json``, written from
the built plugin by ``scripts/plugin-build/catalogue.ps1``.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any

from fastmcp.tools.base import Tool, ToolResult
from mcp.types import TextContent, ToolAnnotations
from pydantic import PrivateAttr

from . import engine, ranking
from .tools import ADDITIVE, OPEN_WORLD, READ_ONLY, hints

#: ``TOOL_PACKS`` names of the plugin's tools.
PACKS = ("civil3d", "civil3d_cad", "acad_plugin", "aca")

#: c3d_* groups that do in the plugin what the server's own tools do over COM. Their own pack, and ranked after the
#: Civil 3D ones in a search.
CAD_GROUPS = frozenset(
    {
        "annotation",
        "blocks",
        "dim",
        "drafting",
        "entity",
        "layers",
        "layouts",
        "linetypes",
        "measure",
        "modify",
        "query",
    }
)

#: The engine's error kinds -> the server's closed taxonomy (``engineering/errors.py``).
KIND = {
    "busy": "application_busy", "drawing_changed": "active_document_changed", "permission": "policy_refused",
    "blocked": "policy_refused", "auth": "cad_not_running", "not_running": "cad_not_running",
    "still_running": "timed_out", "timeout": "timed_out", "would_fail": "refused", "not_previewable": "refused",
    "undo_refused": "refused", "old_plugin": "unsupported", "read_only": "policy_refused",
    "invalid_input": "invalid_args", "error": "failed",
}  # fmt: skip
HINT = {
    "permission": "The user said No to edits of this drawing in AutoCAD. Ask them; they can type MCPALLOW.",
    "blocked": "The plugin blocks this for safety; use another tool.",
    "auth": "The plugin restarted or belongs to another user; call c3d_system_instances.",
    "not_running": "Open Civil 3D / AutoCAD with the plugin installed, or call c3d_app_launch.",
    "drawing_changed": "The user switched drawings. Ask which one to work on, then call c3d_doc_info.",
    "timeout": "It may still have run. Look at the drawing before trying again.",
    "still_running": "It is still running in AutoCAD. Look at the drawing before trying again.",
    "busy": "A dialog or command holds AutoCAD: see acad_status, or ask the user to finish it.",
    "old_plugin": "Reinstall the plugin: scripts/plugin-build/install.ps1.",
}

#: Search phrases by c3d group (Arabic words are in ``ranking.py``).
SYNONYMS = {
    "surface": ("terrain", "ground surface", "TIN", "contours"),
    "alignment": ("road axis", "centreline of the road"),
    "profile": ("longitudinal profile", "long section"),
    "corridor": ("road model",),
    "assembly": ("typical cross section",),
    "sections": ("cross sections",),
    "pipes": ("sewer network", "storm drainage", "manholes"),
    "pressure": ("water network",),
    "points": ("COGO points", "survey points"),
    "parcels": ("land parcels",),
    "subdivision": ("split a block into plots", "land subdivision"),
    "stakeout": ("setting out", "stake out coordinates"),
    "grading": ("levels and slopes", "site grading"),
    "hydrology": ("runoff", "catchment"),
    "qty": ("cut and fill volumes", "cost estimate"),
    "material": ("paving quantities", "finishing materials"),
    "landxml": ("LandXML",),
    "featureline": ("feature line", "grading line"),
    "road": ("kerb return", "vehicle turning"),
    "standards": ("office drawing standards",),
    "lisp": ("AutoLISP routine",),
    "dynamo": ("Dynamo graph",),
}

_DESTRUCTIVE = (
    "delete_", "remove_", "boolean_", "slice_", "convert_roof", "modify_", "move_", "rotate_", "scale_", "edit_",
    "set_", "plot_", "export_", "cancel_", "checkpoint_",
)  # fmt: skip


class PluginTool(Tool):
    """A tool the plugin runs. ``_call`` returns MCP content and raises ``engine.ToolFailure``."""

    _call: Callable[[dict], Any] = PrivateAttr()

    async def run(self, arguments: dict[str, Any]) -> ToolResult:
        problem = _argument_problem(self.parameters, arguments or {})
        if problem:
            return self._refused("invalid_input", f"{self.name}: {problem}")
        try:
            return ToolResult(content=await self._call(arguments or {}))
        except engine.ToolFailure as failed:
            return self._refused(failed.kind, str(failed))

    def _refused(self, kind: str, text: str) -> ToolResult:
        read = bool(self.annotations and self.annotations.readOnlyHint)
        payload = {
            "ok": False, "kind": KIND.get(kind, "failed"), "plugin_kind": kind, "tool": self.name,
            "backend": "plugin", "message": text,
        }  # fmt: skip
        if kind in HINT:
            payload["hint"] = HINT[kind]
        if kind in ("timeout", "still_running") and not read:
            payload["record_state"] = (
                "unknown_commit"  # it may have landed: the journal must not call it refused
            )
        return ToolResult(
            content=[TextContent(type="text", text=text)], structured_content=payload, is_error=True
        )


def _argument_problem(schema: dict, args: dict) -> str | None:
    import jsonschema

    known = schema.get("properties")
    if known and not schema.get("additionalProperties", False):
        unknown = [name for name in args if name not in known]
        if unknown:
            return f"unknown {', '.join(unknown)}. Parameters: {', '.join(known)}"
    given = {k: v for k, v in args.items() if v is not None}
    error = next(iter(jsonschema.Draft202012Validator(schema).iter_errors(given)), None)
    if error is None:
        return None
    where = ".".join(str(part) for part in error.absolute_path)
    return f"{where}: {error.message[:300]}" if where else error.message[:300]


def _tool(name, description, parameters, annotations, cost, pack, call, summary=None) -> PluginTool:
    first = description.split(". ")[0].strip().rstrip(".") + "."
    tool = PluginTool(
        name=name,
        description=description,
        parameters=parameters,
        annotations=ToolAnnotations(**annotations),
        tags={"plugin", pack},
        meta={"cad": {"summary": summary or first[:160], "cost": cost, "engine": "plugin"}},
    )
    tool._call = call
    return tool


def _civil_tools() -> list[PluginTool]:
    out = []
    for plugin_name, (description, params) in engine.FULL.items():
        if plugin_name in OPEN_WORLD or plugin_name == "code.query":
            cost = "escape"  # it runs code or commands given to it
        elif plugin_name in READ_ONLY:
            cost = "read"
        else:
            cost = "mutate" if plugin_name in ADDITIVE else "destructive"
        pack = "civil3d_cad" if plugin_name.split(".")[0] in CAD_GROUPS else "civil3d"
        out.append(
            _tool(
                engine.mcp_name(plugin_name),
                engine.full_names(description),
                _named_schema(engine.input_schema(params)),
                hints(plugin_name),
                cost,
                pack,
                partial(engine.call_tool, plugin_name),
            )
        )
    return out


def _named_schema(schema: dict) -> dict:
    for spec in schema["properties"].values():
        if "description" in spec:
            spec["description"] = engine.full_names(spec["description"])
    return schema


def _nodal_tools() -> list[PluginTool]:
    import re

    rows = json.loads((Path(__file__).parent / "nodal_tools.json").read_text(encoding="utf-8"))
    names = {row["name"]: _nodal_name(row) for row in rows}
    bare = re.compile(
        r"(?<![A-Za-z0-9_.])("
        + "|".join(sorted((n for n in names if "_" in n), key=len, reverse=True))
        + r")(?![A-Za-z0-9_])"
    )
    out = []
    for row in rows:
        name = row["name"]
        read = not row["mutating"]
        destructive = not read and name.startswith(_DESTRUCTIVE)
        annotations = {"readOnlyHint": read, "openWorldHint": False}
        if not read:
            annotations["destructiveHint"] = destructive
        text = bare.sub(lambda m: names[m[1]], row["description"])
        text = text.replace("run_csharp", "c3d_code_execute").replace("run_lisp", "c3d_lisp_run")
        text = text.replace("send_command", "c3d_doc_run_command")
        out.append(
            _tool(
                names[name],
                text,
                # Most of these tools state their arguments in the description only, and check them themselves.
                row.get("schema")
                or {"type": "object", "properties": {}, "additionalProperties": True},
                annotations,
                "read" if read else "destructive" if destructive else "mutate",
                _nodal_pack(row),
                partial(engine.call_tool, f"nodal.{name}", read_only=read),
            )
        )
    return out


def _nodal_pack(row: dict) -> str:
    return "aca" if row["module"].startswith("Aca") else "acad_plugin"


def _nodal_name(row: dict) -> str:
    name = row["name"].removeprefix("acad_")
    return ("aca_" if _nodal_pack(row) == "aca" else "acad_") + name


async def _guide(_args: dict) -> list:
    return [TextContent(type="text", text=engine.full_names(engine.GUIDE))]


def build() -> list[PluginTool]:
    """Every plugin tool, ready for ``FastMCP.add_tool``."""
    guide = _tool(
        "c3d_guide",
        "How to work in Civil 3D with the c3d_* tools: the first calls of a session, the drawing lock, previews, undo, "
        "project standards, LISP / Dynamo / C#, and what each error means. Read it once before the first Civil 3D task.",
        {"type": "object", "properties": {}},
        {"readOnlyHint": True, "openWorldHint": False},
        "read",
        "civil3d",
        _guide,
    )
    tools = [guide, *_civil_tools(), *_nodal_tools()]
    ranking.learn((tool.name, _search_text(tool)) for tool in tools)
    return tools


def _search_text(tool: PluginTool) -> str:
    params = tool.parameters.get("properties", {})
    parts = [
        tool.description,
        *synonyms(tool.name),
        *params,
        *(p.get("description", "") for p in params.values()),
    ]
    return " ".join(parts)


def synonyms(name: str) -> tuple[str, ...]:
    if not name.startswith(engine.PREFIX):
        return ()
    return SYNONYMS.get(name.removeprefix(engine.PREFIX).split("_")[0], ())
