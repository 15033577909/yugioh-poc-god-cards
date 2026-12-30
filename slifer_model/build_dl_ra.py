"""Build Ra hero-pose model blend from the official Duel Links DAE.

Output: slifer_model/ra_dl_model.blend (rig RA_RIG + floating S-tail hero pose, packed textures).
"""
import bpy
import math
import os
import sys

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
sys.path.insert(0, ROOT)
import gods_dl_common as gd


def build_pose():
    pose = {
        "leftShoulder": [("Z", 8)],
        "rightShoulder": [("Z", -8)],
        "leftArm": [("Z", 64), ("Y", -14)],
        "rightArm": [("Z", -64), ("Y", 14)],
        "leftForeArm": [("X", -18), ("Z", 6)],
        "rightForeArm": [("X", -18), ("Z", -6)],
        "leftHand": [("X", -8)],
        "rightHand": [("X", -8)],
        "leftWing": [("Y", -24), ("Z", -14)],
        "rightWing": [("Y", 24), ("Z", 14)],
        "leftUpperWing": [("Y", -12)],
        "rightUpperWing": [("Y", 12)],
        "leftForeWing": [("Y", -16), ("Z", -8)],
        "rightForeWing": [("Y", 16), ("Z", 8)],
        "leftWing3": [("Y", -10)],
        "rightWing3": [("Y", 10)],
        "spine": [("X", -3)],
        "spine1": [("X", -3)],
        "spine2": [("X", -2)],
        "neck": [("X", -5)],
        "neck1": [("X", -5)],
        "head": [("X", -8)],
        "chin": [("X", 22)],
        "leftThigh": [("X", -18), ("Z", -8)],
        "rightThigh": [("X", -18), ("Z", 8)],
        "leftleg": [("X", 32)],
        "rightleg": [("X", 32)],
        "leftShin": [("X", 2)],
        "rightShin": [("X", 2)],
        "leftFoot": [("X", 16)],
        "rightFoot": [("X", 16)],
    }
    for i in range(1, 23):
        yaw = 11.0 * math.sin(i * 0.62 + 0.35)
        pose[f"tail{i}"] = [("Y", yaw), ("X", -6.4)]
    return pose


arm = gd.load_god("ra", rig_name="RA_RIG")
arm.rotation_euler = (0, 0, 0)
arm.scale = (1.0, 1.0, 1.0)
gd.set_pose(arm, build_pose())
bpy.context.view_layer.update()
mins, maxs = gd.evaluated_bbox()
# float: tail tip ~0.35 above the floor
arm.location.z += 0.35 - mins.z
bpy.context.view_layer.update()
mins, maxs = gd.evaluated_bbox()
print("RA_FINAL_BBOX", tuple(round(v, 2) for v in mins), tuple(round(v, 2) for v in maxs))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "ra_dl_model.blend"))
print("SAVED_RA_BLEND")