"""Run by Blender, never by the server:

    blender -b --factory-startup -P build_scene.py -- scene.json out.blend [preview.png]

Builds the ground, the painted plan, the buildings and the trees of ``scene.py``'s data, with
simple materials, a sun and a camera, and saves the file. Each building keeps the handle and the
layer of its outline as custom properties. Uses only what Blender ships (bpy, numpy).
"""

import json
import math
import sys

import bpy
import numpy as np
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1 :]
with open(ARGS[0], encoding="utf-8") as stream:
    DATA = json.load(stream)
GROUND = DATA["ground"]
WIDTH, DEPTH = DATA["size"]
SPAN = max(WIDTH, DEPTH)

COLOURS = {
    "land": (0.62, 0.52, 0.38),
    "green": (0.16, 0.30, 0.08),
    "paving": (0.52, 0.48, 0.42),
    "plot": (0.66, 0.58, 0.45),
    "road": (0.055, 0.057, 0.062),
    "water": (0.03, 0.20, 0.28),
}
TEXTURE = 4096


def collection(name):
    made = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(made)
    return made


def material(name, colour, roughness=0.8):
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    made.diffuse_color = (*colour, 1)
    # by type: node names are translated in a localised Blender
    shader = next(n for n in made.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Base Color"].default_value = (*colour, 1)
    shader.inputs["Roughness"].default_value = roughness
    return made, shader


def add(name, mesh, into, location=(0, 0, 0)):
    made = bpy.data.objects.new(name, mesh)
    made.location = location
    into.objects.link(made)
    return made


def level(x, y):
    rows = GROUND["z"]
    if not rows:
        return 0.0
    u = min(max((x - GROUND["x0"]) / GROUND["step"], 0.0), len(rows[0]) - 1.001)
    v = min(max((y - GROUND["y0"]) / GROUND["step"], 0.0), len(rows) - 1.001)
    i, j = int(u), int(v)
    p, q = u - i, v - j
    low = rows[j][i] * (1 - p) + rows[j][i + 1] * p
    high = rows[j + 1][i] * (1 - p) + rows[j + 1][i + 1] * p
    return low * (1 - q) + high * q


def painted_plan():
    """The flat classes as one picture: even-odd scan lines, so holes stay open."""
    scale = TEXTURE / SPAN
    wide, high = max(1, round(WIDTH * scale)), max(1, round(DEPTH * scale))
    picture = np.empty((high, wide, 4), np.float32)
    picture[:] = (*COLOURS["land"], 1)
    for shape in DATA["shapes"]:  # in the drawing's own order
        kind = shape["class"]
        if kind in COLOURS:
            edges = []
            for ring in [shape["ring"], *shape.get("holes", [])]:
                pts = [((x + WIDTH / 2) * scale, (y + DEPTH / 2) * scale) for x, y in ring]
                edges += zip(pts, pts[1:] + pts[:1], strict=True)
            low = max(0, int(min(min(a[1], b[1]) for a, b in edges)))
            top = min(high, int(max(max(a[1], b[1]) for a, b in edges)) + 1)
            for row in range(low, top):
                y = row + 0.5
                cuts = sorted(
                    a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                    for a, b in edges
                    if (a[1] > y) != (b[1] > y)
                )
                for start, stop in zip(cuts[::2], cuts[1::2], strict=True):
                    picture[row, max(0, round(start)) : max(0, round(stop)), :3] = COLOURS[kind]
    image = bpy.data.images.new("plan", wide, high, float_buffer=False)
    # the numbers above are light; the picture file holds display values
    picture[..., :3] = np.where(
        picture[..., :3] <= 0.0031308,
        picture[..., :3] * 12.92,
        1.055 * picture[..., :3] ** (1 / 2.4) - 0.055,
    )
    image.pixels.foreach_set(picture.ravel())
    image.update()
    image.pack()
    return image


def build_ground(into):
    rows = GROUND["z"]
    if rows:
        columns, lines, step = len(rows[0]), len(rows), GROUND["step"]
    else:
        columns, lines, step = 2, 2, None
    verts, uvs = [], []
    for j in range(lines):
        for i in range(columns):
            x = min(GROUND["x0"] + i * step, WIDTH / 2) if step else (i - 0.5) * WIDTH
            y = min(GROUND["y0"] + j * step, DEPTH / 2) if step else (j - 0.5) * DEPTH
            verts.append((x, y, level(x, y)))
            uvs.append((x / WIDTH + 0.5, y / DEPTH + 0.5))
    faces = [
        (j * columns + i, j * columns + i + 1, (j + 1) * columns + i + 1, (j + 1) * columns + i)
        for j in range(lines - 1)
        for i in range(columns - 1)
    ]
    mesh = bpy.data.meshes.new("ground")
    mesh.from_pydata(verts, [], faces)
    layer = mesh.uv_layers.new(name="plan")
    for loop in mesh.loops:
        layer.data[loop.index].uv = uvs[loop.vertex_index]
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    made, shader = material("ground", COLOURS["land"], 0.9)
    texture = made.node_tree.nodes.new("ShaderNodeTexImage")
    texture.image = painted_plan()
    made.node_tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    mesh.materials.append(made)
    add("ground", mesh, into)


def build_buildings(into):
    walls, _ = material("walls", (0.74, 0.66, 0.54), 0.8)
    roof, _ = material("roof", (0.82, 0.79, 0.73), 0.9)
    for shape in DATA["shapes"]:
        if shape["class"] != "building":
            continue
        # a curve fills an outline with holes, however it is shaped
        curve = bpy.data.curves.new("outline", "CURVE")
        curve.dimensions = "2D"
        curve.fill_mode = "BOTH"
        curve.extrude = (shape["base"] + shape["height"] - shape["foot"]) / 2
        for ring in [shape["ring"], *shape.get("holes", [])]:
            line = curve.splines.new("POLY")
            line.points.add(len(ring) - 1)
            line.use_cyclic_u = True
            for point, (x, y) in zip(line.points, ring, strict=True):
                point.co = (x, y, 0, 1)
        temporary = bpy.data.objects.new("temporary", curve)
        mesh = bpy.data.meshes.new_from_object(temporary)
        bpy.data.objects.remove(temporary)
        bpy.data.curves.remove(curve)
        mesh.materials.clear()
        mesh.materials.append(walls)
        mesh.materials.append(roof)
        for face in mesh.polygons:
            face.use_smooth = False
            face.material_index = int(abs(face.normal.z) > 0.7)
        made = add(
            f"building {shape['handle']}",
            mesh,
            into,
            (0, 0, (shape["foot"] + shape["base"] + shape["height"]) / 2),
        )
        made["handle"], made["layer"] = shape["handle"], shape["layer"]
        made["floor_level"] = round(shape["base"] + GROUND["datum"], 3)


def build_trees(into):
    if not DATA["trees"]:
        return
    leaf, _ = material("leaves", (0.10, 0.22, 0.05), 0.7)
    bark, _ = material("bark", (0.16, 0.10, 0.06), 0.9)
    verts, faces, kinds = [], [], []

    def rings(profile, sides, kind):
        start = len(verts)
        for radius, z in profile:
            for k in range(sides):
                turn = 2 * math.pi * k / sides
                verts.append((radius * math.cos(turn), radius * math.sin(turn), z))
        for r in range(len(profile) - 1):
            for k in range(sides):
                a, b = start + r * sides + k, start + r * sides + (k + 1) % sides
                faces.append((a, b, b + sides, a + sides))
                kinds.append(kind)

    rings([(0.07, 0), (0.05, 1.0)], 6, 1)
    rings([(0.05, 0.7), (0.75, 1.0), (1.0, 1.5), (0.8, 2.05), (0.05, 2.35)], 10, 0)
    mesh = bpy.data.meshes.new("tree")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(leaf)
    mesh.materials.append(bark)
    mesh.polygons.foreach_set("material_index", kinds)
    for n, tree in enumerate(DATA["trees"]):
        made = add(f"tree {tree['handle']}", mesh, into, (*tree["p"], tree["z"]))
        made.scale = (tree["r"],) * 3
        made.rotation_euler.z = n * 2.4
        made["handle"] = tree["handle"]


def light_and_camera():
    scene = bpy.context.scene
    world = bpy.data.worlds.new("sky")
    scene.world = world
    world.use_nodes = True
    sky = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    sky.inputs["Color"].default_value = (0.55, 0.70, 0.95, 1)
    sky.inputs["Strength"].default_value = 0.55
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy, sun.angle, sun.color = 3.6, math.radians(1.2), (1.0, 0.93, 0.82)
    lamp = add("sun", sun, scene.collection)
    lamp.rotation_euler = (math.radians(48), 0, math.radians(-38))
    lens = bpy.data.cameras.new("camera")
    lens.lens, lens.clip_end = 40, SPAN * 20
    eye = add("camera", lens, scene.collection)
    middle = Vector((0, 0, level(0, 0)))
    eye.location = middle + Vector((-0.42, -0.88, 0.66)) * SPAN
    eye.rotation_euler = (middle - eye.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = eye


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system, scene.unit_settings.length_unit = "METRIC", "METERS"
scene["origin_x"], scene["origin_y"] = DATA["origin"]
scene["origin_z"], scene["drawing_unit_in_metres"] = GROUND["datum"], DATA["scale"]
build_ground(collection("Ground"))
build_buildings(collection("Buildings"))
build_trees(collection("Trees"))
light_and_camera()
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=ARGS[1], compress=True)
if len(ARGS) > 2:
    render = scene.render
    render.engine = "CYCLES"
    scene.cycles.samples, scene.cycles.use_denoising = 32, True
    render.resolution_x, render.resolution_y = 1280, 720
    render.image_settings.file_format = "PNG"
    render.filepath = ARGS[2]
    bpy.ops.render.render(write_still=True)
counts = {c.name: len(c.objects) for c in scene.collection.children}
print("SCENE " + json.dumps({"blender": bpy.app.version_string, "objects": counts}), flush=True)
