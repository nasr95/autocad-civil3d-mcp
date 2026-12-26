"""``drawing_export_blender``: snapshot -> scene data -> levels -> Blender."""

from __future__ import annotations

import asyncio
import json
import threading
from pathlib import Path

from backends.capability import UnsupportedCapabilityError
from engineering.errors import InvalidArgsError
from engineering.understand.snapshot import take_snapshot

from . import run
from .scene import build_scene, grid_from_levels, sample_points, set_ground

__all__ = ["export_blender"]

#: Points per COM job, so a job stays well inside COM_CALL_TIMEOUT.
_CHUNK = 400


async def _surface_grid(backend, name: str, x0, y0, step, columns, rows) -> list[list]:
    if getattr(backend, "name", None) != "com":
        raise UnsupportedCapabilityError(
            "civil3d",
            "surface= needs the drawing open in Civil 3D; for a DXF file pass levels=[[x, y, z], ...]",
        )
    from functools import partial

    from civil3d.com_tools import _do_surface_elevations, on_com_thread

    points = [[x0 + i * step, y0 + j * step] for j in range(rows) for i in range(columns)]
    found: list = []
    for at in range(0, len(points), _CHUNK):
        try:
            answer = await backend._run(
                partial(
                    on_com_thread,
                    _do_surface_elevations,
                    undo_step=False,
                    name=name,
                    points=points[at : at + _CHUNK],
                )
            )
        except ValueError as exc:
            raise InvalidArgsError(str(exc)) from exc
        found += [row["z"] for row in answer["points"]]
    return [found[j * columns : (j + 1) * columns] for j in range(rows)]


async def export_blender(
    backend,
    output: str,
    *,
    preview: str | None = None,
    surface: str | None = None,
    levels: list[list[float]] | None = None,
    layers: dict[str, list[str]] | None = None,
    heights: dict[str, float] | None = None,
    default_height: float = 6.0,
    unit: str | None = None,
    program: str | None = None,
) -> dict:
    as_data = Path(output).suffix.lower() == ".json"
    if surface and levels:
        raise InvalidArgsError("give surface or levels, not both")
    if preview and as_data:
        raise InvalidArgsError("preview needs a .blend output: Blender renders it")
    if not as_data and not program:  # before the drawing is read: the answer does not depend on it
        exe, why = run.blender_exe()
        if exe is None:
            raise run.refusal(why)
    snap = await take_snapshot(backend)
    scene = build_scene(
        snap, layers=layers, heights=heights, default_height=default_height, unit=unit
    )
    grid, step = None, 1.0
    if surface or levels:
        x0, y0, step, columns, rows = sample_points(scene["box"])
        if surface:
            grid = await _surface_grid(backend, surface, x0, y0, step, columns, rows)
        else:
            if any(len(p) != 3 for p in levels):
                raise InvalidArgsError("levels: every point is [x, y, z]")
            grid = await asyncio.to_thread(grid_from_levels, levels, x0, y0, step, columns, rows)
        grid = [[None if z is None else z * scene["scale"] for z in row] for row in grid]
    set_ground(scene, grid, step)
    result = {
        "ok": True,
        "output": output,
        "counts": scene["counts"],
        "layers": scene["layers"],
        "layers_guessed": scene["guessed"],
        "size_m": scene["size"],
        "origin": scene["origin"],
        "ground": {
            "source": f"surface {surface}" if surface else "levels" if levels else "flat",
            "lowest_m": scene["ground"]["datum"],
            "cells_outside_surface": scene["ground"]["outside_surface"],
        },
        "assumed_heights": scene["assumed_heights"],
        "omitted": scene["omitted"][:20],
        "omitted_total": sum(row["count"] for row in scene["omitted"]),
    }
    if as_data:
        await asyncio.to_thread(
            Path(output).write_text, json.dumps(scene, ensure_ascii=False), encoding="utf-8"
        )
        return result
    stop = threading.Event()
    try:
        built = await asyncio.to_thread(
            run.build_blend, scene, output, preview, cancelled=stop.is_set, program=program
        )
    except asyncio.CancelledError:
        stop.set()
        raise
    result["blender"] = {"version": built["blender"], "seconds": built["seconds"]}
    result["objects"] = built["objects"]
    if preview:
        result["preview"] = preview
    return result
