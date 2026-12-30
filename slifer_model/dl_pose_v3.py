"""Pose v3: stronger S-curve trunk, bigger crest/head, arms reaching down-forward with huge claws."""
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

pose = {}
# --- lower trunk: diagonal sweep toward screen-left (hips shift left, like the figure's S stance) ---
pose["underBody"] = [("Z", 10)]
for b, d in [("joint3", 5), ("joint4", 5), ("joint5", 5), ("joint6", 5), ("joint7", 5)]:
    pose[b] = [("Z", d)]
# tail: long sweep then tighter coil drifting slightly toward camera
for i in range(1, 5):
    pose[f"tail{i:02d}"] = [("Z", 12), ("X", -5)]
for i in range(5, 12):
    pose[f"tail{i:02d}"] = [("Z", 27), ("X", 4)]
# --- upper body leans to screen-right then curves back: S silhouette ---
pose["upperBody"] = [("Z", 8)]
spine_rot = {
    "spine":  [("Z", -3), ("X", 2)],
    "spine1": [("Z", -4), ("X", 2)],
    "spine2": [("Z", -3), ("X", 2)],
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
pose["head"] = [("X", 8), ("Y", -8)]
# --- jaw open ---
pose["downChin"] = [("X", 26)]
pose["upperChin"] = [("X", -8)]
# --- wings: spread horizontally, slightly raised & cupped forward ---
pose["leftWing"] = [("Z", -18), ("Y", 14)]
pose["rightWing"] = [("Z", 18), ("Y", -14)]
pose["leftWing2"] = [("Z", -7), ("Y", 8)]
pose["rightWing2"] = [("Z", 7), ("Y", -8)]
pose["leftWing3"] = [("Z", -4)]
pose["rightWing3"] = [("Z", 4)]
pose["leftWingPinky"] = [("Z", 10)]
pose["leftWingPinky01"] = [("Z", 8)]
pose["rightWingPinky"] = [("Z", -10)]
pose["rightWingPinky01"] = [("Z", -8)]
pose["leftWingIndex"] = [("Z", -6)]
pose["leftWingIndex01"] = [("Z", -6)]
pose["rightWingIndex"] = [("Z", 6)]
pose["rightWingIndex01"] = [("Z", 6)]
# --- arms: spread out, forward AND downward, claws open (Rx positive = down in world) ---
pose["leftUpperArm"] = [("Y", -58), ("X", 28)]
pose["rightUpperArm"] = [("Y", 58), ("X", 28)]
pose["leftForeArm"] = [("Y", 12), ("X", 18)]
pose["rightForeArm"] = [("Y", -12), ("X", 18)]
pose["leftHand"] = [("X", 8)]
pose["rightHand"] = [("X", 8)]
for b in ("leftIndexBase", "leftMiddleBase", "leftPinkyBase"):
    pose[b] = [("Y", -12)]
for b in ("rightIndexBase", "rightMiddleBase", "rightPinkyBase"):
    pose[b] = [("Y", 12)]
# --- hind legs down & out ---
pose["leftUpperLeg"] = [("Y", -42), ("X", 30)]
pose["leftLeg"] = [("Y", -12), ("X", 12)]
pose["rightUpperLeg"] = [("Y", 42), ("X", 30)]
pose["rightLeg"] = [("Y", 12), ("X", 12)]

dl.set_pose(arm, pose)
# bigger head + elongated crest blades to match the figure's dramatic silhouette
arm.pose.bones["head"].scale = (1.25, 1.25, 1.25)
arm.pose.bones["upperFin"].scale = (1.5, 1.5, 1.5)
arm.pose.bones["upperFin01"].scale = (1.8, 1.8, 1.8)
arm.pose.bones["downFin"].scale = (1.4, 1.4, 1.4)
arm.pose.bones["downFin01"].scale = (1.6, 1.6, 1.6)
arm.pose.bones["downFin02"].scale = (1.8, 1.8, 1.8)
bpy.context.view_layer.update()

mins, maxs = dl.evaluated_bbox()
print("BBOX pre-shift", tuple(round(v, 2) for v in mins), tuple(round(v, 2) for v in maxs))
arm.location.z += 0.06 - mins.z
bpy.context.view_layer.update()
mins, maxs = dl.evaluated_bbox()
print("BBOX final", tuple(round(v, 2) for v in mins), tuple(round(v, 2) for v in maxs))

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
dist = max(height * 1.35, width * 0.92)
cam.location = (center.x + 2.4, center.y - dist, center.z + 0.5)
cam.rotation_euler = (Vector((center.x, center.y, center.z)) - cam.location).to_track_quat("-Z", "Y").to_euler()

scene.render.engine = "CYCLES"
scene.cycles.samples = 32
scene.cycles.use_denoising = True
scene.render.resolution_x = 960
scene.render.resolution_y = 1120
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"

blend_path = os.path.join(ROOT, "slifer_dl_pose_v3.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
scene.render.filepath = os.path.join(OUT_DIR, "dl_pose_v3.png")
bpy.ops.render.render(write_still=True)
print("RENDERED", scene.render.filepath)

head_target = Vector((center.x, 0, maxs.z - (maxs.z - mins.z) * 0.18))
cam_data2 = bpy.data.cameras.new("CAM_CLOSE")
cam_data2.lens = 70
cam2 = bpy.data.objects.new("CAM_CLOSE", cam_data2)
scene.collection.objects.link(cam2)
scene.camera = cam2
cam2.location = head_target + Vector((1.6, -5.0, 0.2))
cam2.rotation_euler = (head_target - cam2.location).to_track_quat("-Z", "Y").to_euler()
scene.render.resolution_x = 1000
scene.render.resolution_y = 1000
scene.render.filepath = os.path.join(OUT_DIR, "dl_pose_v3_close.png")
bpy.ops.render.render(write_still=True)
print("RENDERED", scene.render.filepath)