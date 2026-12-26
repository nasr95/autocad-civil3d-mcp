"""The commands of the link, each a plain function on Blender's own data.

The viewport picture drawn off screen and the export settings follow MCP for Blender 2.3.4
(MIT, (c) 2025 Siddharth Ahuja). Angles are degrees, lengths metres (the scene's units).
"""

import base64
import contextlib
import fnmatch
import io
import math
import os
import tempfile
import traceback

import bpy
from mathutils import Euler, Matrix, Vector

from .link import CommandError

STATE = {"code": False, "last": ""}
MAX_TEXT = 20_000


# ── helpers ──────────────────────────────────────────────────────────────────


def _objects(names):
    if not names:
        raise CommandError("give at least one object name")
    missing = [n for n in names if n not in bpy.context.scene.objects]
    if missing:
        raise CommandError(
            f"no object named {missing} in this scene; blender_scene_list shows them"
        )
    return [bpy.context.scene.objects[n] for n in dict.fromkeys(names)]


def _matching(names, layer):
    """The objects named, or those the plan import made from a drawing layer (* allowed)."""
    if bool(names) == bool(layer):
        raise CommandError("give names, or layer")
    if names:
        return _objects(names)
    found = [
        o
        for o in bpy.context.scene.objects
        if fnmatch.fnmatchcase(str(o.get("layer", "")).casefold(), layer.casefold())
        and o.get("layer")
    ]
    if not found:
        raise CommandError(f"no object came from a drawing layer matching {layer!r}")
    return found


def _box(objects):
    points = [
        o.matrix_world @ Vector(c)
        for o in objects
        if o.type not in {"LIGHT", "CAMERA", "SPEAKER"}
        for c in o.bound_box
    ]
    if not points:
        return None
    low = [min(p[i] for p in points) for i in range(3)]
    high = [max(p[i] for p in points) for i in range(3)]
    return [round(v, 4) for v in low], [round(v, 4) for v in high]


def _row(o):
    row = {
        "name": o.name,
        "type": o.type.lower(),
        "location": [round(v, 4) for v in o.matrix_world.translation],
        "collection": o.users_collection[0].name if o.users_collection else None,
        "visible": o.visible_get(),
    }
    if o.get("layer"):
        row["layer"], row["handle"] = o["layer"], o.get("handle")
    return row


def _node(tree, kind):
    """By type: node names are translated in a localised Blender."""
    return next((n for n in tree.nodes if n.type == kind), None)


def _colour(text):
    value = str(text).lstrip("#")
    try:
        parts = [int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    except ValueError:
        parts = []
    if len(value) != 6 or len(parts) != 3:
        raise CommandError(f"colour {text!r} is not of the form #C8B89A")
    # what is written is a display colour; shaders take linear light
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]


def _object_mode():
    active = bpy.context.view_layer.objects.active
    if active and active.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")


def _window():
    """Operators need a window; a timer has none of its own."""
    windows = bpy.context.window_manager.windows
    if not windows:
        return contextlib.nullcontext()
    return bpy.context.temp_override(window=windows[0])


# ── reading ──────────────────────────────────────────────────────────────────


def status():
    scene = bpy.context.scene
    return {
        "blender": bpy.app.version_string,
        "program": bpy.app.binary_path,
        "file": bpy.data.filepath or None,
        "unsaved_changes": bpy.data.is_dirty,
        "scene": scene.name,
        "objects": len(scene.objects),
        "engine": scene.render.engine,
        "camera": scene.camera.name if scene.camera else None,
        "units": scene.unit_settings.system.lower(),
        "drawing_origin": (
            [scene["origin_x"], scene["origin_y"], scene["origin_z"]]
            if "origin_x" in scene
            else None
        ),
        "python_code_allowed": STATE["code"],
    }


