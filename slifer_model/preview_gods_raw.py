"""Quick raw-pose preview renders for Obelisk / Ra to check orientation and materials.

Usage: blender -b --python preview_gods_raw.py -- obelisk [rotx_deg] [ra]
Renders front / 3q / side into renders/raw_<god>_<view>.png
"""
import bpy
import math
import os
import sys
from mathutils import Vector

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
sys.path.insert(0, ROOT)
import gods_dl_common as gd

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["obelisk"]
which = argv[0]
rotx = float(argv[1]) if len(argv) > 1 else 0.0

arm = gd.load_god(which, rig_name=which.upper() + "_RIG")
arm.rotation_euler = (math.radians(rotx), 0, 0)
bpy.context.view_layer.update()
mins, maxs = gd.evaluated_bbox()
center = (mins + maxs) / 2
size = maxs - mins
print("RAW_BBOX", which, tuple(round(v, 2) for v in mins), tuple(round(v, 2) for v in maxs), "size", tuple(round(v, 2) for v in size))

sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.eevee.taa_render_samples = 16
sc.render.resolution_x = 900
sc.render.resolution_y = 900
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"

world = bpy.data.worlds.new("PREV_WORLD")
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.08, 0.10, 0.14, 1)
bg.inputs["Strength"].default_value = 0.7


def add_area(name, loc, tgt, en, sz, col):
    d = bpy.data.lights.new(name, "AREA"); d.energy = en; d.size = sz; d.color = col
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


L = max(size.x, size.y, size.z)
add_area("P_KEY", (center.x - L * 1.2, center.y - L * 1.6, center.z + L * 1.3), center, 1800 * L * L * 0.25, L * 1.4, (1.0, 0.86, 0.68))
add_area("P_FILL", (center.x + L * 1.4, center.y - L * 1.4, center.z + L * 0.5), center, 900 * L * L * 0.25, L * 1.6, (0.70, 0.82, 1.0))
add_area("P_RIM", (center.x + L * 0.5, center.y + L * 1.8, center.z + L * 1.2), center, 2200 * L * L * 0.25, L * 1.2, (0.75, 0.85, 1.0))

cam_d = bpy.data.cameras.new("P_CAM"); cam_d.lens = 42
cam = bpy.data.objects.new("P_CAM", cam_d); sc.collection.objects.link(cam); sc.camera = cam

views = {
    "front": Vector((0.15, -1, 0.12)),
    "3q": Vector((0.85, -1, 0.22)),
    "side": Vector((1, 0.05, 0.12)),
}
os.makedirs(os.path.join(ROOT, "renders"), exist_ok=True)
for vname, dv in views.items():
    dv = dv.normalized()
    dist = L * 2.35 + 1.0
    cam.location = center + dv * dist
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(ROOT, "renders", f"raw_{which}_{vname}.png")
    bpy.ops.render.render(write_still=True)
    print("PREVIEW", which, vname, sc.render.filepath)