"""Basic Civil 3D tools over Civil 3D's own COM interface: ``civil_*``.

They need no plugin, so they are what Civil 3D 2013 to 2025 has beside the core tools (the plugin is built for 2026
and 2027 only). Every function named ``_do_*`` runs on the COM backend's thread and gets a ``Civil``: the bound
document and Civil 3D's view of it. ``TOOLS`` lists them for ``server.py``, which registers them.
"""

from __future__ import annotations

import inspect
import re
from collections.abc import Callable
from functools import partial
from typing import Annotated, Any, Literal, NamedTuple

from fastmcp import Context
from fastmcp.tools.base import Tool
from mcp.types import ToolAnnotations
from pydantic import Field

from backends.capability import UnsupportedCapabilityError
from engineering.errors import InvalidArgsError

#: The pack of these tools in ``TOOL_PACKS``.
PACK = "civil3d_com"

#: AutoCAD release (``Application.Version``) -> version suffix of Civil 3D's COM classes.
#: 13.8 and 13.9 were read from installed releases, the older ones from Autodesk's forums.
COM_VERSIONS = {
    (19, 0): "10.0", (19, 1): "10.3", (20, 0): "10.4", (20, 1): "10.5", (21, 0): "11.0", (22, 0): "12.0",
    (23, 0): "13.0", (23, 1): "13.2", (24, 0): "13.3", (24, 1): "13.4", (24, 2): "13.5", (24, 3): "13.6",
    (25, 0): "13.7", (25, 1): "13.8", (26, 0): "13.9",
}  # fmt: skip

_SURFACE_TYPES = {1: "grid", 2: "tin", 3: "grid_volume", 4: "tin_volume"}
_PROFILE_TYPES = {1: "existing_ground", 2: "finished_ground", 3: "superimposed"}
_BOUNDARY_TYPES = {"show": 1, "hide": 2, "outer": 4, "data_clip": 8}
_TANGENT = 1
#: Stations are reported rounded, so a reported end station may lie this far past the real one.
_STATION_ROUNDING = 1e-3

Point2 = Annotated[list[float], Field(min_length=2, max_length=2)]
Point3 = Annotated[list[float], Field(min_length=3, max_length=3)]
Limit = Annotated[int, Field(ge=1, le=5000)]


def com_version(acad_version: str) -> str:
    """``"24.3s (LMS Tech)"`` -> ``"13.6"``."""
    found = re.match(r"\s*(\d+)\.(\d+)", str(acad_version))
    version = COM_VERSIONS.get((int(found[1]), int(found[2]))) if found else None
    if version is None:
        raise RuntimeError(
            f"AutoCAD release {acad_version} is not one these tools know (Civil 3D 2013 to 2027)"
        )
    return version


class Civil:
    """Civil 3D's side of the bound drawing. Made and used on the COM thread only."""

    def __init__(self, app: Any, doc: Any):
        self.app, self.doc = app, doc
        self.version = com_version(app.Version)
        try:
            civil = app.GetInterfaceObject(f"AeccXUiLand.AeccApplication.{self.version}")
            active = civil.ActiveDocument
            self.db = active.Database
        except Exception as exc:
            raise RuntimeError(
                "Civil 3D did not answer. These tools need Civil 3D, not plain AutoCAD "
                f"(asked for AeccXUiLand.AeccApplication.{self.version}: {exc})"
            ) from exc
        if active.FullName != doc.FullName or active.Name != doc.Name:
            raise RuntimeError("Civil 3D's active drawing is not the drawing of this session")

    def new(self, name: str) -> Any:
        return self.app.GetInterfaceObject(f"AeccXLand.{name}.{self.version}")

    def surface(self, name: str) -> Any:
        return _named(self.db.Surfaces, name, "surface")

    def tin(self, name: str) -> Any:
        surface = self.surface(name)
        if surface.Type != 2:
            raise ValueError(f"{name!r} is a {_SURFACE_TYPES.get(surface.Type)} surface, not a TIN")
        return surface

    def alignments(self) -> list[Any]:
        """The alignments of no site, then those of each site."""
        found = list(_items(self.db.AlignmentsSiteless))
        for site in _items(self.db.Sites):
            found.extend(_items(site.Alignments))
        return found

    def alignment(self, name: str) -> Any:
        return _pick(self.alignments(), name, "alignment")

    def entity(self, handle: str) -> Any:
        from backends.com_backend import _handle_to_object

        return _handle_to_object(self.doc, handle)

    def layer(self, name: str | None) -> str:
        if not name:
            return self.doc.ActiveLayer.Name
        self.doc.Layers.Add(name)  # answers the existing one when there is one
        return name


