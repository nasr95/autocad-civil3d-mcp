"""Start-page file tools, grading and levels, stakeout, materials and land subdivision."""

_PLOTS = {
    "plots": ("strings", "Handles of the closed plot outlines"),
    "layer_in": ("string", "Or: take every closed polyline on this layer"),
}
_PARCELS = {
    "parcels": ("strings", "Handles of the parcel outlines"),
    "layer_in": ("string", "Or: take every closed polyline on this layer"),
}
_FRONTS = {
    "front_lines": ("strings", "Handles of the kerb or street lines the plots face", True),
    "tolerance": (
        "number",
        "A side counts as a front if it is this close to the nearest side (default 0.5)",
    ),
}
_STAKE = {
    "handles": (
        "strings",
        "Objects to set out: polylines, lines, arcs, circles (centre), points, blocks, feature lines, COGO points",
    ),
    "points": ("points", "Or extra points typed directly"),
    "interval": ("number", "Also a point every this distance along lines"),
    "offset": ("number", "Shift points sideways from their line: + right, - left"),
    "surface": ("string", "Take levels from this surface (usually the design surface)"),
    "ground_surface": ("string", "Existing ground surface, to get fill(+) / cut(-)"),
    "baseline": ("string", "Alignment or line: adds station and offset (+ right)"),
    "start_number": ("integer", "First point number (default 1)"),
    "description": ("string", "Description for all points (default: parcel number or layer)"),
}

