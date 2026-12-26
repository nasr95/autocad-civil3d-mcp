"""A drawing as scene data for Blender: outlines by class, building heights, ground levels.

Pure: a :class:`~engineering.understand.snapshot.Snapshot` in, plain JSON-ready data out, in
metres and moved to a local origin (a survey grid coordinate does not fit a 32-bit float).
Nothing is invented silently: a layer whose class was guessed from its name says so, a height
nobody gave is counted as assumed, and whatever is not used is in ``omitted`` with the reason.
"""

from __future__ import annotations

import fnmatch
import heapq
import math
import re
from collections import Counter

from backends.entity_fields import loop_ring
from engineering.errors import InvalidArgsError
from engineering.understand.snapshot import EntityRecord, Pt, Snapshot

__all__ = [
    "CLASSES",
    "MAX_SHAPES",
    "Ground",
    "build_scene",
    "classify",
    "grid_from_levels",
    "sample_points",
    "set_ground",
]

#: The classes of a scene; ``tree`` is a point with a radius, the others are outlines.
CLASSES = ("building", "road", "paving", "plot", "green", "water", "tree")

#: Words that start a part of a layer name -> class. The first class that matches wins.
_WORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("tree", ("tree", "palm", "plnt", "plant", "شجر", "نخل", "نخيل")),
    ("water", ("water", "lake", "pool", "pond", "بحير", "مياه", "مسبح")),
    ("building", ("bldg", "build", "مبن", "مبان")),
    ("paving", ("walk", "sidewalk", "swlk", "path", "plaza", "pave", "paving", "رصيف", "ارصف", "أرصف", "ممر", "ساح")),
    ("plot", ("plot", "parcel", "قطع")),
    ("road", ("road", "street", "asph", "pvmt", "carriageway", "شارع", "شوارع", "طريق", "طرق", "اسفلت", "أسفلت")),
    ("green", ("green", "park", "lawn", "grass", "land", "lscp", "garden", "حديق", "حدائق", "خضر", "أخضر")),
)  # fmt: skip

#: Words that name a building as often as the land it stands on. They count as buildings only
#: when no layer says "building" outright; otherwise the layer is left out and reported.
_MAYBE_BUILDING = (
    "villa",
    "house",
    "mosque",
    "school",
    "apt",
    "tower",
    "فيل",
    "عمار",
    "مسجد",
    "مدرس",
)

#: Words that mean the layer describes something and is not the thing itself.
_NOT_GEOMETRY = (
    "text",
    "txt",
    "anno",
    "dim",
    "label",
    "tag",
    "cl",
    "center",
    "centre",
    "axis",
    "cntr",
)

#: The most shapes one scene takes; above it Blender's file and the JSON stop being handy.
MAX_SHAPES = 20_000

#: INSUNITS -> metres. 0 (unitless) is missing on purpose: the caller has to say.
_METRES = {1: 0.0254, 2: 0.3048, 4: 0.001, 5: 0.01, 6: 1.0, 7: 1000.0, 14: 0.1, 21: 1200 / 3937}
UNIT_NAMES = {"m": 1.0, "cm": 0.01, "mm": 0.001, "ft": 0.3048, "in": 0.0254}

_ARC_STEP = math.radians(12)


def classify(layer: str) -> str | None:
    """The class a layer's name suggests (``maybe_building`` when it is unclear), or None."""
    parts = [p for p in re.split(r"[^0-9a-z\u0600-\u06ff]+", layer.casefold()) if p]
    if any(part in _NOT_GEOMETRY or part.startswith(("text", "anno", "dim")) for part in parts):
        return None
    for name, words in _WORDS:
        if any(part.startswith(words) for part in parts):
            return name
    return "maybe_building" if any(p.startswith(_MAYBE_BUILDING) for p in parts) else None