def _items(collection: Any):
    return (collection.Item(i) for i in range(collection.Count))


def _pick(items: list[Any], name: str, what: str) -> Any:
    for item in items:
        if item.Name.casefold() == name.casefold():
            return item
    names = ", ".join(item.Name for item in items[:20]) or "none"
    raise ValueError(f"no {what} named {name!r}. In the drawing: {names}")


def _named(collection: Any, name: str, what: str) -> Any:
    return _pick(list(_items(collection)), name, what)


def _free(items: list[Any], name: str, what: str) -> None:
    if not name.strip():
        raise ValueError(f"the {what} needs a name")
    if any(item.Name.casefold() == name.casefold() for item in items):
        raise ValueError(f"{what} {name!r} is already in the drawing")


def _style(collection: Any, name: str | None, what: str) -> str:
    """The style asked for, or the drawing's first one."""
    if name:
        return _named(collection, name, what).Name
    if not collection.Count:
        raise ValueError(f"the drawing has no {what}; start from a Civil 3D template")
    return collection.Item(0).Name


def _doubles(values) -> Any:
    from backends.com_backend import _av

    return _av(list(values))


def _two_answers(target: Any, method: str, first: float, second: float) -> tuple[float, float]:
    """Call a method that takes two numbers and answers two more through its arguments."""
    import pythoncom

    number, answer = (pythoncom.VT_R8, 1), (pythoncom.VT_BYREF | pythoncom.VT_R8, 2)
    ole = target._oleobj_
    return ole.InvokeTypes(
        ole.GetIDsOfNames(method),
        0,
        pythoncom.DISPATCH_METHOD,
        (pythoncom.VT_EMPTY, 0),
        (number, number, answer, answer),
        float(first),
        float(second),
        0.0,
        0.0,
    )


def _objects(items: list[Any]) -> Any:
    import pythoncom
    import win32com.client

    return win32com.client.VARIANT(pythoncom.VT_ARRAY | pythoncom.VT_DISPATCH, items)


def _r(value: float) -> float:
    return round(float(value), 4)


def _surface_row(surface: Any, full: bool = False) -> dict:
    row = {
        "name": surface.Name, "handle": surface.Handle, "layer": surface.Layer,
        "type": _SURFACE_TYPES.get(surface.Type, str(surface.Type)),
    }  # fmt: skip
    if not full:
        return row
    row |= {"style": surface.StyleName, "description": surface.Description}
    stats = surface.Statistics
    points = row["points"] = stats.NumberOfPoints
    if points:
        for key, attribute in {
            "min_elevation": "MinElevation", "max_elevation": "MaxElevation", "mean_elevation": "MeanElevation",
            "min_x": "MinX", "min_y": "MinY", "max_x": "MaxX", "max_y": "MaxY",
        }.items():  # fmt: skip
            row[key] = _r(getattr(stats, attribute))
        if row["type"] == "tin":
            row |= {"area_2d": _r(stats.Area2d), "area_3d": _r(stats.Area3d)}
            row["triangles"] = stats.NumberOfTriangles
    if row["type"].endswith("volume"):
        row |= {"base": stats.BottomSurface.Name, "comparison": stats.TopSurface.Name}
        row |= _volumes(stats)
    return row


def _volumes(stats: Any) -> dict:
    cut, fill = _r(stats.CutVolume), _r(stats.FillVolume)
    return {"cut": cut, "fill": fill, "net": _r(fill - cut), "net_is": "fill minus cut"}


def _alignment_row(alignment: Any) -> dict:
    return {
        "name": alignment.Name, "handle": alignment.Handle, "layer": alignment.Layer, "style": alignment.StyleName,
        "length": _r(alignment.Length), "start_station": _r(alignment.StartingStation),
        "end_station": _r(alignment.EndingStation), "profiles": [p.Name for p in _items(alignment.Profiles)],
    }  # fmt: skip