def scene_list(query=None, type=None, collection=None, limit=100):
    rows = []
    for o in bpy.context.scene.objects:
        if query and query.casefold() not in o.name.casefold():
            continue
        if type and o.type.lower() != type.lower():
            continue
        if collection and collection not in [c.name for c in o.users_collection]:
            continue
        rows.append(o)
    counts = {}
    for o in rows:
        counts[o.type.lower()] = counts.get(o.type.lower(), 0) + 1
    return {
        "total": len(rows),
        "by_type": counts,
        "box": _box(rows),
        "collections": {c.name: len(c.all_objects) for c in bpy.context.scene.collection.children},
        "objects": [_row(o) for o in rows[:limit]],
        "more": max(0, len(rows) - limit),
    }


def object_info(names):
    rows = []
    for o in _objects(names):
        row = _row(o)
        row["rotation"] = [round(math.degrees(v), 3) for v in o.matrix_world.to_euler()]
        row["scale"] = [round(v, 4) for v in o.scale]
        row["size"] = [round(v, 4) for v in o.dimensions]
        row["box"] = _box([o])
        row["materials"] = [s.material.name for s in o.material_slots if s.material]
        row["modifiers"] = [f"{m.name} ({m.type.lower()})" for m in o.modifiers]
        row["parent"] = o.parent.name if o.parent else None
        if o.type == "MESH":
            row["vertices"], row["faces"] = len(o.data.vertices), len(o.data.polygons)
        if "floor_level" in o:
            row["floor_level"] = o["floor_level"]
        rows.append(row)
    return {"objects": rows}


def look(view="viewport", max_px=1000):
    """The viewport as the user sees it, or what the scene's camera sees, drawn off screen."""
    if bpy.app.background:
        raise CommandError("this Blender has no window; use blender_render")
    import gpu
    import numpy as np

    area = next(
        (
            a
            for w in bpy.context.window_manager.windows
            for a in w.screen.areas
            if a.type == "VIEW_3D"
        ),
        None,
    )
    if area is None:
        raise CommandError("no 3D viewport is open in Blender")
    region = next(r for r in area.regions if r.type == "WINDOW")
    space, scene = area.spaces.active, bpy.context.scene
    if view == "camera":
        if scene.camera is None:
            raise CommandError("the scene has no camera; set one with blender_camera_set")
        ratio = scene.render.resolution_y / scene.render.resolution_x
        wide = max_px if ratio <= 1 else round(max_px / ratio)
        high = max(1, round(wide * ratio))
        seen = scene.camera.matrix_world.normalized().inverted()
        lens = scene.camera.calc_matrix_camera(
            bpy.context.evaluated_depsgraph_get(), x=wide, y=high
        )
    else:
        shrink = min(1.0, max_px / max(region.width, region.height))
        wide, high = max(1, int(region.width * shrink)), max(1, int(region.height * shrink))
        seen, lens = space.region_3d.view_matrix, space.region_3d.window_matrix
    canvas = gpu.types.GPUOffScreen(wide, high)
    try:
        canvas.draw_view3d(
            scene, bpy.context.view_layer, space, region, seen, lens, do_color_management=True
        )
        buffer = canvas.texture_color.read()
    finally:
        canvas.free()
    buffer.dimensions = wide * high * 4
    pixels = np.asarray(buffer, dtype=np.float32) / 255.0
    pixels[3::4] = 1.0
    image = bpy.data.images.new("cad_link_view", wide, high, alpha=True)
    path = os.path.join(tempfile.mkdtemp(prefix="cad_link_"), "view.png")
    try:
        image.pixels.foreach_set(pixels.ravel())
        image.filepath_raw, image.file_format = path, "PNG"
        image.save()
        with open(path, "rb") as stream:
            data = stream.read()
    finally:
        bpy.data.images.remove(image)
        with contextlib.suppress(OSError):
            os.remove(path)
            os.rmdir(os.path.dirname(path))
    return {"view": view, "width": wide, "height": high, "png": base64.b64encode(data).decode()}


def _painted(collection):
    """``(type, handle) -> slots`` of the plan objects whose material somebody changed."""
    found = {}
    for o in collection.all_objects:
        slots = [(s.link, s.material) for s in o.material_slots]
        own = {"walls", "roof", "ground", "leaves", "bark"}
        if o.get("handle") and any(
            m and (held == "OBJECT" or m.name.split(".")[0] not in own) for held, m in slots
        ):
            found[(o.type, o["handle"])] = slots
    return found