def _classes(snap: Snapshot, layers: dict[str, list[str]] | None) -> tuple[dict[str, str], bool]:
    names = sorted({rec.layer for rec in snap.records if rec.space == "Model"})
    if layers is None:
        guess = {n: c for n in names if (c := classify(n))}
        sure = "building" in guess.values()
        for name in [n for n, c in guess.items() if c == "maybe_building"]:
            if sure:
                del guess[name]
            else:
                guess[name] = "building"
        return guess, True
    unknown = sorted(set(layers) - set(CLASSES))
    if unknown:
        raise InvalidArgsError(f"layers: unknown class {unknown}; the classes are {list(CLASSES)}")
    out: dict[str, str] = {}
    for name in CLASSES:
        for pattern in layers.get(name) or []:
            hits = [n for n in names if fnmatch.fnmatchcase(n.casefold(), pattern.casefold())]
            if not hits:
                raise InvalidArgsError(
                    f"layers.{name}: no layer of the model space matches {pattern!r}"
                )
            for hit in hits:
                out.setdefault(hit, name)
    return out, False


def _arc(a: Pt, b: Pt, bulge: float) -> list[Pt]:
    """The points after ``a`` up to and including ``b`` on a polyline arc."""
    sweep = 4 * math.atan(bulge)
    chord = math.dist(a, b)
    if abs(bulge) < 1e-9 or chord == 0:
        return [b]
    radius = chord / 2 / math.sin(abs(sweep) / 2)
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    rise = radius * math.cos(sweep / 2) * (1 if bulge > 0 else -1)
    centre = (mid[0] - (b[1] - a[1]) / chord * rise, mid[1] + (b[0] - a[0]) / chord * rise)
    start = math.atan2(a[1] - centre[1], a[0] - centre[0])
    n = max(1, math.ceil(abs(sweep) / _ARC_STEP))
    turn = [start + sweep * k / n for k in range(1, n)]
    return [
        *((centre[0] + radius * math.cos(t), centre[1] + radius * math.sin(t)) for t in turn),
        b,
    ]


def _outline(points, bulges, closed: bool) -> list[Pt]:
    pts = [tuple(p) for p in points]
    ring = [pts[0]]
    pairs = list(zip(pts, pts[1:], strict=False)) + ([(pts[-1], pts[0])] if closed else [])
    for i, (a, b) in enumerate(pairs):
        ring += _arc(a, b, bulges[i] if i < len(bulges) else 0.0)
    if len(ring) > 1 and math.dist(ring[0], ring[-1]) < 1e-6:
        ring.pop()
    return ring


def _shapes(rec: EntityRecord) -> list[tuple[list[Pt], list[list[Pt]]]]:
    """``(outer ring, holes)`` of a closed entity; empty when it encloses nothing."""
    if rec.type == "CIRCLE" and rec.radius and rec.points:
        x, y = rec.points[0]
        turn = [2 * math.pi * k / 40 for k in range(40)]
        return [([(x + rec.radius * math.cos(t), y + rec.radius * math.sin(t)) for t in turn], [])]
    if rec.type in ("LWPOLYLINE", "POLYLINE") and len(rec.points) > 1:
        same = len(rec.points) > 3 and math.dist(rec.points[0], rec.points[-1]) < 1e-6
        if rec.closed or same:
            ring = _outline(rec.points, rec.bulges, rec.closed)
            return [(ring, [])] if len(ring) > 2 else []
    if rec.type == "HATCH":
        rings = []
        for loop in rec.hatch_loops:
            ring = loop_ring(loop)[0]
            if len(ring) > 1:
                flat = _outline([v[:2] for v in ring], [v[2] for v in ring], True)
                if len(flat) > 2:
                    rings.append((loop[2], flat))
        outer: list[tuple[list[Pt], list[list[Pt]]]] = [
            (ring, []) for depth, ring in rings if depth % 2 == 0
        ]
        for depth, ring in rings:
            host = next((o for o in outer if _inside(o[0], ring[0])), None) if depth % 2 else None
            if host:
                host[1].append(ring)
        return outer
    return []


def _inside(ring: list[Pt], p: Pt) -> bool:
    x, y, hit = p[0], p[1], False
    for a, b in zip(ring, ring[1:] + ring[:1], strict=True):
        if (a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0]:
            hit = not hit
    return hit