def _profile_row(profile: Any) -> dict:
    return {
        "name": profile.Name, "handle": profile.Handle, "type": _PROFILE_TYPES.get(profile.Type, str(profile.Type)),
        "start_station": _r(profile.StartingStation), "end_station": _r(profile.EndingStation),
        "min_elevation": _r(profile.ElevationMin), "max_elevation": _r(profile.ElevationMax),
    }  # fmt: skip


# --- reading ---------------------------------------------------------------------------------------------------------


def _do_status(c: Civil) -> dict:
    """Check that Civil 3D answers without the plugin, and count the surfaces, alignments, sites and COGO points."""
    return {
        "ok": True, "autocad": str(c.app.Version), "civil_com": c.version, "drawing": c.doc.Name,
        "surfaces": c.db.Surfaces.Count, "alignments": len(c.alignments()), "sites": c.db.Sites.Count,
        "points": c.db.Points.Count, "point_groups": c.db.PointGroups.Count,
    }  # fmt: skip


def _do_styles_list(
    c: Civil,
    kind: Annotated[
        Literal["surface", "alignment", "alignment_label_set", "profile", "point", "parcel"],
        "Which styles to list",
    ],
) -> dict:
    """List the Civil 3D styles of one kind that the drawing holds, for the style arguments of the other tools."""
    collection = getattr(c.db, _STYLES[kind])
    return {"ok": True, "kind": kind, "styles": [style.Name for style in _items(collection)]}


_STYLES = {
    "surface": "SurfaceStyles", "alignment": "AlignmentStyles", "alignment_label_set": "AlignmentLabelStyleSets",
    "profile": "LandProfileStyles", "point": "PointStyles", "parcel": "ParcelStyles",
}  # fmt: skip


def _do_surface_list(c: Civil) -> dict:
    """List the Civil 3D surfaces with their type and layer."""
    return {"ok": True, "surfaces": [_surface_row(s) for s in _items(c.db.Surfaces)]}


def _do_surface_info(c: Civil, name: Annotated[str, "Surface name"]) -> dict:
    """Report one Civil 3D surface: elevations, extents, areas, triangles, and cut and fill of a volume surface."""
    return {"ok": True, **_surface_row(c.surface(name), full=True)}


def _do_surface_elevations(
    c: Civil,
    name: Annotated[str, "Surface name"],
    points: Annotated[
        list[Point2], Field(description="[[x, y], ...]", min_length=1, max_length=2000)
    ],
) -> dict:
    """Read the elevation of a Civil 3D surface at many points. A point outside the surface answers null."""
    import pythoncom

    surface, rows, outside = c.surface(name), [], 0
    if not surface.Statistics.NumberOfPoints:
        raise ValueError(f"surface {name!r} has no points yet")
    for x, y in points:
        try:
            z = _r(surface.FindElevationAtXY(x, y))
        except pythoncom.com_error as exc:
            if exc.args[0] != _DISP_E_EXCEPTION:  # AutoCAD busy or gone is not "outside"
                raise
            z, outside = None, outside + 1
        rows.append({"x": x, "y": y, "z": z})
    return {"ok": True, "surface": surface.Name, "points": rows, "outside": outside}


#: What a method that ran and refused answers with.
_DISP_E_EXCEPTION = -2147352567


def _do_alignment_list(c: Civil) -> dict:
    """List the Civil 3D alignments with length, stations and the names of their profiles."""
    return {"ok": True, "alignments": [_alignment_row(a) for a in c.alignments()]}


def _do_alignment_station_offset(
    c: Civil,
    name: Annotated[str, "Alignment name"],
    points: Annotated[
        list[Point2], Field(description="[[x, y], ...]", min_length=1, max_length=2000)
    ],
) -> dict:
    """Read the station and offset of points along a Civil 3D alignment. A positive offset is to the right."""
    alignment, rows = c.alignment(name), []
    for x, y in points:
        station, offset = _two_answers(alignment, "StationOffset", x, y)
        rows.append({"x": x, "y": y, "station": _r(station), "offset": _r(offset)})
    return {"ok": True, "alignment": alignment.Name, "points": rows}


