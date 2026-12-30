"""Route-2 Slifer builder: official Yu-Gi-Oh! Duel Links 3D model (123-bone rig, official textures).

- Imports the official DAE asset from sources/duel_links
- Rebuilds PBR materials (base color + normal + specular maps, packed into the .blend)
- Removes duplicate wing membrane meshes shipped in the source
- Poses the 123-bone rig into the S.H.MonsterArts-like stance
- Builds a neutral product-photo studio and renders showcase stills
- Saves slifer_dl_model.blend and exports slifer_dl_model.glb

Run:
  blender.exe -b --python build_dl_slifer.py -- [--preview]
"""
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
PREVIEW = "--preview" in sys.argv


def build_pose():
    pose = {}
    # lower trunk sweeps toward screen-left -> diagonal S stance
    pose["underBody"] = [("Z", 12)]
    for b in ("joint3", "joint4", "joint5", "joint6", "joint7"):
        pose[b] = [("Z", 6)]
    # tail: long sweep then tighter coil drifting slightly toward camera
    for i in range(1, 5):
        pose[f"tail{i:02d}"] = [("Z", 14), ("X", -5)]
    for i in range(5, 12):
        pose[f"tail{i:02d}"] = [("Z", 26), ("X", 4)]
    # upper body leans right then curves back: S silhouette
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
    # neck & head face the camera
    for b, d in [("neck", 8), ("neck01", 10), ("neck02", 10), ("neck03", 10), ("neck04", 10)]:
        pose[b] = [("X", d)]
    pose["head"] = [("X", 10), ("Y", -6)]
    # jaw wide open roar
    pose["downChin"] = [("X", 32)]
    pose["upperChin"] = [("X", -10)]
    # wings: wide spread, slight lift + cupped toward camera, drooping outer lobes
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
    # arms: out + forward with bent elbows, claws spread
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
    # hind legs folded up against the tail, not standing
    pose["leftUpperLeg"] = [("Y", -40), ("X", -22)]
    pose["leftLeg"] = [("Y", -8), ("X", 62)]
    pose["leftFoot"] = [("X", 25)]
    pose["rightUpperLeg"] = [("Y", 40), ("X", -22)]
    pose["rightLeg"] = [("Y", 8), ("X", 62)]
    pose["rightFoot"] = [("X", 25)]
    return pose


def build_model():
    arm = dl.load_slifer()
    arm.rotation_euler = (math.radians(-90), 0, 0)
    arm.location = (0, 0, 0)
    # figure-like proportions: thicker + shorter body; wings & head grow with width scale
    arm.scale = (1.60, 0.72, 1.60)
    dl.set_pose(arm, build_pose())
    arm.pose.bones["head"].scale = (1.34, 1.34, 1.34)
    # slightly larger forelimbs (the figure has prominent clawed arms) and compact wings
    for b in ("leftUpperArm", "rightUpperArm"):
        arm.pose.bones[b].scale = (1.22, 1.22, 1.22)
    for b in ("leftWing", "rightWing"):
        arm.pose.bones[b].scale = (0.92, 0.92, 0.92)
    # keep the official sharp low-poly silhouette (no subsurf: it shrinks thin wing membranes)
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            for p in o.data.polygons:
                p.use_smooth = True
    bpy.context.view_layer.update()

    mins, maxs = dl.evaluated_bbox()
    arm.location.z += 0.06 - mins.z
    bpy.context.view_layer.update()
    mins, maxs = dl.evaluated_bbox()
    print("FINAL_MODEL_BBOX", tuple(round(v, 2) for v in mins), tuple(round(v, 2) for v in maxs))
    return arm, mins, maxs


def add_area(name, loc, energy, size, color, target, collection=None):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    (collection or bpy.context.scene.collection).objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return obj


def build_studio(center, mins, maxs):
    """Neutral product-photo studio: light-grey cyclorama, big softboxes, glossy floor."""
    scene = bpy.context.scene
    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.38, 0.41, 0.46, 1)
    bg.inputs["Strength"].default_value = 0.6

    # cyclorama: floor + back wall (behind the dragon, away from camera at -Y)
    mat = bpy.data.materials.new("STUDIO_BACKDROP")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.26, 0.28, 0.32, 1)
    b.inputs["Roughness"].default_value = 0.55

    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
    floor = bpy.context.object
    floor.name = "STUDIO_FLOOR"
    fm = mat.copy(); fm.name = "STUDIO_FLOOR_MAT"
    fb = fm.node_tree.nodes["Principled BSDF"]
    fb.inputs["Base Color"].default_value = (0.17, 0.19, 0.23, 1)
    fb.inputs["Roughness"].default_value = 0.24
    floor.data.materials.append(fm)

    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 9, 0), rotation=(math.radians(90), 0, 0))
    wall = bpy.context.object
    wall.name = "STUDIO_WALL"
    wall.data.materials.append(mat)

    tz = center.z
    add_area("STUDIO_KEY", (-6.5, -10.5, 8.5), 1700, 7.0, (1.0, 0.93, 0.86), (center.x, 0.2, tz))
    add_area("STUDIO_FILL", (8.5, -8.5, 4.5), 620, 9.0, (0.82, 0.90, 1.0), (center.x, 0.2, tz))
    add_area("STUDIO_TOP", (0.5, -1.5, 10.5), 850, 8.0, (1.0, 1.0, 1.0), (center.x, 0.2, tz))
    add_area("STUDIO_RIM", (2.0, 5.5, 7.5), 1400, 6.0, (1.0, 0.85, 0.75), (center.x, 0.5, tz + 0.5))

    cam_data = bpy.data.cameras.new("CAM_STUDIO")
    cam_data.lens = 50
    cam = bpy.data.objects.new("CAM_STUDIO", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    height = maxs.z - mins.z
    width = maxs.x - mins.x
    dist = max(height * 1.45, width * 1.48) + 1.2
    cam.location = (center.x + dist * 0.11, center.y - dist, center.z + 0.15)
    cam.rotation_euler = (Vector((center.x, center.y, center.z)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    return cam


def setup_render(samples=64, res=(1400, 1400)):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    arm, mins, maxs = build_model()
    center = (mins + maxs) / 2

    # park the model in its own collection for a clean .blend / GLB
    model_col = bpy.data.collections.new("SLIFER_DL_MODEL")
    bpy.context.scene.collection.children.link(model_col)
    for o in list(bpy.context.scene.objects):
        for c in list(o.users_collection):
            c.objects.unlink(o)
        model_col.objects.link(o)
    for o in model_col.objects:
        if o.type == "MESH":
            o.name = o.name.replace("_obj", "")
    arm.name = "Slifer_Rig"

    cam = build_studio(center, mins, maxs)
    setup_render(samples=24 if PREVIEW else 128, res=(1200, 760) if PREVIEW else (1920, 1080))

    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "slifer_dl_model.blend"))
    # export only the model collection as GLB
    bpy.ops.object.select_all(action="DESELECT")
    for o in model_col.objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(ROOT, "slifer_dl_model.glb"),
        export_format="GLB",
        use_selection=True,
        export_apply=False,
        export_yup=True,
        export_animations=False,
        export_rest_position_armature=False,
    )
    print("EXPORTED_GLB")

    scene = bpy.context.scene
    scene.camera = cam
    scene.render.filepath = os.path.join(OUT_DIR, "dl_final_preview.png" if PREVIEW else "dl_final_hero.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


if __name__ == "__main__":
    main()