def _area(ring: list[Pt]) -> float:
    return (
        abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1], strict=True)))
        / 2
    )


def _tree(rec: EntityRecord) -> tuple[Pt, float | None] | None:
    if rec.type == "CIRCLE" and rec.points:
        return rec.points[0], rec.radius
    if rec.type == "INSERT" and rec.points:
        box = rec.bbox
        return rec.points[0], (min(box[2] - box[0], box[3] - box[1]) / 2 if box else None)
    if rec.type == "POINT" and rec.points:
        return rec.points[0], None
    return None


class Ground:
    """Levels on a grid in local metres; bilinear between them. ``z`` None means a flat ground."""

    def __init__(self, x0: float, y0: float, step: float, z: list[list[float]] | None):
        self.x0, self.y0, self.step, self.z = x0, y0, step, z

    def at(self, x: float, y: float) -> float:
        if not self.z:
            return 0.0
        rows, cols = len(self.z), len(self.z[0])
        u = min(max((x - self.x0) / self.step, 0.0), cols - 1.001)
        v = min(max((y - self.y0) / self.step, 0.0), rows - 1.001)
        i, j = int(u), int(v)
        p, q = u - i, v - j
        low = self.z[j][i] * (1 - p) + self.z[j][i + 1] * p
        high = self.z[j + 1][i] * (1 - p) + self.z[j + 1][i + 1] * p
        return low * (1 - q) + high * q


def sample_points(box: tuple[float, float, float, float], cells: int = 60):
    """``(x0, y0, step, columns, rows)`` of the level grid over ``box`` (any unit)."""
    step = max(box[2] - box[0], box[3] - box[1], 1e-6) / cells
    return (
        box[0],
        box[1],
        step,
        max(2, math.ceil((box[2] - box[0]) / step) + 1),
        max(2, math.ceil((box[3] - box[1]) / step) + 1),
    )


def _height_of(layer: str, heights: dict[str, float] | None) -> float | None:
    for pattern, value in (heights or {}).items():
        if fnmatch.fnmatchcase(layer.casefold(), pattern.casefold()):
            return float(value)
    return None


def _scale(snap: Snapshot, unit: str | None) -> float:
    if unit is not None:
        if unit not in UNIT_NAMES:
            raise InvalidArgsError(f"unit: {unit!r} is not one of {list(UNIT_NAMES)}")
        return UNIT_NAMES[unit]
    if snap.insunits not in _METRES:
        raise InvalidArgsError(
            f"the drawing does not say its unit (INSUNITS {snap.insunits}); pass unit='m', 'mm', "
            "'cm', 'ft' or 'in'"
        )
    return _METRES[snap.insunits]