def _do_alignment_points(
    c: Civil,
    name: Annotated[str, "Alignment name"],
    interval: Annotated[float, Field(description="Distance between stations", gt=0)],
    offset: Annotated[float, "Distance from the alignment, positive to the right"] = 0.0,
) -> dict:
    """Get coordinates along a Civil 3D alignment at an interval, for setting out. The end station is included."""
    alignment = c.alignment(name)
    start, end = alignment.StartingStation, alignment.EndingStation
    if (end - start) / interval > 5000:
        raise ValueError("more than 5000 points; use a larger interval")
    stations, i = [], 0
    while start + i * interval < end - 1e-6:
        stations.append(start + i * interval)
        i += 1
    rows = []
    for station in [*stations, end]:
        x, y = _two_answers(alignment, "PointLocation", station, offset)
        rows.append({"station": _r(station), "x": _r(x), "y": _r(y)})
    return {"ok": True, "alignment": alignment.Name, "offset": offset, "points": rows}


def _do_profile_info(
    c: Civil,
    alignment: Annotated[str, "Alignment name"],
    profile: Annotated[
        str | None, "Profile name; empty lists all profiles of the alignment"
    ] = None,
    stations: Annotated[
        list[float] | None, Field(description="Stations to read the elevation at", max_length=2000)
    ] = None,
) -> dict:
    """Report the profiles of a Civil 3D alignment, or one profile with its elevations at given stations."""
    profiles = list(_items(c.alignment(alignment).Profiles))
    if not profile:
        if stations:
            raise ValueError("name the profile to read elevations from")
        return {"ok": True, "alignment": alignment, "profiles": [_profile_row(p) for p in profiles]}
    chosen = _pick(profiles, profile, "profile")
    row = {"ok": True, "alignment": alignment, **_profile_row(chosen)}
    if stations:
        low, high = chosen.StartingStation, chosen.EndingStation
        wrong = [
            s for s in stations if not low - _STATION_ROUNDING <= s <= high + _STATION_ROUNDING
        ]
        if wrong:
            raise ValueError(f"stations outside {_r(low)} to {_r(high)}: {wrong[:10]}")
        row["elevations"] = [
            {"station": s, "z": _r(chosen.ElevationAt(min(max(s, low), high)))} for s in stations
        ]
    return row


def _do_points_list(
    c: Civil,
    start: Annotated[int, Field(description="How many points to skip", ge=0)] = 0,
    limit: Limit = 200,
) -> dict:
    """List the Civil 3D COGO points: number, coordinates, elevation and description."""
    points = c.db.Points
    total, rows = points.Count, []
    for i in range(start, min(total, start + limit)):
        p = points.Item(i)
        rows.append(
            {
                "number": p.Number,
                "x": _r(p.Easting),
                "y": _r(p.Northing),
                "z": _r(p.Elevation),
                "description": p.RawDescription,
            }  # fmt: skip
        )
    return {"ok": True, "total": total, "points": rows, "truncated": start + len(rows) < total}


def _do_parcel_list(c: Civil) -> dict:
    """List the Civil 3D parcels of every site with area and perimeter."""
    rows = [
        {
            "site": site.Name,
            "name": parcel.Name,
            "number": parcel.Number,
            "area": _r(parcel.Statistics.Area),
            "perimeter": _r(parcel.Statistics.Perimeter),
        }  # fmt: skip
        for site in _items(c.db.Sites)
        for parcel in _items(site.Parcels)
    ]
    return {
        "ok": True,
        "count": len(rows),
        "total_area": _r(sum(r["area"] for r in rows)),
        "parcels": rows,
    }


# --- writing ---------------------------------------------------------------------------------------------------------


def _add_points(surface: Any, points: list[list[float]]) -> None:
    surface.AddPointMultiple(_doubles(v for point in points for v in point))


