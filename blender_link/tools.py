"""The ``blender_*`` tools. Each asks the add-on for one command (``addon/commands.py``)."""

from __future__ import annotations

import asyncio
import base64
import inspect
import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any, Literal, NamedTuple

from fastmcp import Context
from fastmcp.tools import Tool
from fastmcp.tools.tool import ToolResult
from fastmcp.utilities.types import Image
from mcp.types import TextContent, ToolAnnotations
from pydantic import Field

from engineering.errors import InvalidArgsError
from security import validate_path

from . import bridge

PACK = "blender"

Point = Annotated[list[float], Field(min_length=3, max_length=3)]
Names = Annotated[list[str], Field(min_length=1, max_length=500)]
Colour = Annotated[str, Field(description="Like #C8B89A", pattern=r"^#?[0-9A-Fa-f]{6}$")]
MODELS = (".glb", ".gltf", ".fbx", ".obj", ".stl", ".usd", ".usdz")


async def _ask(command: str, timeout: float = 60.0, **args) -> dict:
    """Arguments left out stay out, so the add-on's own defaults hold."""
    given = {key: value for key, value in args.items() if value is not None}
    return {"ok": True, **await asyncio.to_thread(bridge.call, command, given, timeout)}


async def _status(ctx: Context) -> dict:
    """The Blender that is open and linked: version, file, scene, camera and the drawing's origin.

    Call it first. `instances` has more than one row when several Blenders are open.
    """
    found = await asyncio.to_thread(bridge.instances)
    if not found:
        raise bridge.not_here()
    return {"ok": True, "instances": found}


async def _plan_import(
    ctx: Context,
    name: Annotated[
        str | None, "Name of the plan in Blender; the drawing's own when left out"
    ] = None,
    surface: Annotated[str | None, "Civil 3D surface that gives the ground levels"] = None,
    levels: Annotated[
        list[list[float]] | None,
        Field(description="Spot levels [[x, y, z], ...] instead of a surface", max_length=5000),
    ] = None,
    layers: Annotated[
        dict[str, list[str]] | None,
        "Layers of each class (building, road, paving, plot, green, water, tree), * allowed. Omit to guess",
    ] = None,
    heights: Annotated[dict[str, float] | None, "Building height in metres by layer"] = None,
    default_height: Annotated[float, Field(gt=0, le=1000)] = 6.0,
    unit: Annotated[str | None, "m, cm, mm, ft or in, when the drawing does not say"] = None,
    replace: Annotated[bool, "Renew the plan when it is in the scene already"] = True,
) -> dict:
    """Bring the open AutoCAD or Civil 3D plan into the open Blender scene, at its real levels.

    Ground, buildings, roads, green, water and trees go in one collection, on the drawing's
    coordinates. Run it again after a change in the drawing: only that collection is renewed,
    the rest of the scene stays, and so do the materials given to its buildings. The drawing is
    not changed. Read `omitted`, `assumed_heights`
    and `layers_guessed` as with drawing_export_blender.
    """
    from engineering.blender.export import export_blender
    from engineering.blender.run import staging_folder

    here = (await _status(ctx))["instances"]
    if len(here) > 1:
        await asyncio.to_thread(bridge.call, "status")  # refuses, naming them
    backend = backend_of(ctx)
    if name is None:
        info = await backend.drawing_info()
        name = Path(str(getattr(info, "name", "") or "drawing")).stem
    folder = staging_folder()
    try:
        plan = folder / "plan.blend"
        built = await export_blender(
            backend, str(plan), surface=surface, levels=levels, layers=layers, heights=heights,
            default_height=default_height, unit=unit, program=here[0]["program"],
        )  # fmt: skip
        put = await _ask("plan_import", 180, blend=str(plan), title=name, replace=replace)
    finally:
        await asyncio.to_thread(shutil.rmtree, folder, ignore_errors=True)
    kept = ("layers", "layers_guessed", "ground", "assumed_heights", "omitted", "omitted_total")
    return {**put, **{key: built[key] for key in kept}}


async def _scene_list(
    ctx: Context,
    query: Annotated[str | None, "Part of the name"] = None,
    type: Annotated[str | None, "mesh, light, camera, curve, empty, ..."] = None,
    collection: str | None = None,
    limit: Annotated[int, Field(ge=1, le=1000)] = 100,
) -> dict:
    """List the objects of the Blender scene, with counts by type and the box around them."""
    return await _ask("scene_list", query=query, type=type, collection=collection, limit=limit)


async def _object_info(ctx: Context, names: Names) -> dict:
    """Location, rotation, size, materials and modifiers of Blender objects, by name."""
    return await _ask("object_info", names=names)


async def _look(
    ctx: Context,
    view: Annotated[
        Literal["viewport", "camera"], "What the user sees, or what the scene's camera sees"
    ] = "viewport",
    max_px: Annotated[int, Field(ge=200, le=2000)] = 1000,
) -> ToolResult:
    """A picture of the Blender scene as it stands. Look after a change; it is quick, not a render."""
    found = await _ask("look", view=view, max_px=max_px)
    png = base64.b64decode(found.pop("png"))
    return ToolResult(
        content=[
            Image(data=png, format="png").to_image_content(),
            TextContent(type="text", text=json.dumps(found)),
        ],
        structured_content=found,
    )


