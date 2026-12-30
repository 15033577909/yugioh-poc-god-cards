"""Pose probe for Obelisk: load, rotate upright, apply candidate pose, render front/3q/side."""
import bpy
import math
import os
import sys
from mathutils import Vector

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
sys.path.insert(0, ROOT)
import gods_dl_common as gd

which = "obelisk"
arm = gd.load_god(which, rig_name="OBELISK_RIG")
arm.rotation_euler = (math.radians(90), 0, 0)
arm.scale = (1.12, 1.12, 1.12)

POSE = {
    # arms: down/out + forward, elbows flexed up (power stance)
    "L_Arm": [("Z", -40), ("Y", -16)],
    "R_Arm": [("Z", 40), ("Y", 16)],
    "L_ForeArm": [("Z", 72), ("Y", -10)],
    "R_ForeArm": [("Z", -72), ("Y", 10)],
    "L_Hand": [("X", 8)],
    "R_Hand": [("X", 8)],
    # legs: wide stance, knees bent
    "L_UpLeg": [("Z", 11), ("X", -6)],
    "R_UpLeg": [("Z", -11), ("X", -6)],
    "L_Leg": [("X", 16)],
    "R_Reg": [("X", 16)],
    "L_Foot": [("X", -10), ("Z", -11)],
    "R_Foot": [("X", -10), ("Z", 11)],
    # torso
    "Spine": [("X", -3)],
    "Spine1": [("X", -3)],
    "Spine2": [("X", -2)],
    "Neck": [("X", -4)],
    "Neck1": [("X", -4)],
    "Head": [("X", -6)],
    "Jaw": [("X", 20)],
    # back wings: spread out and slightly lifted
    "L_Wing": [("Z", -30), ("X", 8)],
    "R_Wing": [("Z", 30), ("X", 8)],
    "L_Wing1": [("Z", -12)],
    "R_Wing1": [("Z", 12)],
    "L_Wing2": [("Z", -10)],
    "R_Wing2": [("Z", 10)],
    "L_Wing3": [("Z", -8)],
    "R_Wing3": [("Z", 8)],
}
gd.set_pose(arm, POSE)
bpy.context.view_layer.update()
mins, maxs = gd.evaluated_bbox()
center = (mins + maxs) / 2
size = maxs - mins
print("OBELISK_POSE_BBOX", tuple(round(v, 2) for v in mins), tuple(round(v, 2) for v in maxs), "size", tuple(round(v, 2) for v in size))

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
bg = world.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0.04, 0.055, 0.09, 1); bg.inputs["Strength"].default_value = 0.6


def add_area(name, loc, tgt, en, sz, col):
    d = bpy.data.lights.new(name, "AREA"); d.energy = en; d.size = sz; d.color = col
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


add_area("P_KEY", (-5.5, -10.0, 7.5), center, 1500, 6.0, (1.0, 0.88, 0.72))
add_area("P_FILL", (7.0, -8.0, 4.0), center, 500, 8.0, (0.50, 0.68, 1.0))
add_area("P_RIM", (3.0, 7.0, 7.0), center, 2600, 6.0, (0.45, 0.65, 1.0))

cam_d = bpy.data.cameras.new("P_CAM"); cam_d.lens = 46
cam = bpy.data.objects.new("P_CAM", cam_d); sc.collection.objects.link(cam); sc.camera = cam
views = {"front": Vector((0.0, -1, 0.10)), "3q": Vector((0.72, -1, 0.18)), "side": Vector((1, 0.0, 0.10))}
L = max(size.x, size.y, size.z)
for vname, dv in views.items():
    dv = dv.normalized()
    cam.location = center + dv * (L * 2.25 + 0.8)
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(ROOT, "renders", f"pose_obelisk_{vname}.png")
    bpy.ops.render.render(write_still=True)
    print("POSE_PREVIEW", vname, sc.render.filepath)