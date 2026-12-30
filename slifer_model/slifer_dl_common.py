"""Reusable loader/poser for the official Duel Links Slifer model (123-bone rig)."""
import bpy
import math
import os
from mathutils import Matrix, Vector

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
SRC_DIR = os.path.join(ROOT, "sources", "duel_links", "Slifer the Executive Producer")
DAE = os.path.join(SRC_DIR, "MMD_004999.dae")

DUP_WINGS = ("_017_rightWing01_obj", "_009_leftWing01_obj")
TEX_MAP = {
    "body01_ma": ("TEX1", 0.38),
    "face_ma": ("TEX1", 0.32),
    "eye_ma": ("TEX1", 0.15),
    "jewelry_ma": ("TEX1", 0.12),
    "tooth_ma": ("TEX1", 0.35),
    "tongue_ma": ("TEX1", 0.45),
    "body02_ma": ("TEX2", 0.36),
    "claw_ma": ("TEX2", 0.25),
    "body03_ma": ("TEX3", 0.38),
}


def build_materials():
    for mat_name, (tex, rough) in TEX_MAP.items():
        mat = bpy.data.materials.get(mat_name)
        if not mat:
            continue
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (500, 0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (160, 0)
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = 0.0

        def tex_node(suffix, non_color, loc):
            n = nt.nodes.new("ShaderNodeTexImage"); n.location = loc
            path = os.path.join(SRC_DIR, f"MMD_004999_{tex}{suffix}.png")
            if os.path.exists(path):
                img = bpy.data.images.load(path, check_existing=True)
                if non_color:
                    img.colorspace_settings.name = "Non-Color"
                n.image = img
            return n

        base = tex_node("", False, (-640, 220))
        # deepen the reds a little (source textures are bright salmon-red)
        hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.location = (-220, 220)
        hsv.inputs["Saturation"].default_value = 1.06
        hsv.inputs["Value"].default_value = 0.80
        nt.links.new(base.outputs["Color"], hsv.inputs["Color"])
        nt.links.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
        if mat_name in ("body01_ma", "body02_ma", "body03_ma", "face_ma"):
            bsdf.inputs["Coat Weight"].default_value = 0.28
            bsdf.inputs["Coat Roughness"].default_value = 0.12

        nrm_img = tex_node("_NRM", True, (-620, -220))
        nrm = nt.nodes.new("ShaderNodeNormalMap"); nrm.location = (-220, -220)
        nrm.inputs["Strength"].default_value = 0.9
        nt.links.new(nrm_img.outputs["Color"], nrm.inputs["Color"])
        nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])

        spec_img = tex_node("_SPEC", True, (-620, -520))
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.location = (-220, -520)
        mul.inputs[1].default_value = 0.9
        nt.links.new(spec_img.outputs["Color"], mul.inputs[0])
        nt.links.new(mul.outputs["Value"], bsdf.inputs["Specular IOR Level"])

        if mat_name == "eye_ma":
            bsdf.inputs["Emission Strength"].default_value = 1.2
            nt.links.new(base.outputs["Color"], bsdf.inputs["Emission Color"])
        if mat_name == "jewelry_ma":
            bsdf.inputs["Roughness"].default_value = 0.08
            bsdf.inputs["Coat Weight"].default_value = 0.6


def load_slifer():
    """Import DAE, rebuild materials, drop duplicate wing membranes, return armature."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.collada_import(filepath=DAE)
    build_materials()
    for dup_name in DUP_WINGS:
        dup = bpy.data.objects.get(dup_name)
        if dup:
            bpy.data.objects.remove(dup, do_unlink=True)
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    arm.name = "SLIFER_DL_RIG"
    arm.rotation_mode = "XYZ"
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    # pack images so the .blend is self-contained
    try:
        bpy.ops.file.pack_all()
    except Exception as exc:
        print("pack_all skipped:", exc)
    return arm


def rot_world_rest(arm, bone_name, rotations):
    """Set a pose bone's rotation from rotations expressed about REST armature-space axes.

    rotations: list of (axis_tuple_or_char, degrees), applied in order (later = outer).
    Rest armature space: X = left(+)/right(-), Y = body axis (head -Y, tail +Y),
    Z = dorsal(+)/belly(-).
    """
    pb = arm.pose.bones[bone_name]
    rest = pb.bone.matrix_local.to_3x3()
    R = Matrix.Identity(3)
    for axis, deg in rotations:
        if isinstance(axis, str):
            axis = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}[axis]
        R = Matrix.Rotation(math.radians(deg), 3, Vector(axis)) @ R
    local = rest.inverted() @ R @ rest
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = local.to_quaternion()


def set_pose(arm, pose):
    """pose: dict bone_name -> list[(axis, deg)]."""
    for pb in arm.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
    for bone_name, rots in pose.items():
        if bone_name in arm.pose.bones:
            rot_world_rest(arm, bone_name, rots)
        else:
            print("WARN missing bone:", bone_name)


def evaluated_bbox():
    """World-space bounding box of all visible evaluated meshes."""
    dg = bpy.context.evaluated_depsgraph_get()
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render:
            continue
        oe = o.evaluated_get(dg)
        me = oe.to_mesh()
        mw = oe.matrix_world
        for v in me.vertices:
            w = mw @ v.co
            mins.x = min(mins.x, w.x); mins.y = min(mins.y, w.y); mins.z = min(mins.z, w.z)
            maxs.x = max(maxs.x, w.x); maxs.y = max(maxs.y, w.y); maxs.z = max(maxs.z, w.z)
        oe.to_mesh_clear()
    return mins, maxs