# ── changing ─────────────────────────────────────────────────────────────────


def plan_import(blend, title, replace=True):
    """Bring the plan the server built (``blend``) into this scene, in a collection of its own."""
    scene = bpy.context.scene
    top = f"Plan {title}"
    old = next((c for c in scene.collection.children if c.get("cad_link_plan") == title), None)
    if old and not replace:
        raise CommandError(f"the plan {title!r} is here already; replace=true renews it")
    try:
        with bpy.data.libraries.load(blend, link=False) as (source, into):
            into.collections = [
                c for c in source.collections if c in ("Ground", "Buildings", "Trees")
            ]
            into.scenes = source.scenes[:1]
    except (OSError, RuntimeError) as exc:
        raise CommandError(f"this Blender cannot read the plan file: {exc}") from exc
    made = into.scenes[0]
    origin = [made["origin_x"], made["origin_y"], made["origin_z"]]
    if "origin_x" in scene and old is None:
        shift = Vector(
            [
                (origin[i] - scene[k]) * (made["drawing_unit_in_metres"] if i < 2 else 1.0)
                for i, k in enumerate(("origin_x", "origin_y", "origin_z"))
            ]
        )
    else:
        shift = Vector((0, 0, 0))
        for k, v in zip(("origin_x", "origin_y", "origin_z"), origin, strict=True):
            scene[k] = v
        scene["drawing_unit_in_metres"] = made["drawing_unit_in_metres"]
    gone, painted = 0, {}
    if old:
        painted = _painted(old)
        gone = len(old.all_objects)
        for part in list(old.children):
            for o in list(part.objects):
                bpy.data.objects.remove(o)
            bpy.data.collections.remove(part)
        for o in list(old.objects):
            bpy.data.objects.remove(o)
        bpy.data.collections.remove(old)
    holder = bpy.data.collections.new(top)
    holder["cad_link_plan"] = title
    scene.collection.children.link(holder)
    counts = {}
    for part in into.collections:
        for item in (part, *part.objects):  # its name was taken while the old plan stood
            item.name = item.name.split(".")[0]
        holder.children.link(part)
        counts[part.name.split(".")[0].lower()] = len(part.objects)
        for o in part.objects:
            o.location = o.location + shift
    lights = [o for o in scene.objects if o.type == "LIGHT"]
    added = []
    for o in list(made.collection.objects):
        wanted = (o.type == "LIGHT" and not lights) or (o.type == "CAMERA" and not scene.camera)
        if wanted:
            made.collection.objects.unlink(o)
            holder.objects.link(o)
            o.location = o.location + shift
            added.append(o.type.lower())
            if o.type == "CAMERA":
                scene.camera = o
    if made.world and (scene.world is None or not scene.world.use_nodes):
        scene.world = made.world
    kept = 0
    for o in holder.all_objects:
        slots = painted.get((o.type, o.get("handle")))
        if slots and len(slots) == max(1, len(o.material_slots)):
            for slot, (held, look_) in zip(o.material_slots, slots, strict=False):
                slot.link, slot.material = held, look_
            kept += 1
    bpy.data.scenes.remove(made)
    scene.unit_settings.system, scene.unit_settings.length_unit = "METRIC", "METERS"
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.clip_end = max(area.spaces.active.clip_end, 20000)
    bpy.data.orphans_purge(do_recursive=True)
    for library in list(bpy.data.libraries):  # the staged file, gone in a moment
        if os.path.basename(bpy.path.abspath(library.filepath)) == os.path.basename(blend):
            bpy.data.libraries.remove(library)
    bpy.context.view_layer.update()
    return {
        "collection": holder.name,
        "objects": counts,
        "replaced": gone,
        "materials_kept": kept,
        "added": added,
        "box": _box(holder.all_objects),
        "drawing_origin": origin,
    }


