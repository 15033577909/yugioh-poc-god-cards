"""Test pose v1 for Duel Links Slifer: upright S-body, wings in V, arms reaching, tail coil."""
import bpy
import math
import os
import sys
from mathutils import Vector

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
sys.path.insert(0, ROOT)
import slifer_dl_common as dl

OUT_DIR = os.path.join(ROOT, "renders")
os.makedirs(OUT_DIR, exist_ok=True)

arm = dl.load_slifer()
arm.rotation_euler = (math.radians(-90), 0, 0)
arm.location = (0, 0, 0)

pose = {}
# --- spine arch (chest out) ---
for b, d in [("spine", 1.5), ("spine1", 1.5), ("spine2", 2.0), ("spine3", 2.0),
             ("spine4", 2.5), ("spine5", 2.5), ("Spine6", 3.0)]:
    pose[b] = [("X", d)]
# --- neck & head look forward ---
for b, d in [("neck", 8), ("neck01", 10), ("neck02", 10), ("neck03", 10), ("neck04", 10), ("head", 6)]:
    pose[b] = [("X", d)]
# --- jaw open roar ---
pose["downChin"] = [("X", 26)]
pose["upperChin"] = [("X", -8)]
# --- tail coil (sideways spiral in screen plane) ---
for i in range(1, 12):
    pose[f"tail{i:02d}"] = [("Z", -26)]
# --- wings raised in V and cupped forward ---
pose["leftWing"] = [("Z", -35), ("Y", 12)]
pose["rightWing"] = [("Z", 35), ("Y", -12)]
pose["leftWing2"] = [("Z", -18), ("Y", 6)]
pose["rightWing2"] = [("Z", 18), ("Y", -6)]
pose["leftWing3"] = [("Z", -12)]
pose["rightWing3"] = [("Z", 12)]
# --- arms out & forward ---
pose["leftUpperArm"] = [("Y", -50), ("X", -18)]
pose["rightUpperArm"] = [("Y", 50), ("X", -18)]
pose["leftForeArm"] = [("Y", 15), ("X", -28)]
pose["rightForeArm"] = [("Y", -15), ("X", -28)]
pose["leftHand"] = [("X", -15)]
pose["rightHand"] = [("X", -15)]
# --- hind legs out ---
pose["leftUpperLeg"] = [("Y", -30)]
pose["leftLeg"] = [("Y", -10)]
pose["rightUpperLeg"] = [("Y", 30)]
pose["rightLeg"] = [("Y", 10)]

dl.set_pose(arm, pose)
bpy.context.view_layer.update()

# place lowest point on floor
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
add_area("KEY", (-7, -11, 9), 3200, 7, (1.0, 0.86, 0.72), (0, 0, tz))
add_area("FILL", (8, -8, 5), 1400, 8, (0.55, 0.7, 1.0), (0, 0, tz))
add_area("RIM_L", (-6, 5, 8), 2600, 6, (0.35, 0.5, 1.0), (0, 0, tz + 0.5))
add_area("RIM_R", (6, 4, 7), 2200, 6, (1.0, 0.25, 0.15), (0, 0, tz))

cam_data = bpy.data.cameras.new("CAM_TEST")
cam_data.lens = 50
cam = bpy.data.objects.new("CAM_TEST", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
height = maxs.z - mins.z
dist = height * 1.45
cam.location = (center.x + 2.2, center.y - dist, center.z + 0.4)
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

blend_path = os.path.join(ROOT, "slifer_dl_pose_v1.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
scene.render.filepath = os.path.join(OUT_DIR, "dl_pose_v1.png")
bpy.ops.render.render(write_still=True)
print("RENDERED", scene.render.filepath)

# head close-up
head_target = Vector((0, 0, maxs.z - (maxs.z - mins.z) * 0.16))
cam_data2 = bpy.data.cameras.new("CAM_CLOSE")
cam_data2.lens = 70
cam2 = bpy.data.objects.new("CAM_CLOSE", cam_data2)
scene.collection.objects.link(cam2)
scene.camera = cam2
cam2.location = head_target + Vector((1.5, -5.2, 0.3))
cam2.rotation_euler = (head_target - cam2.location).to_track_quat("-Z", "Y").to_euler()
scene.render.resolution_x = 1000
scene.render.resolution_y = 1000
scene.render.filepath = os.path.join(OUT_DIR, "dl_pose_v1_close.png")
bpy.ops.render.render(write_still=True)
print("RENDERED", scene.render.filepath)