TOOLS = {
    "doc.list": ("List the drawings open in Civil 3D. Works on the Start page too.", {}),
    "doc.open": (
        "Open a drawing file by its full path (works on the Start page, no clicking needed). If it is "
        "already open it is brought to the front.",
        {
            "path": ("string", "Full path of a .dwg, .dwt or .dws file", True),
            "read_only": ("boolean", "Open read-only"),
        },
    ),
    "doc.new": (
        "Start a new drawing (works on the Start page). Default: the Civil 3D metric template if found.",
        {"template": ("string", "Full path of a .dwt template")},
    ),
    "doc.activate": (
        "Switch to another open drawing.",
        {"name": ("string", "File name or full path", True)},
    ),
    "grading.check": (
        "Check slopes of a surface inside an outline: min/avg/max, area by slope band, and the worst "
        "places steeper than max_slope or flatter than min_slope. Percent values.",
        {
            "surface": ("string", "Surface name or handle", True),
            "boundary": ("string", "Closed outline handle (default: the surface's extents)"),
            "max_slope": ("number", "Steepest allowed, percent"),
            "min_slope": ("number", "Flattest allowed for drainage, percent"),
            "spacing": ("number", "Sample grid spacing"),
            "limit": ("integer", "How many worst places to list (default 15)"),
        },
    ),
    "grading.segments": (
        "Slope of each segment of a 3D polyline, feature line or list of points, flagging those "
        "outside limits (walkway, ramp, road long section).",
        {
            "handle": ("string", "3D polyline, line or feature line"),
            "points": ("points", "Or [x, y, z] points"),
            "max_slope": ("number", "Percent"),
            "min_slope": ("number", "Percent"),
        },
    ),
    "grading.set_slope": (
        "Give a 3D polyline, line or feature line one constant slope (percent) or grade it "
        "between a start and end elevation; every vertex gets its level by distance.",
        {
            "handle": ("string", "3D polyline, line or feature line", True),
            "start_elevation": ("number", "Level at the start (default: the current one)"),
            "slope": ("number", "Percent, + rising from the start"),
            "end_elevation": ("number", "Or the level at the far end"),
            "reverse": ("boolean", "Start from the last vertex"),
        },
    ),
    "grading.plot_levels": (
        "Plot levels from the street: FGL = highest kerb in front of the plot + 0.15 rounded up "
        "to 0.05, FFL = FGL + 0.30 (all changeable). Reads only; draw with grading_label_levels.",
        {
            **_PLOTS,
            **_FRONTS,
            "surface": (
                "string",
                "Take kerb levels from this surface instead of the lines' own elevations",
            ),
            "above_kerb": ("number", "FGL above the highest kerb (default 0.15)"),
            "round_to": ("number", "Round FGL up to this step (default 0.05)"),
            "ffl_above_fgl": ("number", "FFL above FGL (default 0.30)"),
            "spacing": ("number", "Sampling step along the front (default 0.5)"),
        },
    ),
    "grading.label_levels": (
        "Write FGL/FFL labels on the plan.",
        {
            "levels": ("array", "List of {x, y, fgl, ffl}, e.g. from grading_plot_levels", True),
            "text_height": ("number", "Text height"),
            "layer": ("string", "Default GRADE-LEVELS"),
        },
    ),
    "grading.pad_volume": (
        "Quick cut and fill of flat pads on plots against existing ground, and the pad level "
        "where cut balances fill.",
        {
            **_PLOTS,
            "surface": ("string", "Existing ground surface", True),
            "elevation": ("number", "One pad level for all (default: each plot's balanced level)"),
            "elevations": ("numbers", "Or one level per plot, same order as plots"),
            "spacing": ("number", "Grid spacing (default 1)"),
            "shrink": ("number", "Compaction factor on cut, e.g. 0.9 (default 1)"),
        },
    ),
    "stakeout.points": (
        "Setting-out list: point number, E, N, level, station/offset and cut/fill from drawing objects.",
        {**_STAKE, "limit": ("integer", "Max points to return (default 300)")},
    ),
    "stakeout.export": (
        "Write the setting-out points to a CSV file for the total station or GPS.",
        {
            "path": ("string", "Full path ending in .csv or .txt", True),
            **_STAKE,
            "format": ("string", "PNEZD (default) or PENZD"),
            "header": ("boolean", "Write a header line (default true)"),
            "blank": ("string", "What to write for an unknown value (default -)"),
            "overwrite": ("boolean", "Replace an existing file"),
        },
    ),
    "stakeout.cogo": (
        "Add the setting-out points to the drawing as COGO points.",
        {**_STAKE, "layer": ("string", "Layer for the points")},
    ),
    "material.list": ("The paving and landscape material library (editable, no prices).", {}),
    "material.set": (
        "Add, change or remove a material in the library.",
        {
            "code": ("string", "Short code, e.g. INT60", True),
            "name_en": ("string", "English name"),
            "name_ar": ("string", "Arabic name"),
            "kind": ("string", "area or linear"),
            "color": ("integer", "AutoCAD colour index 1-255"),
            "pattern": ("string", "Hatch pattern"),
            "scale": ("number", "Hatch scale in a metre drawing"),
            "thickness_m": ("number", "Layer thickness in metres (0 = unknown)"),
            "density_t_m3": ("number", "t/m3 (0 = unknown)"),
            "remove": ("boolean", "Delete it"),
        },
    ),
    "material.apply": (
        "Apply a material: hatch closed outlines on layer MAT-<code>, or move lines (kerbs) to it.",
        {
            "code": ("string", "Material code", True),
            "boundaries": ("strings", "Handles of closed outlines (area) or lines (linear)", True),
            "scale": ("number", "Override the hatch scale"),
            "angle": ("number", "Hatch angle, degrees"),
        },
    ),
    "material.takeoff": (
        "Quantities of the applied materials: area, length, volume and weight where known.",
        {
            "codes": ("strings", "Only these materials"),
            "thickness_m": ("object", 'Thickness per code in metres, e.g. {"BASE": 0.15}'),
        },
    ),
    "subdivision.split": (
        "Split a block outline into numbered parcels along its street side: by parcel count, "
        "frontage width or target area, one row or two back-to-back rows.",
        {
            "block": ("string", "Closed polyline of the block", True),
            "front_point": ("point", "A point near the street side of the block", True),
            "by": ("string", "count, width or area (default: whichever you give)"),
            "count": ("integer", "Parcels per row"),
            "width": ("number", "Frontage width"),
            "area": ("number", "Target parcel area"),
            "equal": ("string", "With count: area (default) or width"),
            "remainder": ("string", "distribute (default), last or separate"),
            "min_width": ("number", "With remainder=last: smaller leftovers join the last parcel"),
            "rows": ("integer", "1 or 2"),
            "depth": ("number", "Depth of the front row (default: equal areas)"),
            "angle": ("number", "Skew of side lines from square to the street, degrees"),
            "reverse": ("boolean", "Number from the other end"),
            "prefix": ("string", "Default P-"),
            "start_number": ("integer", "First number"),
            "layer": ("string", "Default PARCELS"),
            "text_layer": ("string", "Layer for labels"),
            "label": ("boolean", "Number and area text (default true)"),
            "text_height": ("number", "Text height"),
        },
    ),
    "subdivision.report": (
        "Areas, side lengths and corner coordinates of parcels, with overlap and gap checks.",
        {**_PARCELS, "block": ("string", "The block outline, to check nothing is left uncovered")},
    ),
    "subdivision.tables": (
        "Draw the parcel area table and the corner coordinate table, and number the corners.",
        {
            **_PARCELS,
            "position": ("point", "Where to place the first table", True),
            "kind": ("string", "areas, coordinates or both (default)"),
            "lang": ("string", "ar (default) or en"),
            "title": ("string", "Title of the area table"),
            "text_height": ("number", "Text height"),
            "text_style": ("string", "Text style (use a TrueType one for Arabic)"),
            "number_corners": ("boolean", "Write corner numbers on the plan (default true)"),
            "layer": ("string", "Default PARCEL-TABLES"),
        },
    ),
    "subdivision.dimensions": (
        "Write every parcel side length on the plan (shared sides once).",
        {
            **_PARCELS,
            "text_height": ("number", "Text height"),
            "offset": ("number", "Distance inside the side"),
            "decimals": ("integer", "Default 2"),
            "layer": ("string", "Default PARCEL-DIMS"),
        },
    ),
    "subdivision.setbacks": (
        "Building envelope of each parcel from front, side and rear setbacks, with coverage %.",
        {
            **_PARCELS,
            **_FRONTS,
            "front": ("number", "Front setback", True),
            "side": ("number", "Side setback", True),
            "rear": ("number", "Rear setback", True),
            "draw": ("boolean", "Draw the envelopes (default true)"),
            "layer": ("string", "Default SETBACKS"),
        },
    ),
}

# Answered by the MCP server itself.
LOCAL_TOOLS = {
    "app.launch": (
        "Start Civil 3D (when it is not running), optionally opening a drawing. Then wait about a minute "
        "and call system_ping.",
        {"path": ("string", "Full path of a .dwg or .dwt to open")},
    ),
    "grading.ramp": (
        "Ramp length, landings and slope for a height difference (defaults follow ADA 2010: max 1:12, "
        "max rise 0.76 m per run; check the Saudi Building Code for the project).",
        {
            "rise": ("number", "Height difference in metres", True),
            "slope": ("number", "Percent (default 8.33)"),
            "max_run_rise": ("number", "Default 0.76"),
            "landing": ("number", "Landing length (default 1.5)"),
        },
    ),
    "grading.stairs": (
        "Number of risers, riser, tread and total run for a height difference, using 2R + T comfort rule.",
        {
            "rise": ("number", "Height difference in metres", True),
            "max_riser": ("number", "Default 0.15 (outdoor)"),
            "tread": ("number", "Default: from 2R+T=0.63"),
            "risers_per_flight": ("integer", "Landing after this many risers (default 12)"),
            "landing": ("number", "Landing length (default 1.5)"),
        },
    ),
}