def object_add(kind, name, location=(0, 0, 0), size=(1, 1, 1), rotation=(0, 0, 0), collection=None):
    import bmesh

    mesh = bpy.data.meshes.new(name)
    work = bmesh.new()
    if kind == "box":
        bmesh.ops.create_cube(work, size=1.0)
    elif kind == "plane":
        bmesh.ops.create_grid(work, x_segments=1, y_segments=1, size=0.5)
    elif kind == "sphere":
        bmesh.ops.create_uvsphere(work, u_segments=48, v_segments=24, radius=0.5)
    elif kind in ("cylinder", "cone"):
        bmesh.ops.create_cone(
            work, cap_ends=True, segments=48, radius1=0.5,
            radius2=0.5 if kind == "cylinder" else 0.0, depth=1.0,
        )  # fmt: skip
    else:
        work.free()
        bpy.data.meshes.remove(mesh)
        raise CommandError(f"kind {kind!r}: box, plane, sphere, cylinder or cone")
    # the size is in the mesh, so the scale stays 1; it stands on its location
    raise_by = 0.0 if kind == "plane" else 0.5
    bmesh.ops.transform(
        work, verts=work.verts,
        matrix=Matrix.Diagonal((*size, 1)) @ Matrix.Translation((0, 0, raise_by)),
    )  # fmt: skip
    if kind in ("sphere", "cylinder", "cone"):
        for face in work.faces:
            face.smooth = kind == "sphere" or abs(face.normal.z) < 0.99
    work.to_mesh(mesh)
    work.free()
    made = bpy.data.objects.new(name, mesh)
    made.location = location
    made.rotation_euler = [math.radians(v) for v in rotation]
    into = bpy.context.scene.collection
    if collection:
        into = bpy.data.collections.get(collection)
        if into is None or into not in bpy.context.scene.collection.children_recursive:
            into = bpy.data.collections.new(collection)
            bpy.context.scene.collection.children.link(into)
    into.objects.link(made)
    bpy.context.view_layer.update()
    return object_info([made.name])["objects"][0]


def object_transform(names, move=None, location=None, rotation=None, scale=None):
    if move is None and location is None and rotation is None and scale is None:
        raise CommandError("give move, location, rotation or scale")
    found = _objects(names)
    if location is not None and len(found) > 1:
        raise CommandError("location places one object; move shifts several")
    for o in found:
        if location is not None:
            o.location = location
        if move is not None:
            o.location = o.location + Vector(move)
        if rotation is not None:
            o.rotation_mode = "XYZ"
            o.rotation_euler = Euler([math.radians(v) for v in rotation])
        if scale is not None:
            o.scale = scale
    bpy.context.view_layer.update()
    return object_info([o.name for o in found])


def object_delete(names):
    found = _objects(names)
    gone = [o.name for o in found]
    for o in found:
        bpy.data.objects.remove(o, do_unlink=True)
    return {"deleted": gone, "left": len(bpy.context.scene.objects)}


def material_set(
    material, names=None, layer=None, part="all", colour=None, roughness=None, metallic=None,
    opacity=None, glow=None,
):  # fmt: skip
    found = [o for o in _matching(names, layer) if hasattr(o.data, "materials")]
    if not found:
        raise CommandError("none of these objects can carry a material")
    made = bpy.data.materials.get(material)
    new = made is None
    if new:
        made = bpy.data.materials.new(material)
        made.use_nodes = True
    shader = _node(made.node_tree, "BSDF_PRINCIPLED") if made.node_tree else None
    if shader is None:
        raise CommandError(f"the material {material!r} has no Principled shader to set")
    if colour is not None:
        rgb = _colour(colour)
        socket = shader.inputs["Base Color"]
        for link in list(socket.links):
            made.node_tree.links.remove(link)
        socket.default_value = (*rgb, 1)
        made.diffuse_color = (*rgb, 1 if opacity is None else opacity)
    for key, value in (("Roughness", roughness), ("Metallic", metallic), ("Alpha", opacity)):
        if value is not None:
            shader.inputs[key].default_value = value
    if glow is not None:
        shader.inputs["Emission Color"].default_value = shader.inputs["Base Color"].default_value
        shader.inputs["Emission Strength"].default_value = glow
    done, skipped = [], []
    for o in found:
        if part == "all" or not o.material_slots:
            o.data.materials.clear()
            o.data.materials.append(made)
            done.append(o.name)
            continue
        slot = {"walls": 0, "roof": 1}[part]
        if len(o.material_slots) <= slot:
            skipped.append(o.name)
            continue
        # one object's own slot: buildings of other layers share the material
        o.material_slots[slot].link = "OBJECT"
        o.material_slots[slot].material = made
        done.append(o.name)
    return {"material": made.name, "new": new, "objects": len(done), "skipped": skipped[:20]}


