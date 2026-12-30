"""Render extra showcase views of the final posed official Slifer model.

Run:
  blender.exe -b slifer_dl_model.blend --python render_dl_views.py -- [close|side|storm|all]
"""
import bpy
import math
import os
import sys
from mathutils import Vector

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
OUT_DIR = os.path.join(ROOT, "renders")
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["all"]
MODE = argv[0] if argv else "all"

scene = bpy.context.scene
rig = bpy.data.objects["Slifer_Rig"]

# bounds of the model collection
dg = bpy.context.evaluated_depsgraph_get()
mins = Vector((1e9, 1e9, 1e9)); maxs = Vector((-1e9, -1e9, -1e9))
for o in bpy.data.collections["SLIFER_DL_MODEL"].objects:
    if o.type != "MESH":
        continue
    oe = o.evaluated_get(dg)
    for c in oe.bound_box:
        w = oe.matrix_world @ Vector(c)
        mins.x = min(mins.x, w.x); mins.y = min(mins.y, w.y); mins.z = min(mins.z, w.z)
        maxs.x = max(maxs.x, w.x); maxs.y = max(maxs.y, w.y); maxs.z = max(maxs.z, w.z)
center = (mins + maxs) / 2
size = maxs - mins
print("MODEL_BOUNDS", tuple(round(v, 2) for v in mins), tuple(round(v, 2) for v in maxs))

scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.resolution_percentage = 100


def new_cam(name, loc, target, lens):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cam = bpy.data.objects.new(name, cd)
    scene.collection.objects.link(cam)
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return cam


def render(name, cam, res, samples):
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.filepath = os.path.join(OUT_DIR, name)
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


if MODE in ("close", "all"):
    head = rig.matrix_world @ rig.pose.bones["head"].head
    target = Vector((head.x + 0.1, head.y - 0.1, head.z + 0.05))
    cam = new_cam("CAM_CLOSE_STUDIO", target + Vector((1.9, -5.2, 0.35)), target, 62)
    render("dl_final_close.png", cam, (1600, 1200), 112)

if MODE in ("side", "all"):
    dist = 14.5
    target = Vector((center.x, center.y, center.z - 0.1))
    cam = new_cam("CAM_SIDE_STUDIO", target + Vector((-dist * 0.66, -dist * 0.72, 1.2)), target, 50)
    render("dl_final_side.png", cam, (1600, 1200), 112)

if MODE in ("storm", "all"):
    # dark thunder-god stage reusing the same model
    world = scene.world
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.004, 0.007, 0.018, 1)
    bg.inputs["Strength"].default_value = 0.55
    wall = bpy.data.objects.get("STUDIO_WALL")
    if wall:
        wall.hide_render = True
    floor = bpy.data.objects.get("STUDIO_FLOOR")
    if floor:
        fm = floor.data.materials[0].node_tree.nodes["Principled BSDF"]
        fm.inputs["Base Color"].default_value = (0.008, 0.012, 0.022, 1)
        fm.inputs["Roughness"].default_value = 0.16
    for n in ("STUDIO_KEY", "STUDIO_FILL", "STUDIO_TOP", "STUDIO_RIM"):
        o = bpy.data.objects.get(n)
        if o:
            o.hide_render = True

    def area(name, loc, energy, size_, color, target):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy; data.shape = "DISK"; data.size = size_; data.color = color
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = loc
        obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return obj

    tz = center.z
    area("STORM_KEY", (-5.5, -9.5, 7.5), 1750, 6.0, (1.0, 0.74, 0.56), (center.x, 0, tz))
    area("STORM_FRONT", (1.5, -10.0, 3.2), 520, 5.0, (0.85, 0.90, 1.0), (center.x, 0, tz + 0.6))
    area("STORM_BLUE_L", (-8, 3.5, 7.5), 3800, 6.0, (0.22, 0.42, 1.0), (center.x, 0.3, tz + 0.6))
    area("STORM_BLUE_R", (8, 3.0, 6.5), 3200, 6.0, (0.30, 0.40, 1.0), (center.x, 0.3, tz))
    area("STORM_VIOLET", (0, 5.5, 9.0), 2400, 7.0, (0.55, 0.28, 1.0), (center.x, 0.5, tz + 0.5))
    area("STORM_UNDER", (center.x, -3.0, 0.4), 180, 4.0, (1.0, 0.22, 0.15), (center.x, 0.2, tz))

    # simple emissive lightning arcs behind the dragon (decorative curves)
    def bolt(name, pts, bevel=0.02):
        cu = bpy.data.curves.new(name, "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = bevel
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for i, p in enumerate(pts):
            sp.points[i].co = (p[0], p[1], p[2], 1)
        ob = bpy.data.objects.new(name, cu)
        scene.collection.objects.link(ob)
        mat = bpy.data.materials.new(name + "_MAT")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (0.16, 0.36, 1.0, 1)
        em.inputs["Strength"].default_value = 14.0
        nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
        ob.data.materials.append(mat)
        return ob

    # lightning curves disabled: the emissive zig-zags read as flat white lines and
    # distract from the model; the dark blue stage + rim lights carry the mood alone.
    # bolt("BOLT_A", [(-5.0, 5.6, 5.4), (-4.6, 5.6, 4.7), (-4.9, 5.6, 4.2), (-4.2, 5.6, 3.3), (-4.5, 5.6, 2.7), (-3.9, 5.6, 1.9)])
    # bolt("BOLT_A2", [(-4.6, 5.6, 4.7), (-4.0, 5.6, 4.9), (-3.7, 5.6, 4.5)], bevel=0.012)
    # bolt("BOLT_B", [(4.7, 5.8, 5.7), (4.3, 5.8, 5.0), (4.7, 5.8, 4.5), (4.0, 5.8, 3.5), (4.4, 5.8, 3.0), (3.7, 5.8, 2.2)])
    # bolt("BOLT_B2", [(4.3, 5.8, 5.0), (3.8, 5.8, 5.2), (3.4, 5.8, 4.8)], bevel=0.012)
    # bolt("BOLT_C", [(1.4, 6.0, 6.1), (0.9, 6.0, 5.5), (1.3, 6.0, 5.0), (0.7, 6.0, 4.3)], bevel=0.012)

    dist = max(size.z * 1.45, size.x * 1.48) + 1.2
    target = Vector((center.x, center.y, center.z + 0.15))
    cam = new_cam("CAM_STORM", Vector((center.x + dist * 0.11, center.y - dist, center.z + 0.3)), target, 50)
    render("dl_final_storm.png", cam, (1920, 1080), 128)