def _do_surface_create(
    c: Civil,
    name: Annotated[str, "Name of the new surface"],
    points: Annotated[
        list[Point3] | None, Field(description="[[x, y, z], ...], at least 3", max_length=20000)
    ] = None,
    style: Annotated[str | None, "Surface style; empty uses the drawing's first one"] = None,
    layer: Annotated[str | None, "Layer; empty uses the current one"] = None,
    description: str = "",
) -> dict:
    """Create a Civil 3D TIN surface, from points when they are given."""
    _free(list(_items(c.db.Surfaces)), name, "surface")
    if points and len(points) < 3:
        raise ValueError("a surface needs at least 3 points")
    data = c.new("AeccTinCreationData")
    data.Style = _style(c.db.SurfaceStyles, style, "surface style")
    data.Name, data.Description = name, description
    data.Layer = data.BaseLayer = c.layer(layer)
    surface = c.db.Surfaces.AddTinSurface(data)
    if points:
        _add_points(surface, points)
    return {"ok": True, **_surface_row(surface, full=True)}


def _do_surface_add_data(
    c: Civil,
    name: Annotated[str, "TIN surface name"],
    points: Annotated[
        list[Point3] | None, Field(description="[[x, y, z], ...]", max_length=20000)
    ] = None,
    breaklines: Annotated[
        list[str] | None, "Handles of lines or 3D polylines at their true levels"
    ] = None,
    contours: Annotated[list[str] | None, "Handles of contour polylines at their elevation"] = None,
    point_groups: Annotated[list[str] | None, "Names of COGO point groups"] = None,
    boundary: Annotated[str | None, "Handle of a closed polyline"] = None,
    boundary_type: Literal["outer", "hide", "show", "data_clip"] = "outer",
    chord_height: Annotated[float, Field(description="Accuracy along curves", gt=0)] = 0.1,
    description: str = "Added by MCP",
) -> dict:
    """Add points, breaklines, contours, point groups or a boundary to a Civil 3D TIN surface, then rebuild it."""
    if not any((points, breaklines, contours, point_groups, boundary)):
        raise ValueError("give points, breaklines, contours, point_groups or a boundary")
    surface = c.tin(name)
    # Everything named is looked up before the surface changes.
    lines = [c.entity(h) for h in breaklines or ()]
    curves = [c.entity(h) for h in contours or ()]
    groups = [_named(c.db.PointGroups, g, "point group") for g in point_groups or ()]
    edge = c.entity(boundary) if boundary else None
    if points:
        _add_points(surface, points)
    if lines:
        surface.Breaklines.AddStandardBreakline(_objects(lines), description, chord_height)
    if curves:
        # weeding distance and angle, supplementing distance and chord height: Civil 3D's own defaults
        surface.Contours.Add(_objects(curves), description, 15.0, 0.0698, 100.0, chord_height)
    for group in groups:
        surface.PointGroups.Add(group)
    if edge is not None:
        surface.Boundaries.Add(
            edge, description, _BOUNDARY_TYPES[boundary_type], True, chord_height
        )
    surface.Rebuild()
    return {"ok": True, **_surface_row(surface, full=True)}


def _do_volume_surface_create(
    c: Civil,
    name: Annotated[str, "Name of the new volume surface"],
    base: Annotated[str, "Existing ground surface"],
    comparison: Annotated[str, "Design surface"],
    style: Annotated[str | None, "Surface style; empty uses the drawing's first one"] = None,
    layer: Annotated[str | None, "Layer; empty uses the current one"] = None,
) -> dict:
    """Calculate cut and fill between two Civil 3D surfaces by making a TIN volume surface."""
    _free(list(_items(c.db.Surfaces)), name, "surface")
    ground, design = c.tin(base), c.tin(comparison)
    if ground.Name == design.Name:
        raise ValueError("base and comparison are the same surface")
    data = c.new("AeccTinVolumeCreationData")
    data.Style = _style(c.db.SurfaceStyles, style, "surface style")
    data.Name, data.Description = name, f"{design.Name} over {ground.Name}"
    data.Layer = data.BaseLayer = c.layer(layer)
    data.BaseSurface, data.ComparisonSurface = ground, design
    return {"ok": True, **_surface_row(c.db.Surfaces.AddTinVolumeSurface(data), full=True)}