def light_set(
    azimuth=None, elevation=None, strength=None, colour=None, sky=None, sky_strength=None
):
    """One sun; ``azimuth`` clockwise from north (+Y), as a survey gives it."""
    scene = bpy.context.scene
    lamp = next((o for o in scene.objects if o.type == "LIGHT" and o.data.type == "SUN"), None)
    if lamp is None:
        data = bpy.data.lights.new("sun", "SUN")
        data.energy, data.angle = 3.5, math.radians(1)
        lamp = bpy.data.objects.new("sun", data)
        scene.collection.objects.link(lamp)
        lamp["azimuth"], lamp["elevation"] = 225.0, 45.0
        azimuth = 225.0 if azimuth is None else azimuth
    if azimuth is not None or elevation is not None:
        a = lamp.get("azimuth", 225.0) if azimuth is None else azimuth
        e = lamp.get("elevation", 45.0) if elevation is None else elevation
        lamp["azimuth"], lamp["elevation"] = float(a), float(e)
        ra, re_ = math.radians(a), math.radians(e)
        towards = Vector(
            (math.sin(ra) * math.cos(re_), math.cos(ra) * math.cos(re_), math.sin(re_))
        )
        lamp.rotation_mode = "XYZ"
        lamp.rotation_euler = towards.to_track_quat("Z", "Y").to_euler()
    if strength is not None:
        lamp.data.energy = strength
    if colour is not None:
        lamp.data.color = _colour(colour)
    if sky is not None or sky_strength is not None:
        if scene.world is None:
            scene.world = bpy.data.worlds.new("sky")
        scene.world.use_nodes = True
        node = _node(scene.world.node_tree, "BACKGROUND")
        if node is None:
            raise CommandError("the world has no Background shader to set")
        if sky is not None:
            for link in list(node.inputs["Color"].links):
                scene.world.node_tree.links.remove(link)
            node.inputs["Color"].default_value = (*_colour(sky), 1)
        if sky_strength is not None:
            node.inputs["Strength"].default_value = sky_strength
    return {
        "sun": lamp.name,
        "azimuth": lamp.get("azimuth"),
        "elevation": lamp.get("elevation"),
        "strength": round(lamp.data.energy, 3),
    }


def camera_set(location=None, target=None, lens=None, frame=None, name=None):
    scene = bpy.context.scene
    eye = scene.camera
    if name:
        eye = scene.objects.get(name)
        if eye is not None and eye.type != "CAMERA":
            raise CommandError(f"{name!r} is a {eye.type.lower()}, not a camera")
    new = eye is None
    if new:
        eye = bpy.data.objects.new(name or "camera", bpy.data.cameras.new(name or "camera"))
        scene.collection.objects.link(eye)
        eye.data.clip_end = 20000
        eye.location = (30, -30, 20)
    if lens is not None:
        eye.data.lens = lens
    scene.camera = eye
    if frame is not None:
        found = _objects(frame) if frame else list(scene.objects)
        box = _box(found)
        if box is None:
            raise CommandError("nothing to frame")
        low, high = Vector(box[0]), Vector(box[1])
        middle, radius = (low + high) / 2, max((high - low).length / 2, 0.5)
        ratio = scene.render.resolution_y / scene.render.resolution_x
        wide = eye.data.angle_x
        tall = 2 * math.atan(math.tan(wide / 2) * min(1.0, ratio))
        from_ = Vector(location) - middle if location is not None else Vector((-0.42, -0.88, 0.62))
        if from_.length == 0:
            from_ = Vector((0, -1, 0.5))
        eye.location = middle + from_.normalized() * (radius / math.sin(min(wide, tall) / 2))
        target = target if target is not None else middle
        eye.data.clip_end = max(eye.data.clip_end, radius * 20)
    elif location is not None:
        eye.location = location
    if target is not None:
        towards = Vector(target) - eye.location
        if towards.length < 1e-6:
            raise CommandError("the camera stands on its target")
        eye.rotation_mode = "XYZ"
        eye.rotation_euler = towards.to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    return {
        "camera": eye.name,
        "new": new,
        "location": [round(v, 3) for v in eye.location],
        "rotation": [round(math.degrees(v), 2) for v in eye.rotation_euler],
        "lens": round(eye.data.lens, 2),
    }