def build_scene(
    snap: Snapshot,
    *,
    layers: dict[str, list[str]] | None = None,
    heights: dict[str, float] | None = None,
    default_height: float = 6.0,
    unit: str | None = None,
) -> dict:
    """The scene without its ground: ``{classes, guessed, box, scale, origin, shapes, trees, ...}``.

    ``box`` is in drawing units, for the caller to sample levels in; shapes and trees are in
    metres from ``origin``. :func:`set_ground` adds the levels.
    """
    scale = _scale(snap, unit)
    classes, guessed = _classes(snap, layers)
    omitted: Counter = Counter()
    shapes: list[dict] = []
    trees: list[dict] = []
    seen: dict = {}
    assumed = 0
    # outlines before hatches: a building drawn as both is one building
    for place, rec in sorted(enumerate(snap.records), key=lambda r: r[1].type == "HATCH"):
        if rec.space != "Model":
            continue
        kind = classes.get(rec.layer)
        if kind is None:
            unclear = guessed and classify(rec.layer) == "maybe_building"
            reason = (
                "land use or buildings? name it in layers" if unclear else "no class for this layer"
            )
            omitted[(rec.layer, reason)] += 1
            continue
        if not rec.visible or rec.tilted:
            omitted[(rec.layer, "hidden or not in the plan's plane")] += 1
            continue
        if kind == "tree":
            tree = _tree(rec)
            if tree is None:
                omitted[(rec.layer, f"a {rec.type} is not a tree position")] += 1
                continue
            trees.append({"handle": rec.handle, "p": tree[0], "r": tree[1]})
            continue
        found = [s for s in _shapes(rec) if _area(s[0]) > 0]
        if not found:
            omitted[(rec.layer, f"a {rec.type} that encloses no area")] += 1
            continue
        for ring, holes in found:
            xs, ys = [p[0] for p in ring], [p[1] for p in ring]
            size = max(max(xs) - min(xs), max(ys) - min(ys))
            key = (kind, *(round(v / size, 3) for v in (min(xs), min(ys), max(xs), max(ys))))
            key += (round(_area(ring) / size**2, 3),)
            if key in seen:
                omitted[(rec.layer, "the same outline is there already")] += 1
                seen[key]["place"] = max(seen[key]["place"], place)
                continue
            shape = {"class": kind, "layer": rec.layer, "handle": rec.handle, "ring": ring}
            shape["place"] = place  # in the drawing: what comes later lies on top
            if holes:
                shape["holes"] = holes
            if kind == "building":
                height = _height_of(rec.layer, heights)
                assumed += height is None
                shape["height"] = float(default_height if height is None else height)
            shapes.append(shape)
            seen[key] = shape
    shapes.sort(key=lambda s: s["place"])
    for shape in shapes:
        del shape["place"]
    if len(shapes) + len(trees) > MAX_SHAPES:
        raise InvalidArgsError(
            f"{len(shapes) + len(trees)} shapes is over the limit of {MAX_SHAPES}; name fewer layers"
        )
    if not shapes:
        raise InvalidArgsError(
            "nothing to model: no closed outline on a layer it knows as building, road, paving, plot, green or water. "
            "Name the layers, for example layers={'building': ['A-BLDG*'], 'road': ['ROADS']}"
        )
    pts = [p for s in shapes for p in s["ring"]] + [t["p"] for t in trees]
    box = [f(p[i] for p in pts) for f, i in ((min, 0), (min, 1), (max, 0), (max, 1))]
    margin = 0.06 * max(box[2] - box[0], box[3] - box[1])
    box = [box[0] - margin, box[1] - margin, box[2] + margin, box[3] + margin]
    ox, oy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2

    def local(p: Pt) -> list[float]:
        return [round((p[0] - ox) * scale, 4), round((p[1] - oy) * scale, 4)]

    for shape in shapes:
        shape["ring"] = [local(p) for p in shape["ring"]]
        if "holes" in shape:
            shape["holes"] = [[local(p) for p in hole] for hole in shape["holes"]]
    for tree in trees:
        tree["p"] = local(tree["p"])
        radius = (tree["r"] or 0) * scale
        tree["r"] = round(radius, 3) if 0.2 <= radius <= 15 else 2.0
    counts = Counter(s["class"] for s in shapes)
    if trees:
        counts["tree"] = len(trees)
    return {
        "schema": "urban-cad-civil3d-mcp/blender-scene/1",
        "unit": "m",
        "scale": scale,
        "origin": [ox, oy],
        "box": box,
        "size": [round((box[2] - box[0]) * scale, 3), round((box[3] - box[1]) * scale, 3)],
        "layers": classes,
        "guessed": guessed,
        "shapes": shapes,
        "trees": trees,
        "counts": dict(counts),
        "assumed_heights": assumed,
        "omitted": [
            {"layer": layer, "count": n, "reason": reason}
            for (layer, reason), n in sorted(omitted.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
    }


def set_ground(scene: dict, grid: list[list[float | None]] | None, step: float) -> dict:
    """Add the levels (metres, drawing-unit ``step``) and each building's base level.

    ``grid`` None is a flat ground. A cell outside the surface takes its nearest
    known level and is counted.
    """
    scale, box = scene["scale"], scene["box"]
    x0 = (box[0] - scene["origin"][0]) * scale
    y0 = (box[1] - scene["origin"][1]) * scale
    filled = 0
    datum = 0.0
    rows: list[list[float]] | None = None
    if grid is not None:
        known = [
            (i, j, z) for j, row in enumerate(grid) for i, z in enumerate(row) if z is not None
        ]
        if not known:
            raise InvalidArgsError("the surface has no level anywhere under the plan")
        datum = math.floor(min(z for *_, z in known))
        rows = []
        for j, row in enumerate(grid):
            line = []
            for i, z in enumerate(row):
                if z is None:
                    filled += 1
                    z = min(known, key=lambda k: (k[0] - i) ** 2 + (k[1] - j) ** 2)[2]
                line.append(round(z - datum, 4))
            rows.append(line)
    ground = Ground(x0, y0, step * scale, rows)
    scene["ground"] = {
        "x0": round(x0, 4), "y0": round(y0, 4), "step": round(step * scale, 6), "z": rows,
        "datum": datum, "outside_surface": filled,
    }  # fmt: skip
    for shape in scene["shapes"]:
        if shape["class"] == "building":
            levels = [ground.at(*p) for p in shape["ring"]]
            # the floor stands on the highest corner; the walls go down past the lowest
            shape["base"], shape["foot"] = round(max(levels), 4), round(min(levels) - 0.3, 4)
    for tree in scene["trees"]:
        tree["z"] = round(ground.at(*tree["p"]), 4)
    return scene


def _plane_at(near: list[tuple[float, float, float]]) -> float | None:
    """The height at (0, 0) of the plane nearest to ``(dx, dy, z)`` points, close ones first.

    Weighted least squares; None when the points lie on one line and fix no plane.
    """
    sw = sx = sy = sxx = sxy = syy = sz = sxz = syz = 0.0
    for x, y, z in near:
        w = 1 / (x * x + y * y)
        sw, sx, sy, sz = sw + w, sx + w * x, sy + w * y, sz + w * z
        sxx, sxy, syy = sxx + w * x * x, sxy + w * x * y, syy + w * y * y
        sxz, syz = sxz + w * x * z, syz + w * y * z
    minor = sxx * syy - sxy * sxy
    # around the points' own centre: how far they are from lying on one line
    cxx, cxy, cyy = sxx - sx * sx / sw, sxy - sx * sy / sw, syy - sy * sy / sw
    if cxx * cyy - cxy * cxy <= 1e-6 * (cxx + cyy) ** 2:
        return None
    det = sw * minor - sx * (sx * syy - sxy * sy) + sy * (sx * sxy - sxx * sy)
    top = sz * minor - sx * (sxz * syy - sxy * syz) + sy * (sxz * sxy - sxx * syz)
    return top / det


def grid_from_levels(
    levels: list[list[float]], x0: float, y0: float, step: float, columns: int, rows: int
) -> list[list[float]]:
    """Spot levels ``[[x, y, z], ...]`` spread over the grid.

    Each cell takes the plane through its eight nearest levels, so an even slope stays
    even; it never goes above the highest level given or below the lowest.
    """
    low, high = min(p[2] for p in levels), max(p[2] for p in levels)
    out = []
    for j in range(rows):
        line = []
        for i in range(columns):
            x, y = x0 + i * step, y0 + j * step
            near = heapq.nsmallest(
                8,
                ((p[0] - x, p[1] - y, p[2]) for p in levels),
                key=lambda p: p[0] ** 2 + p[1] ** 2,
            )
            if near[0][0] ** 2 + near[0][1] ** 2 < 1e-12:
                line.append(near[0][2])
                continue
            z = _plane_at(near)
            if z is None:
                weights = [1 / (dx * dx + dy * dy) for dx, dy, _ in near]
                z = sum(w * p[2] for w, p in zip(weights, near, strict=True)) / sum(weights)
            line.append(min(max(z, low), high))
        out.append(line)
    return out