def _do_points_create(
    c: Civil,
    points: Annotated[
        list[Point3], Field(description="[[x, y, z], ...]", min_length=1, max_length=5000)
    ],
    descriptions: Annotated[
        list[str] | None, "One raw description for all points, or one for each"
    ] = None,
) -> dict:
    """Create Civil 3D COGO points with descriptions, numbered by the drawing."""
    texts = descriptions or [""]
    if len(texts) not in (1, len(points)):
        raise ValueError(f"{len(texts)} descriptions for {len(points)} points")
    texts = texts * len(points) if len(texts) == 1 else texts
    numbers = []
    for point, text in zip(points, texts, strict=True):
        added = c.db.Points.Add(_doubles(point))
        if text:
            added.RawDescription = text
        numbers.append(added.Number)
    return {"ok": True, "created": len(numbers), "numbers": numbers}


def _do_alignment_from_polyline(
    c: Civil,
    name: Annotated[str, "Name of the new alignment"],
    handle: Annotated[str, "Handle of a lightweight polyline"],
    style: Annotated[str | None, "Alignment style; empty uses the drawing's first one"] = None,
    label_set: Annotated[str | None, "Label set; empty uses the drawing's first one"] = None,
    layer: Annotated[str | None, "Layer; empty uses the current one"] = None,
    add_curves: Annotated[bool, "Put a curve at each corner"] = False,
    erase_polyline: Annotated[bool, "Remove the polyline afterwards"] = False,
) -> dict:
    """Create a Civil 3D alignment, such as a road centreline, from a polyline."""
    _free(c.alignments(), name, "alignment")
    polyline = c.entity(handle)
    if polyline.ObjectName != "AcDbPolyline":
        raise ValueError(f"{handle} is {polyline.ObjectName}, not a lightweight polyline")
    alignment = c.db.AlignmentsSiteless.AddFromPolylineEx(
        name,
        c.layer(layer),
        polyline,
        _style(c.db.AlignmentStyles, style, "alignment style"),
        _style(c.db.AlignmentLabelStyleSets, label_set, "alignment label set"),
        add_curves,
        erase_polyline,
    )
    return {"ok": True, **_alignment_row(alignment)}


def _do_profile_from_surface(
    c: Civil,
    name: Annotated[str, "Name of the new profile"],
    alignment: Annotated[str, "Alignment name"],
    surface: Annotated[str, "Surface name"],
    style: Annotated[str | None, "Profile style; empty uses the drawing's first one"] = None,
    layer: Annotated[str | None, "Layer; empty uses the current one"] = None,
) -> dict:
    """Create the ground profile of a Civil 3D alignment by sampling a surface along all of it."""
    axis = c.alignment(alignment)
    _free(list(_items(axis.Profiles)), name, "profile")
    ground = c.surface(surface)
    made = axis.Profiles.AddFromSurface(
        name,
        1,
        _style(c.db.LandProfileStyles, style, "profile style"),
        ground.Name,
        axis.StartingStation,
        axis.EndingStation,
        c.layer(layer),
    )
    return {"ok": True, "alignment": axis.Name, **_profile_row(made)}


def _do_profile_create(
    c: Civil,
    name: Annotated[str, "Name of the new profile"],
    alignment: Annotated[str, "Alignment name"],
    pvis: Annotated[
        list[Point2], Field(description="[[station, elevation], ...]", min_length=2, max_length=500)
    ],
    style: Annotated[str | None, "Profile style; empty uses the drawing's first one"] = None,
) -> dict:
    """Create a design profile of a Civil 3D alignment from stations and elevations, without vertical curves."""
    axis = c.alignment(alignment)
    _free(list(_items(axis.Profiles)), name, "profile")
    ordered = sorted(pvis)
    low, high = axis.StartingStation, axis.EndingStation
    if ordered[0][0] < low - _STATION_ROUNDING or ordered[-1][0] > high + _STATION_ROUNDING:
        raise ValueError(f"stations must be between {_r(low)} and {_r(high)}")
    if any(b[0] - a[0] < 1e-6 for a, b in zip(ordered, ordered[1:], strict=False)):
        raise ValueError("two PVIs have the same station")
    made = axis.Profiles.Add(name, 2, _style(c.db.LandProfileStyles, style, "profile style"))
    for station, elevation in ordered:
        made.PVIs.Add(min(max(station, low), high), elevation, _TANGENT, 0.0, 0.0)
    return {"ok": True, "alignment": axis.Name, **_profile_row(made)}


class ComTool(NamedTuple):
    name: str
    run: Callable[..., dict]
    cost: str
    synonyms: tuple[str, ...]


