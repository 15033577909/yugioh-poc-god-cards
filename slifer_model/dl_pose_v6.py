"""Pose v6: same figure-like proportions as v5 + folded hind legs, bent arms, full-frame landscape camera."""
import bpy
import math
import os
import sys
from mathutils import Vector

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
sys.path.insert(0, ROOT)
import slifer_dl_common as dl

OUT_DIR = os.path.join(ROOT, "renders")
arm = dl.load_slifer()
arm.rotation_euler = (math.radians(-90), 0, 0)
arm.location = (0, 0, 0)
arm.scale = (1.42, 0.78, 1.42)

pose = {}
# --- lower trunk sweeps toward screen-left ---
pose["underBody"] = [("Z", 12)]
for b, d in [("joint3", 6), ("joint4", 6), ("joint5", 6), ("joint6", 6), ("joint7", 6)]:
    pose[b] = [("Z", d)]
# tail: long sweep then tighter coil drifting slightly toward camera
for i in range(1, 5):
    pose[f"tail{i:02d}"] = [("Z", 14), ("X", -5)]
for i in range(5, 12):
    pose[f"tail{i:02d}"] = [("Z", 26), ("X", 4)]
# --- upper body leans to screen-right then curves back: S silhouette ---
pose["upperBody"] = [("Z", 10)]
spine_rot = {
    "spine":  [("Z", -4), ("X", 2)],
    "spine1": [("Z", -5), ("X", 2)],
    "spine2": [("Z", -4), ("X", 2)],
    "spine3": [("Z", 3), ("X", 2)],
    "spine4": [("Z", 4), ("X", 2)],
    "spine5": [("Z", 5), ("X", 2.5)],
    "Spine6": [("Z", 4), ("X", 3)],
}
for b, r in spine_rot.items():
    pose[b] = r
# --- neck/head: face the camera ---
for b, d in [("neck", 8), ("neck01", 10), ("neck02", 10), ("neck03", 10), ("neck04", 10)]:
    pose[b] = [("X", d)]
pose["head"] = [("X", 10), ("Y", -6)]
# --- jaw open ---
pose["downChin"] = [("X", 28)]
pose["upperChin"] = [("X", -9)]
# --- wings ---
pose["leftWing"] = [("Z", -14), ("Y", 10)]
pose["rightWing"] = [("Z", 14), ("Y", -10)]
pose["leftWing2"] = [("Z", -5), ("Y", 6)]
pose["rightWing2"] = [("Z", 5), ("Y", -6)]
pose["leftWing3"] = [("Z", -3)]
pose["rightWing3"] = [("Z", 3)]
pose["leftWingPinky"] = [("Z", 10)]
pose["leftWingPinky01"] = [("Z", 8)]
pose["rightWingPinky"] = [("Z", -10)]
pose["rightWingPinky01"] = [("Z", -8)]
pose["leftWingIndex"] = [("Z", -6)]
pose["leftWingIndex01"] = [("Z", -6)]
pose["rightWingIndex"] = [("Z", 6)]
pose["rightWingIndex01"] = [("Z", 6)]
# --- arms: out & forward with bent elbows, claws open ---
pose["leftUpperArm"] = [("Y", -64), ("X", 18)]
pose["rightUpperArm"] = [("Y", 64), ("X", 18)]
pose["leftForeArm"] = [("Y", 24), ("X", 36)]
pose["rightForeArm"] = [("Y", -24), ("X", 36)]
pose["leftHand"] = [("X", 12)]
pose["rightHand"] = [("X", 12)]
for b in ("leftIndexBase", "leftMiddleBase", "leftPinkyBase"):
    pose[b] = [("Y", -12)]
for b in ("rightIndexBase", "rightMiddleBase", "rightPinkyBase"):
    pose[b] = [("Y", 12)]
# --- hind legs folded up along tail, not standing ---
pose["leftUpperLeg"] = [("Y", -38), ("X", -15)]
pose["leftLeg"] = [("Y", -10), ("X", 55)]
pose["leftFoot"] = [("X", 20)]
pose["rightUpperLeg"] = [("Y", 38), ("X", -15)]
pose["rightLeg"] = [("Y", 10), ("X", 55)]
pose["rightFoot"] = [("X", 20)]

dl.set_pose(arm, pose)
arm.pose.bones["head"].scale = (1.18, 1.18, 1.18)
bpy.context.view_layer.update()

mins, maxs = dl.evaluated_bbox()
arm.location.z += 0.06 - mins.z
bpy.context.view_layer.update()
mins, maxs = dl.evaluated_bbox()
print("BBOX", tuple(round(v, 2) for v in mins), tuple(round(v, 2) for v in maxs))

scene = bpy.context.scene
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (0.012, 0.016, 0.03, 1)
bg.inputs["Strength"].default_value = 0.6

bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
floor = bpy.context.object
floor.name = "FLOOR"
fm = bpy.data.materials.new("floor_mat")
fm.use_nodes = True
fb = fm.node_tree.nodes["Principled BSDF"]
fb.inputs["Base Color"].default_value = (0.015, 0.018, 0.028, 1)
fb.inputs["Roughness"].default_value = 0.32
floor.data.materials.append(fm)


def add_area(name, loc, energy, size, color, target):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy; data.shape = "DISK"; data.size = size; data.color = color
    obj = bpy.data.objects.new(name, data)
    scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return obj


center = (mins + maxs) / 2
tz = center.z
add_area("KEY", (-7, -11, 9), 2800, 7, (1.0, 0.86, 0.72), (center.x, 0, tz))
add_area("FILL", (8, -8, 5), 1200, 8, (0.55, 0.7, 1.0), (center.x, 0, tz))
add_area("RIM_L", (-6, 5, 8), 2600, 6, (0.35, 0.5, 1.0), (center.x, 0, tz + 0.5))
add_area("RIM_R", (6, 4, 7), 2200, 6, (1.0, 0.25, 0.15), (center.x, 0, tz))

cam_data = bpy.data.cameras.new("CAM_TEST")
cam_data.lens = 50
cam = bpy.data.objects.new("CAM_TEST", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
height = maxs.z - mins.z
width = maxs.x - mins.x
dist = max(height * 1.45, width * 1.2)
cam.location = (center.x + 2.2, center.y - dist, center.z + 0.35)
cam.rotation_euler = (Vector((center.x, center.y, center.z)) - cam.location).to_track_quat("-Z", "Y").to_euler()

scene.render.engine = "CYCLES"
scene.cycles.samples = 32
scene.cycles.use_denoising = True
scene.render.resolution_x = 1280
scene.render.resolution_y = 800
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

blend_path = os.path.join(ROOT, "slifer_dl_pose_v6.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
scene.render.filepath = os.path.join(OUT_DIR, "dl_pose_v6.png")
bpy.ops.render.render(write_still=True)
print("RENDERED", scene.render.filepath)

# portrait hero crop
scene.render.resolution_x = 860
scene.render.resolution_y = 1080
cam.location = (center.x + 2.4, center.y - max(height * 1.6, width * 0.9), center.z + 0.4)
cam.rotation_euler = (Vector((center.x, center.y, center.z)) - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.render.filepath = os.path.join(OUT_DIR, "dl_pose_v6_portrait.png")
bpy.ops.render.render(write_still=True)
print("RENDERED", scene.render.filepath)