# ── files ────────────────────────────────────────────────────────────────────

READERS = {
    ".glb": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    ".gltf": lambda p: bpy.ops.import_scene.gltf(filepath=p),
    ".fbx": lambda p: bpy.ops.import_scene.fbx(filepath=p),
    ".obj": lambda p: bpy.ops.wm.obj_import(filepath=p),
    ".stl": lambda p: bpy.ops.wm.stl_import(filepath=p),
    ".ply": lambda p: bpy.ops.wm.ply_import(filepath=p),
    ".usd": lambda p: bpy.ops.wm.usd_import(filepath=p),
    ".usdz": lambda p: bpy.ops.wm.usd_import(filepath=p),
}


def import_file(path, collection=None, location=None):
    read = READERS.get(os.path.splitext(path)[1].lower())
    if read is None:
        raise CommandError(f"the file ends in none of {sorted(READERS)}")
    _object_mode()
    scene = bpy.context.scene
    before = set(scene.objects)
    read(path)
    made = [o for o in scene.objects if o not in before]
    if not made:
        raise CommandError("the file had no object in it")
    if collection:
        into = bpy.data.collections.get(collection) or bpy.data.collections.new(collection)
        if into not in scene.collection.children_recursive:
            scene.collection.children.link(into)
        for o in made:
            for old in list(o.users_collection):
                old.objects.unlink(o)
            into.objects.link(o)
    if location is not None:
        for o in made:
            if o.parent not in made:
                o.location = o.location + Vector(location)
    bpy.context.view_layer.update()
    return {"objects": [o.name for o in made[:100]], "count": len(made), "box": _box(made)}


def export_file(path, names=None):
    kind = os.path.splitext(path)[1].lower()
    _object_mode()
    if names:
        found = [o for n in _objects(names) for o in (n, *n.children_recursive)]
        for o in bpy.context.view_layer.objects:
            o.select_set(False)
        for o in found:
            o.select_set(True)
    some = bool(names)
    if kind in (".glb", ".gltf"):
        bpy.ops.export_scene.gltf(
            filepath=path, export_format="GLB" if kind == ".glb" else "GLTF_SEPARATE",
            use_selection=some, use_active_scene=True, export_apply=True, export_yup=True,
        )  # fmt: skip
    elif kind == ".fbx":
        bpy.ops.export_scene.fbx(
            filepath=path, use_selection=some, apply_unit_scale=True, path_mode="COPY",
            embed_textures=True,
        )  # fmt: skip
    elif kind == ".obj":
        bpy.ops.wm.obj_export(filepath=path, export_selected_objects=some)
    elif kind == ".stl":
        bpy.ops.wm.stl_export(filepath=path, export_selected_objects=some)
    elif kind in (".usd", ".usdz"):
        bpy.ops.wm.usd_export(filepath=path, selected_objects_only=some)
    else:
        raise CommandError("the file must end in .glb, .gltf, .fbx, .obj, .stl, .usd or .usdz")
    return {"path": path, "bytes": os.path.getsize(path)}


