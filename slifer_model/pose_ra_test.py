"""Pose probe for Ra: load, apply candidate hero pose, render front/3q/side."""
import bpy
import math
import os
import sys
from mathutils import Vector

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
sys.path.insert(0, ROOT)
import gods_dl_common as gd

arm = gd.load_god("ra", rig_name="RA_RIG")
arm.rotation_euler = (0, 0, 0)
arm.scale = (1.15, 1.15, 1.15)

POSE = {
    # arms: open wide and raised
    "leftShoulder": [("Z", 8)],
    "rightShoulder": [("Z", -8)],
    "leftArm": [("Z", 66), ("Y", -12)],
    "rightArm": [("Z", -66), ("Y", 12)],
    "leftForeArm": [("X", -18), ("Z", 6)],
    "rightForeArm": [("X", -18), ("Z", -6)],
    "leftHand": [("X", -8)],
    "rightHand": [("X", -8)],
    # wings
    "leftWing": [("Y", -24), ("Z", -14)],
    "rightWing": [("Y", 24), ("Z", 14)],
    "leftUpperWing": [("Y", -12)],
    "rightUpperWing": [("Y", 12)],
    "leftForeWing": [("Y", -16), ("Z", -8)],
    "rightForeWing": [("Y", 16), ("Z", 8)],
    "leftWing3": [("Y", -10)],
    "rightWing3": [("Y", 10)],
    # torso / head
    "spine": [("X", -3)],
    "spine1": [("X", -3)],
    "spine2": [("X", -2)],
    "neck": [("X", -5)],
    "neck1": [("X", -5)],
    "head": [("X", -8)],
    "chin": [("X", 22)],
    # legs tucked for hovering
    "leftThigh": [("X", -18), ("Z", -8)],
    "rightThigh": [("X", -18), ("Z", 8)],
    "leftleg": [("X", 32)],
    "rightleg": [("X", 32)],
    "leftShin": [("X", 2)],
    "rightShin": [("X", 2)],
    "leftFoot": [("X", 16)],
    "rightFoot": [("X", 16)],
}
# tail: S-curve in the frontal plane + slight forward curl
TAIL = {}
for i in range(1, 23):
    yaw = 11.0 * math.sin(i * 0.62 + 0.35)
    POSE[f"tail{i}"] = [("Y", yaw), ("X", -6.8)]

gd.set_pose(arm, POSE)
bpy.context.view_layer.update()
mins, maxs = gd.evaluated_bbox()
center = (mins + maxs) / 2
size = maxs - mins
print("RA_POSE_BBOX", tuple(round(v, 2) for v in mins), tuple(round(v, 2) for v in maxs), "size", tuple(round(v, 2) for v in size))

sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.eevee.taa_render_samples = 16
sc.render.resolution_x = 900
sc.render.resolution_y = 900
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
world = bpy.data.worlds.new("PREV_WORLD"); sc.world = world; world.use_nodes = True
bg = world.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.035, 0.04, 0.06, 1); bg.inputs["Strength"].default_value = 0.6


def add_area(name, loc, tgt, en, sz, col):
    d = bpy.data.lights.new(name, "AREA"); d.energy = en; d.size = sz; d.color = col
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


add_area("P_KEY", (-5.5, -10.0, 8.0), center, 1500, 6.0, (1.0, 0.86, 0.66))
add_area("P_FILL", (7.0, -8.0, 4.0), center, 600, 8.0, (1.0, 0.62, 0.30))
add_area("P_RIM", (3.0, 7.0, 8.0), center, 2800, 6.0, (1.0, 0.72, 0.36))

cam_d = bpy.data.cameras.new("P_CAM"); cam_d.lens = 50
cam = bpy.data.objects.new("P_CAM", cam_d); sc.collection.objects.link(cam); sc.camera = cam
views = {"front": Vector((0.0, -1, 0.08)), "3q": Vector((0.72, -1, 0.16)), "side": Vector((1, 0.0, 0.08))}
L = max(size.x, size.y, size.z)
for vname, dv in views.items():
    dv = dv.normalized()
    cam.location = center + dv * (L * 2.0 + 0.8)
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(ROOT, "renders", f"pose_ra_{vname}.png")
    bpy.ops.render.render(write_still=True)
    print("POSE_PREVIEW", vname, sc.render.filepath)