TOOLS = (
    ComTool("civil_status", _do_status, "read", ("civil 3d without plugin",)),
    ComTool("civil_styles_list", _do_styles_list, "read", ("civil styles",)),
    ComTool("civil_surface_list", _do_surface_list, "read", ("list terrains",)),
    ComTool("civil_surface_info", _do_surface_info, "read", ("surface statistics",)),
    ComTool("civil_surface_elevations", _do_surface_elevations, "read", ("spot levels",)),
    ComTool("civil_alignment_list", _do_alignment_list, "read", ("list road axes",)),
    ComTool("civil_alignment_station_offset", _do_alignment_station_offset, "read", ("chainage",)),
    ComTool("civil_alignment_points", _do_alignment_points, "read", ("setting out coordinates",)),
    ComTool("civil_profile_info", _do_profile_info, "read", ("long section levels",)),
    ComTool("civil_points_list", _do_points_list, "read", ("survey points",)),
    ComTool("civil_parcel_list", _do_parcel_list, "read", ("plot areas",)),
    ComTool("civil_surface_create", _do_surface_create, "mutate", ("make terrain",)),
    ComTool("civil_surface_add_data", _do_surface_add_data, "mutate", ("breaklines", "surface boundary")),
    ComTool("civil_volume_surface_create", _do_volume_surface_create, "mutate", ("earthwork", "cut and fill")),
    ComTool("civil_points_create", _do_points_create, "mutate", ("add survey points",)),
    ComTool("civil_alignment_from_polyline", _do_alignment_from_polyline, "mutate", ("road axis",)),
    ComTool("civil_profile_from_surface", _do_profile_from_surface, "mutate", ("ground profile", "road profile")),
    ComTool("civil_profile_create", _do_profile_create, "mutate", ("design profile",)),
)  # fmt: skip


def as_tool(spec: ComTool, backend_of: Callable[[Context], Any]) -> Tool:
    """``spec`` as a FastMCP tool: its own parameters without ``c``, run on the session's COM backend."""
    signature = inspect.signature(spec.run, eval_str=True)
    title = spec.name.removeprefix("civil_").replace("_", " ").title()

    async def call(ctx: Context, **arguments) -> dict:
        backend = backend_of(ctx)
        if getattr(backend, "name", None) != "com":
            raise UnsupportedCapabilityError(
                "civil3d",
                f"{spec.name} needs a running Civil 3D; this session edits DXF files without one",
            )
        try:
            return await backend._run(
                partial(on_com_thread, spec.run, undo_step=spec.cost != "read", **arguments)
            )
        except ValueError as exc:
            raise InvalidArgsError(str(exc)) from exc

    context = inspect.Parameter("ctx", inspect.Parameter.KEYWORD_ONLY, annotation=Context)
    own = [
        p.replace(kind=inspect.Parameter.KEYWORD_ONLY)
        for name, p in signature.parameters.items()
        if name != "c"
    ]
    call.__signature__ = inspect.Signature([*own, context], return_annotation=dict)
    call.__annotations__ = {p.name: p.annotation for p in (*own, context)} | {"return": dict}
    read = spec.cost == "read"
    return Tool.from_function(
        call,
        name=spec.name,
        description=inspect.getdoc(spec.run),
        annotations=ToolAnnotations(
            title=f"Civil 3D {title}", readOnlyHint=read, destructiveHint=False, openWorldHint=False
        ),
        tags={PACK},
        meta={"cad": {"summary": inspect.getdoc(spec.run).split(". ")[0][:160], "cost": spec.cost}},
    )


def on_com_thread(function: Callable[..., dict], *, undo_step: bool, **arguments) -> dict:
    """Run one tool on the bound document, a change as one undo step. Called by ``ComBackend._run``."""
    from backends.com_backend import _acad_app, _acad_doc, _regen

    doc = _acad_doc()  # the guard: refuses when the user changed drawings
    civil = Civil(_acad_app(), doc)
    if not undo_step:
        return function(civil, **arguments)
    doc.StartUndoMark()
    try:
        return function(civil, **arguments)
    finally:
        doc.EndUndoMark()
        _regen()  # Civil 3D does not repaint after a change made over COM
