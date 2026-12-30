"""Import the official Duel Links Slifer, rebuild PBR materials and render an upright pose test.

Run with:
  blender.exe -b --python dl_upright_test.py
"""
import bpy
import math
import os
from mathutils import Vector

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
SRC_DIR = os.path.join(ROOT, "sources", "duel_links", "Slifer the Executive Producer")
DAE = os.path.join(SRC_DIR, "MMD_004999.dae")
OUT_DIR = os.path.join(ROOT, "renders")
os.makedirs(OUT_DIR, exist_ok=True)


def build_materials():
    """Replace Collada Phong materials with textured Principled BSDF + normal/spec maps."""
    # base color, normal, spec per source material
    tex_map = {
        "body01_ma": ("TEX1", 0.38),   # horns / face / tongue / gem / teeth (TEX1 atlas)
        "face_ma": ("TEX1", 0.32),
        "eye_ma": ("TEX1", 0.15),
        "jewelry_ma": ("TEX1", 0.12),
        "tooth_ma": ("TEX1", 0.35),
        "tongue_ma": ("TEX1", 0.45),
        "body02_ma": ("TEX2", 0.36),   # wings, arms, legs
        "claw_ma": ("TEX2", 0.25),
        "body03_ma": ("TEX3", 0.38),   # long body + black belly
    }
    for mat_name, (tex, rough) in tex_map.items():
        mat = bpy.data.materials.get(mat_name)
        if not mat:
            continue
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (500, 0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (160, 0)
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = 0.0

        def tex_node(suffix, non_color, loc):
            n = nt.nodes.new("ShaderNodeTexImage")
            n.location = loc
            path = os.path.join(SRC_DIR, f"MMD_004999_{tex}{suffix}.png")
            if os.path.exists(path):
                img = bpy.data.images.load(path, check_existing=True)
                if non_color:
                    img.colorspace_settings.name = "Non-Color"
                n.image = img
            return n

        base = tex_node("", False, (-420, 220))
        nt.links.new(base.outputs["Color"], bsdf.inputs["Base Color"])

        nrm_img = tex_node("_NRM", True, (-620, -220))
        nrm = nt.nodes.new("ShaderNodeNormalMap")
        nrm.location = (-220, -220)
        nrm.inputs["Strength"].default_value = 0.9
        nt.links.new(nrm_img.outputs["Color"], nrm.inputs["Color"])
        nt.links.new(nrm.outputs["Normal"], bsdf.inputs["Normal"])

        spec_img = tex_node("_SPEC", True, (-620, -520))
        # spec map is greyscale: drive specular level through a multiply
        ramp = nt.nodes.new("ShaderNodeMath")
        ramp.operation = "MULTIPLY"
        ramp.location = (-220, -520)
        ramp.inputs[1].default_value = 0.9
        nt.links.new(spec_img.outputs["Color"], ramp.inputs[0])
        nt.links.new(ramp.outputs["Value"], bsdf.inputs["Specular IOR Level"])

        # eye: add subtle emission so the yellow eye reads in dark scenes
        if mat_name == "eye_ma":
            bsdf.inputs["Emission Strength"].default_value = 1.2
            nt.links.new(base.outputs["Color"], bsdf.inputs["Emission Color"])
        # blue forehead gem: glossy
        if mat_name == "jewelry_ma":
            bsdf.inputs["Roughness"].default_value = 0.08
            bsdf.inputs["Coat Weight"].default_value = 0.6


def add_area(name, loc, energy, size, color=(1, 1, 1), target=(0, 0, 3.2)):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = loc
    d = Vector(target) - Vector(loc)
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return obj


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.collada_import(filepath=DAE)
    build_materials()

    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    arm.rotation_mode = "XYZ"

    # Collada duplicates two pairs of wing membranes (01/02 are identical geometry)
    # -> z-fighting / torn triangles. Keep one of each.
    for dup_name in ("_017_rightWing01_obj", "_009_leftWing01_obj"):
        dup = bpy.data.objects.get(dup_name)
        if dup:
            bpy.data.objects.remove(dup, do_unlink=True)

    # Upright rearing pose: body leans back ~30 deg from vertical, face toward camera
    arm.rotation_euler = (math.radians(-60), 0, 0)
    # tail tip rest y≈4.59 -> after rotation z≈-3.97; lift so it sits near z=0.05
    arm.location = (0, 0, 4.02)
    bpy.context.view_layer.update()

    # world
    scene = bpy.context.scene
    world = bpy.data.worlds.new("World")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.012, 0.016, 0.03, 1)
    bg.inputs["Strength"].default_value = 0.6

    # floor
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    floor = bpy.context.object
    floor.name = "FLOOR"
    fm = bpy.data.materials.new("floor_mat")
    fm.use_nodes = True
    fbsdf = fm.node_tree.nodes["Principled BSDF"]
    fbsdf.inputs["Base Color"].default_value = (0.015, 0.018, 0.028, 1)
    fbsdf.inputs["Roughness"].default_value = 0.32
    floor.data.materials.append(fm)

    # lights: key warm front-left, fill cool right, rim blue back
    add_area("KEY", (-7, -11, 9), 3200, 7, (1.0, 0.86, 0.72), (0, 0, 3.8))
    add_area("FILL", (8, -8, 5), 1400, 8, (0.55, 0.7, 1.0), (0, 0, 3.6))
    add_area("RIM_L", (-6, 5, 8), 2600, 6, (0.35, 0.5, 1.0), (0, 0, 4.2))
    add_area("RIM_R", (6, 4, 7), 2200, 6, (1.0, 0.25, 0.15), (0, 0, 4.0))

    # camera: 3/4 front full body portrait
    cam_data = bpy.data.cameras.new("CAM_HERO")
    cam_data.lens = 50
    cam = bpy.data.objects.new("CAM_HERO", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = (5.2, -14.5, 4.6)
    target = Vector((0, 0.2, 3.3))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()

    # render settings
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 1350
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"

    # save + render
    blend_path = os.path.join(ROOT, "slifer_dl_upright_test.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    scene.render.filepath = os.path.join(OUT_DIR, "dl_upright_test.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)

    # close-up of head / upper torso to inspect official textures
    cam_data2 = bpy.data.cameras.new("CAM_CLOSE")
    cam_data2.lens = 70
    cam2 = bpy.data.objects.new("CAM_CLOSE", cam_data2)
    scene.collection.objects.link(cam2)
    scene.camera = cam2
    cam2.location = (2.4, -8.5, 5.8)
    target2 = Vector((0, -0.9, 5.55))
    cam2.rotation_euler = (target2 - cam2.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 1200
    scene.render.filepath = os.path.join(OUT_DIR, "dl_upright_close.png")
    bpy.ops.render.render(write_still=True)
    print("RENDERED", scene.render.filepath)


if __name__ == "__main__":
    main()