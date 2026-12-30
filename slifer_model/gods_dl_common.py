"""Shared loader/material builder for the official Duel Links Obelisk & Ra models."""
import bpy
import math
import os
from mathutils import Matrix, Vector

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
SRC = os.path.join(ROOT, "sources", "duel_links")

GODS = {
    "obelisk": {
        "dae": os.path.join(SRC, "obelisk", "Obelisk The Tormentor", "MMD_004998.dae"),
        "src_dir": os.path.join(SRC, "obelisk", "Obelisk The Tormentor"),
        "prefix": "MMD_004998",
        "tex_case": "upper",  # MMD_004998_TEX1.png / _NRM / _SPEC
        "mats": {
            "MT_head1": ("TEX1", 0.38),
            "MT_Eye1": ("TEX1", 0.15),
            "MT_body1": ("TEX2", 0.42),
            "MT_ude1": ("TEX3", 0.42),
            "MT_foot1": ("TEX4", 0.46),
            "MT_wing1": ("TEX5", 0.50),
        },
        "emissive": ["MT_Eye1"],
    },
    "ra": {
        "dae": os.path.join(SRC, "ra", "Mega Ultra Chicken", "MMD_005000.dae"),
        "src_dir": os.path.join(SRC, "ra", "Mega Ultra Chicken"),
        "prefix": "mmd_005000",
        "tex_case": "lower",  # mmd_005000_tex1.png / _nrm / _spec
        "mats": {
            "MT_head1": ("tex1", 0.34),
            "MT_EYE": ("tex1", 0.15),
            "MT_mouth": ("tex1", 0.42),
            "MT_body": ("tex2", 0.38),
            "MT_arm1": ("tex3", 0.38),
            "MT_wing1": ("tex4", 0.46),
        },
        "emissive": ["MT_EYE"],
    },
}


def _tex_path(cfg, tex, suffix):
    if cfg["tex_case"] == "upper":
        fn = f"{cfg['prefix']}_{tex}{suffix}.png"
    else:
        fn = f"{cfg['prefix']}_{tex.lower()}{suffix.lower()}.png"
    return os.path.join(cfg["src_dir"], fn)


def build_materials(which):
    cfg = GODS[which]
    for mat_name, (tex, rough) in cfg["mats"].items():
        mat = bpy.data.materials.get(mat_name)
        if not mat:
            print("WARN missing material", which, mat_name)
            continue
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (620, 0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (260, 0)
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = 0.0

        def tex_node(suffix, non_color, loc):
            n = nt.nodes.new("ShaderNodeTexImage"); n.location = loc
            path = _tex_path(cfg, tex, suffix)
            if os.path.exists(path):
                img = bpy.data.images.load(path, check_existing=True)
                if non_color:
                    img.colorspace_settings.name = "Non-Color"
                n.image = img
            else:
                print("WARN missing tex", path)
            return n

        base = tex_node("", False, (-760, 240))
        col_out = base.outputs["Color"]
        if which == "obelisk":
            hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.location = (-380, 240)
            hsv.inputs["Saturation"].default_value = 1.16
            hsv.inputs["Value"].default_value = 0.85
            nt.links.new(col_out, hsv.inputs["Color"])
            col_out = hsv.outputs["Color"]
            bsdf.inputs["Coat Weight"].default_value = 0.22
            bsdf.inputs["Coat Roughness"].default_value = 0.14
        else:
            # Ra's source textures are very dark warm brown (max R ~51); lift to antique gold
            hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.location = (-520, 240)
            hsv.inputs["Saturation"].default_value = 1.20
            hsv.inputs["Value"].default_value = 1.0
            nt.links.new(col_out, hsv.inputs["Color"])
            gam = nt.nodes.new("ShaderNodeGamma"); gam.location = (-360, 240)
            gam.inputs["Gamma"].default_value = 0.44  # brighten; source texture is very dark
            nt.links.new(hsv.outputs["Color"], gam.inputs["Color"])
            tint = nt.nodes.new("ShaderNodeMixRGB"); tint.location = (-180, 240)
            tint.blend_type = "MULTIPLY"; tint.inputs[0].default_value = 1.0
            tint.inputs[2].default_value = (1.0, 0.83, 0.42, 1)
            nt.links.new(gam.outputs["Color"], tint.inputs[1])
            col_out = tint.outputs["Color"]
            bsdf.inputs["Metallic"].default_value = 0.25
            bsdf.inputs["Coat Weight"].default_value = 0.30
            bsdf.inputs["Coat Roughness"].default_value = 0.12
            if mat_name in ("MT_wing1", "MT_body"):
                bsdf.inputs["Metallic"].default_value = 0.15
        nt.links.new(col_out, bsdf.inputs["Base Color"])

        nrm_img = tex_node("_NRM", True, (-760, -120))
        nrm = nt.nodes.new("ShaderNodeNormalMap"); nrm.location = (-380, -120)
        nrm.inputs["Strength"].default_value = 0.85
        if nrm_img.image:
            nt.links.new(nrm_img.outputs["Color"], nrm.inputs["Color"])
            nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])

        spec_img = tex_node("_SPEC", True, (-760, -420))
        if spec_img.image:
            mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.location = (-380, -420)
            mul.inputs[1].default_value = 0.85
            nt.links.new(spec_img.outputs["Color"], mul.inputs[0])
            nt.links.new(mul.outputs["Value"], bsdf.inputs["Specular IOR Level"])

        if mat_name in cfg["emissive"]:
            bsdf.inputs["Emission Strength"].default_value = 2.0
            # feed the texture straight (without tint) so eyes keep their own colour
            nt.links.new(base.outputs["Color"], bsdf.inputs["Emission Color"])
        if which == "ra" and mat_name == "MT_mouth":
            bsdf.inputs["Emission Strength"].default_value = 0.8
            bsdf.inputs["Emission Color"].default_value = (1.0, 0.35, 0.08, 1)


def load_god(which, rig_name=None):
    cfg = GODS[which]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.collada_import(filepath=cfg["dae"])
    build_materials(which)
    arm = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
    if arm is None:
        raise RuntimeError("no armature in " + which)
    arm.name = rig_name or arm.name
    arm.rotation_mode = "XYZ"
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for o in bpy.context.scene.objects:
        if o.type == "MESH":
            for p in o.data.polygons:
                p.use_smooth = True
    try:
        bpy.ops.file.pack_all()
    except Exception as exc:
        print("pack_all skipped:", exc)
    return arm


def evaluated_bbox(objs=None):
    dg = bpy.context.evaluated_depsgraph_get()
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for o in (objs or bpy.context.scene.objects):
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


def rot_world_rest(arm, bone_name, rotations):
    """Pose bone rotation from rotations about REST armature-space axes (list of (axis, deg))."""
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
    for pb in arm.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
    for bone_name, rots in pose.items():
        if bone_name in arm.pose.bones:
            rot_world_rest(arm, bone_name, rots)
        else:
            print("WARN missing bone:", bone_name)