async def _object_add(
    ctx: Context,
    kind: Literal["box", "plane", "sphere", "cylinder", "cone"],
    name: str,
    location: Annotated[Point, "Middle of its base, metres"],
    size: Annotated[Point, "Width, depth, height in metres"],
    rotation: Annotated[Point | None, "Degrees about x, y, z"] = None,
    collection: Annotated[str | None, "Made when it is not there"] = None,
) -> dict:
    """Add a simple solid to the Blender scene, standing on its location."""
    if min(size) <= 0 and not (kind == "plane" and min(size[:2]) > 0):
        raise InvalidArgsError("size: every length is above 0")
    return await _ask(
        "object_add", kind=kind, name=name, location=location, size=size, rotation=rotation,
        collection=collection,
    )  # fmt: skip


async def _object_transform(
    ctx: Context,
    names: Names,
    move: Annotated[Point | None, "Shift by x, y, z metres"] = None,
    location: Annotated[Point | None, "New place, for one object"] = None,
    rotation: Annotated[Point | None, "New rotation, degrees about x, y, z"] = None,
    scale: Annotated[Point | None, "New scale factors"] = None,
) -> dict:
    """Move, turn or scale Blender objects by name."""
    return await _ask(
        "object_transform",
        names=names,
        move=move,
        location=location,
        rotation=rotation,
        scale=scale,
    )


async def _object_delete(ctx: Context, names: Names) -> dict:
    """Delete Blender objects by name: all of them, or none when a name is unknown."""
    return await _ask("object_delete", names=names)


async def _material_set(
    ctx: Context,
    material: Annotated[str, "Name of the material; made when it is not there"],
    names: Annotated[list[str] | None, "Objects by name"] = None,
    layer: Annotated[
        str | None, "Or every object that came from this drawing layer, * allowed"
    ] = None,
    part: Annotated[Literal["all", "walls", "roof"], "Of a building of the plan"] = "all",
    colour: Colour | None = None,
    roughness: Annotated[float | None, Field(ge=0, le=1)] = None,
    metallic: Annotated[float | None, Field(ge=0, le=1)] = None,
    opacity: Annotated[float | None, Field(ge=0, le=1)] = None,
    glow: Annotated[float | None, Field(description="Emission strength", ge=0, le=1000)] = None,
) -> dict:
    """Give Blender objects a material and set its colour and finish.

    An existing material of that name is changed everywhere it is used.
    """
    return await _ask(
        "material_set", material=material, names=names, layer=layer, part=part, colour=colour,
        roughness=roughness, metallic=metallic, opacity=opacity, glow=glow,
    )  # fmt: skip


async def _light_set(
    ctx: Context,
    azimuth: Annotated[float | None, Field(description="Of the sun, degrees clockwise from north", ge=0, le=360)] = None,
    elevation: Annotated[float | None, Field(description="Of the sun, degrees above the horizon", ge=-5, le=90)] = None,
    strength: Annotated[float | None, Field(ge=0, le=100)] = None,
    colour: Colour | None = None,
    sky: Annotated[Colour | None, "Colour of the sky"] = None,
    sky_strength: Annotated[float | None, Field(ge=0, le=20)] = None,
) -> dict:  # fmt: skip
    """Set the sun and the sky of the Blender scene."""
    return await _ask(
        "light_set", azimuth=azimuth, elevation=elevation, strength=strength, colour=colour,
        sky=sky, sky_strength=sky_strength,
    )  # fmt: skip


async def _camera_set(
    ctx: Context,
    location: Point | None = None,
    target: Annotated[Point | None, "Point it looks at"] = None,
    lens: Annotated[float | None, Field(description="mm", ge=5, le=500)] = None,
    frame: Annotated[
        list[str] | None, "Stand back until these objects fit; [] is the whole scene"
    ] = None,
    name: Annotated[str | None, "Another camera than the scene's own"] = None,
) -> dict:
    """Place the camera of the Blender scene, or have it frame objects."""
    return await _ask(
        "camera_set", location=location, target=target, lens=lens, frame=frame, name=name
    )


async def _import_file(
    ctx: Context,
    path: Annotated[
        str, "A .glb, .gltf, .fbx, .obj, .stl, .ply, .usd or .usdz file on this computer"
    ],
    collection: Annotated[str | None, "Put it here; made when it is not there"] = None,
    location: Annotated[Point | None, "Shift it by this"] = None,
) -> dict:
    """Bring a 3D model file into the open Blender scene."""
    source = validate_path(path)
    if source.suffix.lower() not in (*MODELS, ".ply"):
        raise InvalidArgsError(f"path: the file ends in none of {[*MODELS, '.ply']}")
    if not source.is_file():
        raise FileNotFoundError(f"File not found: {source}")
    return await _ask(
        "import_file", 300, path=str(source), collection=collection, location=location
    )