def render(path, width=1920, height=1080, samples=64, engine=None):
    scene = bpy.context.scene
    if scene.camera is None:
        raise CommandError("the scene has no camera; set one with blender_camera_set")
    r = scene.render
    was = (
        r.engine, r.filepath, r.resolution_x, r.resolution_y, r.resolution_percentage,
        r.image_settings.file_format, r.image_settings.color_mode, r.use_file_extension,
    )  # fmt: skip
    cycles = (
        (scene.cycles.samples, scene.cycles.use_denoising) if hasattr(scene, "cycles") else None
    )
    try:
        if engine:
            wanted = {"cycles": "CYCLES", "eevee": None, "workbench": "BLENDER_WORKBENCH"}[engine]
            if wanted is None:  # its identifier changed twice between 4.1 and 5.0
                for wanted in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
                    with contextlib.suppress(TypeError):
                        r.engine = wanted
                        break
            else:
                r.engine = wanted
        if r.engine == "CYCLES":
            scene.cycles.samples, scene.cycles.use_denoising = samples, True
        r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
        r.image_settings.file_format, r.image_settings.color_mode = "PNG", "RGBA"
        r.use_file_extension, r.filepath = False, path
        used = r.engine
        bpy.ops.render.render(write_still=True)
    finally:
        (
            r.engine, r.filepath, r.resolution_x, r.resolution_y, r.resolution_percentage,
            r.image_settings.file_format, r.image_settings.color_mode, r.use_file_extension,
        ) = was  # fmt: skip
        if cycles:
            scene.cycles.samples, scene.cycles.use_denoising = cycles
    if not os.path.isfile(path):
        raise RuntimeError("Blender wrote no picture")
    return {"path": path, "width": width, "height": height, "engine": used.lower()}


def save(path=None):
    if path is None and not bpy.data.filepath:
        raise CommandError("this scene has no file yet; give a path ending in .blend")
    bpy.ops.wm.save_as_mainfile(filepath=path or bpy.data.filepath)
    return {"path": bpy.data.filepath}


def undo(steps=1):
    if bpy.app.background:
        raise CommandError("this Blender has no window, so it keeps no undo steps")
    done = 0
    for _ in range(steps):
        if not bpy.ops.ed.undo.poll():
            break
        bpy.ops.ed.undo()
        done += 1
    return {"undone": done, "objects": len(bpy.context.scene.objects)}


def run_code(code):
    if not STATE["code"]:
        raise CommandError(
            "Python code is not allowed in this Blender. The user can allow it for this session: "
            "3D View, sidebar (N), CAD link, Allow Python code"
        )
    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said):
            exec(compile(code, "<assistant>", "exec"), {"bpy": bpy, "__name__": "__assistant__"})
    except BaseException as exc:  # SystemExit would close Blender without asking to save
        last = traceback.format_exc().splitlines()[-6:]
        raise CommandError(
            f"{type(exc).__name__}: {exc}\n" + "\n".join(last) + f"\n{said.getvalue()[-2000:]}"
        ) from None
    text = said.getvalue()
    return {"output": text[:MAX_TEXT], "cut": len(text) > MAX_TEXT}


READING = {
    "status": status,
    "scene_list": scene_list,
    "object_info": object_info,
    "look": look,
    "export_file": export_file,
    "render": render,
}
CHANGING = {
    "plan_import": plan_import,
    "object_add": object_add,
    "object_transform": object_transform,
    "object_delete": object_delete,
    "material_set": material_set,
    "light_set": light_set,
    "camera_set": camera_set,
    "import_file": import_file,
    "run_code": run_code,
}
OTHER = {"save": save, "undo": undo}


def run(command, args):
    """One request of the server, on Blender's main thread; a change is one undo step."""
    work = READING.get(command) or CHANGING.get(command) or OTHER.get(command)
    if work is None:
        raise CommandError(f"this add-on has no command {command!r}; its version may be older")
    if command != "status":
        STATE["last"] = command.replace("_", " ")
    with _window():
        result = work(**args)
        if command in CHANGING and not bpy.app.background:
            bpy.ops.ed.undo_push(message=f"CAD link: {command.replace('_', ' ')}")
    return result
