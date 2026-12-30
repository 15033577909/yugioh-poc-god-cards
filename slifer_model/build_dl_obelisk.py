"""Build Obelisk hero-pose model blend from the official Duel Links DAE.

Output: slifer_model/obelisk_dl_model.blend (rig OBELISK_RIG + hero pose, packed textures).
"""
import bpy
import math
import os
import sys

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
sys.path.insert(0, ROOT)
import gods_dl_common as gd


def build_pose():
    return {
        "L_Arm": [("Z", -40), ("Y", -16)],
        "R_Arm": [("Z", 40), ("Y", 16)],
        "L_ForeArm": [("Z", 72), ("Y", -10)],
        "R_ForeArm": [("Z", -72), ("Y", 10)],
        "L_Hand": [("X", 8)],
        "R_Hand": [("X", 8)],
        "L_UpLeg": [("Z", 11), ("X", -6)],
        "R_UpReg": [("Z", -11), ("X", -6)],
        "L_Leg": [("X", 16)],
        "R_Reg": [("X", 16)],
        "L_Foot": [("X", -10), ("Z", -11)],
        "R_Foot": [("X", -10), ("Z", 11)],
        "Spine": [("X", -3)],
        "Spine1": [("X", -3)],
        "Spine2": [("X", -2)],
        "Neck": [("X", -4)],
        "Neck1": [("X", -4)],
        "Head": [("X", -6)],
        "Jaw": [("X", 20)],
        "L_Wing": [("Z", -30), ("X", 8)],
        "R_Wing": [("Z", 30), ("X", 8)],
        "L_Wing1": [("Z", -12)],
        "R_Wing1": [("Z", 12)],
        "L_Wing2": [("Z", -10)],
        "R_Wing2": [("Z", 10)],
        "L_Wing3": [("Z", -8)],
        "R_Wing3": [("Z", 8)],
    }


arm = gd.load_god("obelisk", rig_name="OBELISK_RIG")
arm.rotation_euler = (math.radians(90), 0, 0)
arm.scale = (1.22, 1.22, 1.22)
gd.set_pose(arm, build_pose())
bpy.context.view_layer.update()
mins, maxs = gd.evaluated_bbox()
arm.location.z += 0.02 - mins.z
bpy.context.view_layer.update()
mins, maxs = gd.evaluated_bbox()
print("OBELISK_FINAL_BBOX", tuple(round(v, 2) for v in mins), tuple(round(v, 2) for v in maxs))

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "obelisk_dl_model.blend"))
print("SAVED_OBELISK_BLEND")