async def _export(
    ctx: Context,
    path: Annotated[str, "File to write: .glb, .gltf, .fbx, .obj, .stl, .usd or .usdz"],
    names: Annotated[list[str] | None, "Only these objects and their children"] = None,
) -> dict:
    """Save the Blender scene, or some of its objects, as a 3D model file for another program."""
    target = validate_path(path, allow_write=True, kinds=MODELS)
    return await _ask("export_file", 300, path=str(target), names=names)


async def _render(
    ctx: Context,
    path: Annotated[str, ".png file to write"],
    width: Annotated[int, Field(ge=64, le=7680)] = 1920,
    height: Annotated[int, Field(ge=64, le=7680)] = 1080,
    samples: Annotated[int, Field(description="Cycles only", ge=1, le=4096)] = 64,
    engine: Annotated[
        Literal["cycles", "eevee", "workbench"] | None, "The scene's own when left out"
    ] = None,
    timeout_s: Annotated[int, Field(ge=10, le=3600)] = 600,
) -> dict:
    """Render the scene through its camera to a picture. Blender does not respond until it is done."""
    target = validate_path(path, allow_write=True, kinds=(".png",))
    return await _ask(
        "render", timeout_s, path=str(target), width=width, height=height, samples=samples,
        engine=engine,
    )  # fmt: skip


async def _save(
    ctx: Context, path: Annotated[str | None, ".blend file; the scene's own when left out"] = None
) -> dict:
    """Save the open Blender scene."""
    target = validate_path(path, allow_write=True, kinds=(".blend",)) if path else None
    return await _ask("save", 120, path=str(target) if target else None)


async def _undo(ctx: Context, steps: Annotated[int, Field(ge=1, le=50)] = 1) -> dict:
    """Take back the last steps in Blender: one per change made through these tools, or the user's own."""
    return await _ask("undo", steps=steps)


async def _run_code(
    ctx: Context,
    code: Annotated[str, Field(description="Python; `bpy` is imported", max_length=200_000)],
    timeout_s: Annotated[int, Field(ge=5, le=3600)] = 120,
) -> dict:
    """Run Python in the open Blender, for what no other tool does. Returns what it printed.

    Refused until the user allows it in Blender (3D View, sidebar N, CAD link). Code can do
    anything Blender can, files included, so say what it does before running it.
    """
    return await _ask("run_code", timeout_s, code=code)


def backend_of(ctx: Context):
    """The session's CAD backend; the server puts its own function here when it adds the tools."""
    raise RuntimeError("the blender tools are not registered")


class LinkTool(NamedTuple):
    name: str
    run: Callable[..., Any]
    cost: str
    synonyms: tuple[str, ...]


TOOLS = (
    LinkTool("blender_status", _status, "read", ("is blender open", "blender connection")),
    LinkTool("blender_plan_import", _plan_import, "mutate", ("send the drawing to blender", "plan to open blender", "live link to blender",)),
    LinkTool("blender_scene_list", _scene_list, "read", ("list blender objects", "blender scene")),
    LinkTool("blender_object_info", _object_info, "read", ("blender object size",)),
    LinkTool("blender_look", _look, "read", ("blender screenshot", "see the blender viewport",)),
    LinkTool("blender_object_add", _object_add, "mutate", ("add a box in blender", "blender primitive")),
    LinkTool("blender_object_transform", _object_transform, "mutate", ("move rotate scale in blender",)),
    LinkTool("blender_object_delete", _object_delete, "destructive", ("remove blender objects",)),
    LinkTool("blender_material_set", _material_set, "mutate", ("blender material colour", "paint the buildings",)),
    LinkTool("blender_light_set", _light_set, "mutate", ("sun position in blender", "blender lighting",)),
    LinkTool("blender_camera_set", _camera_set, "mutate", ("blender camera", "frame the scene",)),
    LinkTool("blender_import_file", _import_file, "mutate", ("import glb fbx obj into blender",)),
    LinkTool("blender_export", _export, "mutate", ("export glb fbx from blender",)),
    LinkTool("blender_render", _render, "mutate", ("render the blender scene",)),
    LinkTool("blender_save", _save, "mutate", ("save the blender file",)),
    LinkTool("blender_undo", _undo, "mutate", ("undo in blender",)),
    LinkTool("blender_run_code", _run_code, "escape", ("run python in blender", "bpy script")),
)  # fmt: skip


def as_tool(spec: LinkTool) -> Tool:
    text = inspect.getdoc(spec.run)
    title = spec.name.removeprefix("blender_").replace("_", " ").title()
    return Tool.from_function(
        spec.run,
        name=spec.name,
        description=text,
        annotations=ToolAnnotations(
            title=f"Blender {title}",
            readOnlyHint=spec.cost == "read",
            destructiveHint=spec.cost in ("destructive", "escape"),
            openWorldHint=False,
        ),
        tags={PACK},
        meta={"cad": {"summary": text.split("\n")[0][:160], "cost": spec.cost}},
    )
