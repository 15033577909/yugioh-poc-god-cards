"""The Winged Dragon of Ra - golden sun cinematic (Blender 4.5 + EEVEE Next).

Opens ra_dl_model.blend (floating hero pose, 138-bone rig, official textures),
builds a sun-temple / Nile-mirror / golden ember stage, layers full rig + camera +
sun-flare + flame + ember animation over 360 frames (12 s @ 30 fps), saves
ra_cinematic.blend.

Run:
  blender.exe -b ra_dl_model.blend --python cinematic/ra_cinematic.py -- --stills 20,120,170,220,280,300,340 --scale 0.5 --samples 8
  blender.exe -b ra_dl_model.blend --python cinematic/ra_cinematic.py -- --bake-only
"""
import bpy
import bmesh
import math
import os
import random
import sys
from mathutils import Vector, Matrix, Quaternion

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
CINE = os.path.join(ROOT, "cinematic", "ra")
FRAMES_DIR = os.path.join(CINE, "frames")
STILLS_DIR = os.path.join(CINE, "stills")
os.makedirs(FRAMES_DIR, exist_ok=True)
os.makedirs(STILLS_DIR, exist_ok=True)

FPS = 30
N = 360
AX = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODE_STILLS = None
SCALE = 1.0
SAMPLES = 16
RENDER = False
BAKE_ONLY = False
if "--stills" in argv:
    MODE_STILLS = [int(x) for x in argv[argv.index("--stills") + 1].split(",")]
if "--scale" in argv:
    SCALE = float(argv[argv.index("--scale") + 1])
if "--samples" in argv:
    SAMPLES = int(argv[argv.index("--samples") + 1])
if "--render" in argv:
    RENDER = True
if "--bake-only" in argv:
    BAKE_ONLY = True

scene = bpy.context.scene
ARM = bpy.data.objects["RA_RIG"]
BASE_LOC = ARM.location.copy()
BASE_Q = {pb.name: pb.rotation_quaternion.copy() for pb in ARM.pose.bones}
BASE_ROT = ARM.rotation_euler.to_quaternion()


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def seg(f, a, b):
    return clamp((f - a) / float(b - a))


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def lerp(a, b, t):
    return a + (b - a) * t


def vlerp(a, b, t):
    return a.lerp(b, t)


# solar flare events: (frame, strength)
FLARES = [(166, 1.0), (272, 1.35), (280, 1.0), (298, 0.9), (312, 0.7), (336, 0.5)]


def flash_env(f):
    v = 0.0
    for tf, s in FLARES:
        if f >= tf:
            dt = f - tf
            v += s * math.exp(-dt / 3.0) * (0.72 + 0.28 * math.cos(dt * 2.6))
    return clamp(v, 0.0, 1.0)


def burst_env(f):
    return smooth(seg(f, 264, 278)) * (1 - 0.70 * smooth(seg(f, 318, 354)))


def eye_value(f):
    v = 0.5
    v = lerp(v, 4.0, smooth(seg(f, 40, 54)))
    v = lerp(v, 2.4, smooth(seg(f, 58, 90)))
    v = lerp(v, 7.2, smooth(seg(f, 260, 276)))
    v = lerp(v, 2.8, smooth(seg(f, 318, 354)))
    return v * (1.0 + 0.07 * math.sin(f * 1.9))


# ----------------------------------------------------------------------------
# 1. clean leftovers
# ----------------------------------------------------------------------------
for o in list(bpy.data.objects):
    if o.name.startswith("CINE_"):
        bpy.data.objects.remove(o, do_unlink=True)

# ----------------------------------------------------------------------------
# 2. world: dusk desert sky, amber horizon, clouds, flash mix
# ----------------------------------------------------------------------------
world = bpy.data.worlds.new("RA_WORLD")
scene.world = world
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()
out_w = nt.nodes.new("ShaderNodeOutputWorld")
bg = nt.nodes.new("ShaderNodeBackground")
nt.links.new(bg.outputs[0], out_w.inputs["Surface"])

tc = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
mr = nt.nodes.new("ShaderNodeMapRange")
mr.inputs["From Min"].default_value = -0.10
mr.inputs["From Max"].default_value = 0.55
mr.inputs["To Min"].default_value = 0.0
mr.inputs["To Max"].default_value = 1.0
nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
grad = nt.nodes.new("ShaderNodeValToRGB")
gr = grad.color_ramp
gr.elements[0].position = 0.0
gr.elements[0].color = (0.115, 0.042, 0.016, 1)
gr.elements[1].position = 1.0
gr.elements[1].color = (0.0012, 0.0016, 0.007, 1)
e = gr.elements.new(0.16); e.color = (0.022, 0.013, 0.022, 1)
e = gr.elements.new(0.40); e.color = (0.006, 0.006, 0.018, 1)
nt.links.new(mr.outputs["Result"], grad.inputs["Fac"])

# wispy cloud noise
mp = nt.nodes.new("ShaderNodeMapping")
mp.inputs["Scale"].default_value = (0.8, 0.8, 1.9)
mp.inputs["Rotation"].default_value = (0.0, 0.0, 0.5)
nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
noise = nt.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 1.9
noise.inputs["Detail"].default_value = 6.0
noise.inputs["Roughness"].default_value = 0.55
noise.inputs["Distortion"].default_value = 0.35
nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
cramp = nt.nodes.new("ShaderNodeValToRGB")
cramp.color_ramp.elements[0].position = 0.46
cramp.color_ramp.elements[0].color = (0, 0, 0, 1)
cramp.color_ramp.elements[1].position = 0.80
cramp.color_ramp.elements[1].color = (1, 1, 1, 1)
nt.links.new(noise.outputs["Fac"], cramp.inputs["Fac"])
cloud_col = nt.nodes.new("ShaderNodeMixRGB")
cloud_col.blend_type = "MULTIPLY"
cloud_col.inputs[0].default_value = 1.0
cloud_col.inputs[1].default_value = (0.30, 0.13, 0.065, 1)
nt.links.new(cramp.outputs["Color"], cloud_col.inputs[2])
sky_add = nt.nodes.new("ShaderNodeMixRGB")
sky_add.blend_type = "ADD"
sky_add.inputs[0].default_value = 1.0
nt.links.new(grad.outputs["Color"], sky_add.inputs[1])
nt.links.new(cloud_col.outputs["Color"], sky_add.inputs[2])
sky_flash = nt.nodes.new("ShaderNodeMixRGB")
sky_flash.blend_type = "MIX"
sky_flash.inputs[2].default_value = (0.42, 0.16, 0.045, 1)
nt.links.new(sky_add.outputs["Color"], sky_flash.inputs[1])
nt.links.new(sky_flash.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 1.0

# ----------------------------------------------------------------------------
# 3. sun disc + halo
# ----------------------------------------------------------------------------


def emission_mat(name, color, strength):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt2 = mat.node_tree
    nt2.nodes.clear()
    o = nt2.nodes.new("ShaderNodeOutputMaterial")
    em = nt2.nodes.new("ShaderNodeEmission")
    em.name = "EM"
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength
    nt2.links.new(em.outputs[0], o.inputs["Surface"])
    return mat, em


def add_sphere(name, loc, radius, segs=32, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=radius, location=loc)
    ob = bpy.context.object
    ob.name = name
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.visible_shadow = False
    return ob


# hot sun core: radial temperature gradient (white-gold centre -> orange-red rim)
sun_core_mat = bpy.data.materials.new("CINE_SUN_CORE_MAT")
sun_core_mat.use_nodes = True
scn = sun_core_mat.node_tree
scn.nodes.clear()
so = scn.nodes.new("ShaderNodeOutputMaterial")
stc = scn.nodes.new("ShaderNodeNewGeometry")
ssub = scn.nodes.new("ShaderNodeVectorMath")
ssub.operation = "SUBTRACT"
ssub.inputs[1].default_value = (0.0, 26.0, 12.2)
scn.links.new(stc.outputs["Position"], ssub.inputs[0])
smul = scn.nodes.new("ShaderNodeVectorMath")
smul.operation = "MULTIPLY"
smul.inputs[1].default_value = (1.0, 0.0, 1.0)  # disc radius in the camera plane (sun disc lies in world XZ)
scn.links.new(ssub.outputs["Vector"], smul.inputs[0])
slen = scn.nodes.new("ShaderNodeVectorMath")
slen.operation = "LENGTH"
scn.links.new(smul.outputs["Vector"], slen.inputs[0])
smap = scn.nodes.new("ShaderNodeMapRange")
smap.inputs["From Min"].default_value = 0.0
smap.inputs["From Max"].default_value = 5.4
scn.links.new(slen.outputs["Value"], smap.inputs["Value"])
scramp = scn.nodes.new("ShaderNodeValToRGB")
scr = scramp.color_ramp
scr.elements[0].position = 0.0
scr.elements[0].color = (1.0, 0.76, 0.30, 1)
scr.elements[1].position = 1.0
scr.elements[1].color = (0.52, 0.075, 0.006, 1)
ee = scr.elements.new(0.45); ee.color = (1.0, 0.52, 0.11, 1)
ee = scr.elements.new(0.76); ee.color = (0.95, 0.27, 0.03, 1)
scn.links.new(smap.outputs["Result"], scramp.inputs["Fac"])
sem = scn.nodes.new("ShaderNodeEmission")
sem.name = "SUN_CORE_EM"
sem.inputs["Strength"].default_value = 2.0
scn.links.new(scramp.outputs["Color"], sem.inputs["Color"])
scn.links.new(sem.outputs[0], so.inputs["Surface"])
sun_core_em = sem
sun_halo_mat, sun_halo_em = emission_mat("CINE_SUN_HALO_MAT", (1.0, 0.28, 0.05), 0.55)
sun_core = add_sphere("CINE_SUN_CORE", (0.0, 26.0, 12.2), 5.4)
sun_core.data.materials.append(sun_core_mat)
sun_halo = add_sphere("CINE_SUN_HALO", (0.0, 27.0, 12.2), 7.0)
sun_halo.data.materials.append(sun_halo_mat)
sun_halo.hide_render = True  # halo sphere rendered as a flat disc; the bloom handles the halo instead

# ----------------------------------------------------------------------------
# 4. floor: dark mirror water + obelisks + far pyramids
# ----------------------------------------------------------------------------
bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0))
floor = bpy.context.object
floor.name = "CINE_WATER"
fm = bpy.data.materials.new("CINE_WATER_MAT")
fm.use_nodes = True
fnt = fm.node_tree
fb = fnt.nodes["Principled BSDF"]
fb.inputs["Base Color"].default_value = (0.016, 0.011, 0.006, 1)
fb.inputs["Metallic"].default_value = 0.55
fb.inputs["Roughness"].default_value = 0.085
fb.inputs["Coat Weight"].default_value = 0.80
fb.inputs["Coat Roughness"].default_value = 0.03
ftc = fnt.nodes.new("ShaderNodeTexCoord")
fmap = fnt.nodes.new("ShaderNodeMapping")
fmap.inputs["Scale"].default_value = (0.55, 0.55, 0.55)
fnt.links.new(ftc.outputs["Object"], fmap.inputs["Vector"])
fnoise = fnt.nodes.new("ShaderNodeTexNoise")
fnoise.inputs["Scale"].default_value = 1.6
fnoise.inputs["Detail"].default_value = 4.0
fnoise.inputs["Roughness"].default_value = 0.55
fnt.links.new(fmap.outputs["Vector"], fnoise.inputs["Vector"])
fbump = fnt.nodes.new("ShaderNodeBump")
fbump.inputs["Strength"].default_value = 0.22
fbump.inputs["Distance"].default_value = 0.12
fnt.links.new(fnoise.outputs["Fac"], fbump.inputs["Height"])
fnt.links.new(fbump.outputs["Normal"], fb.inputs["Normal"])
floor.data.materials.append(fm)

# sandstone for obelisks
sand_mat = bpy.data.materials.new("CINE_SAND_MAT")
sand_mat.use_nodes = True
sb = sand_mat.node_tree.nodes["Principled BSDF"]
sb.inputs["Base Color"].default_value = (0.032, 0.022, 0.014, 1)
sb.inputs["Roughness"].default_value = 0.80
sb.inputs["Metallic"].default_value = 0.0

far_mat = bpy.data.materials.new("CINE_FAR_MAT")
far_mat.use_nodes = True
fb2 = far_mat.node_tree.nodes["Principled BSDF"]
fb2.inputs["Base Color"].default_value = (0.010, 0.008, 0.008, 1)
fb2.inputs["Roughness"].default_value = 0.92

for i, (px, py, ph) in enumerate([(-6.8, 4.8, 5.4), (-4.9, 6.4, 4.1), (4.9, 6.6, 4.7),
                                   (7.0, 5.0, 5.8), (-8.6, 3.0, 3.1), (8.7, 3.2, 3.5)]):
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.44, radius2=0.24, depth=ph, location=(px, py, ph / 2))
    ob = bpy.context.object
    ob.name = f"CINE_OBELISK_{i}"
    ob.rotation_euler = (0, 0, math.radians(45))
    bevel = ob.modifiers.new("BEV", "BEVEL")
    bevel.width = 0.03
    bevel.segments = 2
    ob.data.materials.append(sand_mat)

# distant pyramids
for i, (px, py, base, ph) in enumerate([(-9.5, 17.0, 4.8, 5.6), (9.8, 17.5, 5.2, 6.2), (0.5, 22.0, 4.2, 5.0)]):
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=base, radius2=0.02, depth=ph, location=(px, py, ph / 2))
    ob = bpy.context.object
    ob.name = f"CINE_PYRAMID_{i}"
    ob.rotation_euler = (0, 0, math.radians(42))
    ob.data.materials.append(far_mat)

# ----------------------------------------------------------------------------
# 5. lights
# ----------------------------------------------------------------------------


def add_area(name, loc, target, energy, size, color):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    ob = bpy.data.objects.new(name, data)
    scene.collection.objects.link(ob)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return ob


LC = {}
for nm, loc, tgt, en, sz, col, fg, rg in [
    ("CINE_KEY",   (-6.5, -9.5, 9.0), (0.0, -0.8, 4.2), 900,  6.0, (1.0, 0.80, 0.55), 0.12, 0.30),
    ("CINE_FILL",  (7.0, -8.0, 5.5),  (0.0, -0.8, 4.2), 190,  8.0, (1.0, 0.55, 0.28), 0.12, 0.25),
    ("CINE_RIML",  (-8.0, 4.5, 9.0),  (0.0, -0.6, 4.4), 2700, 6.0, (1.0, 0.68, 0.34), 0.20, 0.35),
    ("CINE_RIMR",  (8.0, 4.5, 8.5),   (0.0, -0.6, 4.4), 2200, 6.0, (1.0, 0.48, 0.18), 0.20, 0.35),
    ("CINE_TOP",   (0.3, 5.5, 12.0),  (0.0, -0.7, 4.6), 1250, 7.0, (1.0, 0.70, 0.36), 0.15, 0.30),
    ("CINE_UNDER", (0.0, -3.0, 0.35), (0.0, -0.8, 4.0), 160,  4.5, (1.0, 0.42, 0.12), 0.15, 0.35),
]:
    ob = add_area(nm, loc, tgt, en, sz, col)
    LC[nm] = (ob, en, fg, rg)

# ----------------------------------------------------------------------------
# 6. golden flame pillars (shared transparent emissive material)
# ----------------------------------------------------------------------------
flame_mat = bpy.data.materials.new("CINE_FLAME_MAT")
flame_mat.use_nodes = True
flnt = flame_mat.node_tree
flnt.nodes.clear()
fo = flnt.nodes.new("ShaderNodeOutputMaterial")
ftr = flnt.nodes.new("ShaderNodeBsdfTransparent")
fem = flnt.nodes.new("ShaderNodeEmission")
fem.name = "FLAME_EM"
fem.inputs["Color"].default_value = (1.0, 0.42, 0.10, 1)
fem.inputs["Strength"].default_value = 2.4
fmix = flnt.nodes.new("ShaderNodeMixShader")
fmix.inputs[0].default_value = 0.50
flnt.links.new(ftr.outputs[0], fmix.inputs[1])
flnt.links.new(fem.outputs[0], fmix.inputs[2])
flnt.links.new(fmix.outputs[0], fo.inputs["Surface"])
try:
    flame_mat.surface_render_method = "BLENDED"
except Exception:
    flame_mat.blend_method = "BLEND"

FLAMES = []
for i, (fx, fy, fh, fw) in enumerate([]):  # flat flame quads read as ugly light bars -> disabled
    me = bpy.data.meshes.new(f"CINE_FLAME_{i}_MESH")
    me.from_pydata([(-fw / 2, 0, 0), (fw / 2, 0, 0), (fw / 2, 0, fh), (-fw / 2, 0, fh)], [], [(0, 1, 2, 3)])
    me.materials.append(flame_mat)
    ob = bpy.data.objects.new(f"CINE_FLAME_{i}", me)
    scene.collection.objects.link(ob)
    ob.location = (fx, fy, 0.0)
    ob.visible_shadow = False
    FLAMES.append((ob, fx, fy, fh, fw, i * 1.37))


# ----------------------------------------------------------------------------
# 7. rings + sparks + embers
# ----------------------------------------------------------------------------
def make_ring_mesh(name, width=0.022, segs=128):
    verts, faces = [], []
    for i in range(segs):
        a0 = math.tau * i / segs
        a1 = math.tau * (i + 1) / segs
        for a in (a0, a1):
            c, s = math.cos(a), math.sin(a)
            verts.append((c, s, 0.0))
            verts.append((c * (1 - width), s * (1 - width), 0.0))
    for i in range(segs):
        j = (i + 1) % segs
        a, b = i * 2, j * 2
        faces.append((a, a + 1, b + 1)); faces.append((a, b + 1, b))
        faces.append((a, b, b + 1)); faces.append((a + 1, b + 1, a)); faces.append((a, b + 1, a + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    return me


def make_ring(name, width, loc, rot=(0, 0, 0), color=(1.0, 0.66, 0.24)):
    mat, em = emission_mat(name + "_MAT", color, 0.0)
    ob = bpy.data.objects.new(name, make_ring_mesh(name + "_MESH", width, 128))
    ob.data.materials.append(mat)
    ob.location = loc
    ob.rotation_euler = rot
    scene.collection.objects.link(ob)
    ob.visible_shadow = False
    return ob, em


ring_v, ring_v_em = make_ring("CINE_RING_AIR", 0.014, (0.0, -0.25, 4.35), (math.radians(90), 0, 0))
ring_g_land, ring_g_land_em = make_ring("CINE_RING_LAND", 0.018, (0.0, -0.8, 0.06), (0, 0, 0))
ring_g_burst, ring_g_burst_em = make_ring("CINE_RING_BURST", 0.026, (0.0, -0.8, 0.09), (0, 0, 0))
ring_h1, ring_h1_em = make_ring("CINE_RING_H1", 0.011, (0.0, -0.3, 2.35), (0, 0, 0))
ring_h2, ring_h2_em = make_ring("CINE_RING_H2", 0.011, (0.0, -0.3, 3.70), (0, 0, 0))
ring_h3, ring_h3_em = make_ring("CINE_RING_H3", 0.011, (0.0, -0.3, 5.05), (0, 0, 0))


def ico_mesh(name, radius=1.0, sub=1):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=radius)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


spark_mat_g, spark_em_g = emission_mat("CINE_SPARK_G", (1.0, 0.58, 0.16), 28.0)
spark_mat_w, spark_em_w = emission_mat("CINE_SPARK_W", (1.0, 0.86, 0.62), 22.0)
spark_mesh_g = ico_mesh("CINE_SPARK_MESH_G", 1.0, 1)
spark_mesh_w = ico_mesh("CINE_SPARK_MESH_W", 1.0, 1)
spark_mesh_g.materials.append(spark_mat_g)
spark_mesh_w.materials.append(spark_mat_w)

rnd_s = random.Random(1904)
SPARKS = []
SPARK_ORIGIN = Vector((0.0, -0.25, 4.55))
for i in range(120):
    gold = (i % 5 != 0)
    ob = bpy.data.objects.new(f"CINE_SPARK_{i:02d}", spark_mesh_g if gold else spark_mesh_w)
    scene.collection.objects.link(ob)
    ob.visible_shadow = False
    ang = rnd_s.uniform(0, math.tau)
    up = rnd_s.uniform(0.05, 1.0)
    dirv = Vector((math.cos(ang) * 0.95, math.sin(ang) * 0.6, up)).normalized()
    radius = rnd_s.uniform(1.6, 7.2)
    p0 = SPARK_ORIGIN + Vector((rnd_s.uniform(-0.7, 0.7), rnd_s.uniform(-0.5, 0.5), rnd_s.uniform(-0.9, 0.9)))
    p1 = SPARK_ORIGIN + dirv * radius + Vector((0, 0, 0.12 * radius))
    t0 = rnd_s.randint(266, 286)
    life = rnd_s.randint(16, 32)
    s0 = rnd_s.uniform(0.004, 0.012) if gold else rnd_s.uniform(0.003, 0.008)
    SPARKS.append((ob, t0, life, p0, p1, s0, s0 * rnd_s.uniform(1.5, 2.3)))
for i in range(56):
    gold = (i % 2 == 0)
    ob = bpy.data.objects.new(f"CINE_SPARK_B{i:02d}", spark_mesh_g if gold else spark_mesh_w)
    scene.collection.objects.link(ob)
    ob.visible_shadow = False
    ang = rnd_s.uniform(0, math.tau)
    up = rnd_s.uniform(0.0, 1.0)
    dirv = Vector((math.cos(ang) * 1.0, math.sin(ang) * 0.55, up)).normalized()
    radius = rnd_s.uniform(1.0, 5.6)
    p0 = SPARK_ORIGIN + Vector((rnd_s.uniform(-0.8, 0.8), rnd_s.uniform(-0.5, 0.5), rnd_s.uniform(-1.0, 1.0)))
    p1 = p0 + dirv * radius + Vector((0, 0, 0.10 * radius))
    t0 = rnd_s.randint(274, 296)
    life = rnd_s.randint(14, 28)
    s0 = rnd_s.uniform(0.0035, 0.009) if gold else rnd_s.uniform(0.0025, 0.006)
    SPARKS.append((ob, t0, life, p0, p1, s0, s0 * rnd_s.uniform(1.5, 2.2)))

# ambient golden embers rising all the time
ember_mat, ember_em = emission_mat("CINE_EMBER_MAT", (1.0, 0.52, 0.14), 9.0)
ember_mesh = ico_mesh("CINE_EMBER_MESH", 1.0, 1)
ember_mesh.materials.append(ember_mat)
rnd_e = random.Random(1888)
EMBERS = []
for i in range(88):
    ob = bpy.data.objects.new(f"CINE_EMBER_{i:02d}", ember_mesh)
    scene.collection.objects.link(ob)
    ob.visible_shadow = False
    x0 = rnd_e.uniform(-5.8, 5.8)
    y0 = rnd_e.uniform(-4.8, 3.2)
    phase = rnd_e.uniform(0, 9.0)
    speed = rnd_e.uniform(0.018, 0.048)
    size = rnd_e.uniform(0.006, 0.015)
    sway_a = rnd_e.uniform(0.3, 0.9)
    sway_f = rnd_e.uniform(0.02, 0.05)
    swp = rnd_e.uniform(0, 6.28)
    EMBERS.append((ob, x0, y0, phase, speed, size, sway_a, sway_f, swp))

# ----------------------------------------------------------------------------
# 8. eyes / mouth emission
# ----------------------------------------------------------------------------
def principled(mat):
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    raise RuntimeError("no principled in " + mat.name)


eye_bsdf = principled(bpy.data.materials["MT_EYE"])
eye_bsdf.inputs["Emission Color"].default_value = (1.0, 0.55, 0.12, 1)
mouth_bsdf = principled(bpy.data.materials["MT_mouth"])
mouth_bsdf.inputs["Emission Color"].default_value = (1.0, 0.36, 0.07, 1)
mouth_bsdf.inputs["Emission Strength"].default_value = 0.8

# ----------------------------------------------------------------------------
# 9. rig animation
# ----------------------------------------------------------------------------
TAIL_BONES = [f"tail{i}" for i in range(1, 23)]
ANIM_BONES = [
    "leftShoulder", "rightShoulder", "leftArm", "rightArm", "leftForeArm", "rightForeArm",
    "leftHand", "rightHand",
    "leftWing", "rightWing", "leftUpperWing", "rightUpperWing", "leftForeWing", "rightForeWing",
    "leftWing3", "rightWing3",
    "spine", "spine1", "spine2", "neck", "neck1", "head", "chin",
    "leftThigh", "rightThigh", "leftleg", "rightleg", "leftShin", "rightShin", "leftFoot", "rightFoot",
] + TAIL_BONES
ANIM_BONES = [n for n in ANIM_BONES if n in ARM.pose.bones]
CONST_TAIL_Y = {i: 11.0 * math.sin(i * 0.62 + 0.35) for i in range(1, 23)}


def add(bone, rots):
    if bone not in ARM.pose.bones or not rots:
        return
    pb = ARM.pose.bones[bone]
    rest = pb.bone.matrix_local.to_3x3()
    R = Matrix.Identity(3)
    for axis, deg in rots:
        if abs(deg) < 1e-6:
            continue
        R = Matrix.Rotation(math.radians(deg), 3, Vector(AX[axis])) @ R
    add_l = (rest.inverted() @ R @ rest).to_quaternion()
    pb.rotation_quaternion = add_l @ BASE_Q[bone]


def rig_state(f):
    for name in ANIM_BONES:
        ARM.pose.bones[name].rotation_quaternion = BASE_Q[name].copy()

    p_desc = 1 - ease_out(seg(f, 54, 164))
    landed = 1 - p_desc
    fold = 1 - smooth(seg(f, 76, 156))       # wings folded in sky -> spread
    afold = 1 - smooth(seg(f, 96, 160))      # arms tucked -> open
    straight = 1 - smooth(seg(f, 60, 152))   # tail straight trailing -> curled S
    arrive = smooth(seg(f, 148, 166)) * (1 - smooth(seg(f, 166, 206)))
    look_down = 1 - smooth(seg(f, 90, 150))
    roar = smooth(seg(f, 258, 276)) * (1 - 0.75 * smooth(seg(f, 318, 354)))
    burst = smooth(seg(f, 260, 278)) * (1 - 0.70 * smooth(seg(f, 320, 356)))
    mouth_open = smooth(seg(f, 122, 162))
    idle = landed

    bob = 0.11 * math.sin(2 * math.pi * (f - 164) / 84) * idle + 0.035 * math.sin(f * 2.9) * roar
    z_off = 7.3 * p_desc - 0.28 * arrive + bob
    y_off = 7.8 * p_desc
    x_off = 0.45 * p_desc
    yaw = math.radians(-16) * p_desc + math.radians(1.2) * math.sin(2 * math.pi * f / 210) * idle
    tilt = math.radians(4.5) * p_desc
    return None, None  # placeholder (not used; rig offsets computed in apply via rig_offset)


def rig_offset(f):
    p_desc = 1 - ease_out(seg(f, 54, 164))
    arrived = smooth(seg(f, 148, 166)) * (1 - smooth(seg(f, 166, 206)))
    idle = 1 - p_desc
    roar = smooth(seg(f, 258, 276)) * (1 - 0.75 * smooth(seg(f, 318, 354)))
    bob = 0.11 * math.sin(2 * math.pi * (f - 164) / 84) * idle + 0.035 * math.sin(f * 2.9) * roar
    return Vector((0.45 * p_desc, 7.8 * p_desc, 7.3 * p_desc - 0.28 * arrived + bob))


def pose_ra(f):
    for name in ANIM_BONES:
        ARM.pose.bones[name].rotation_quaternion = BASE_Q[name].copy()

    p_desc = 1 - ease_out(seg(f, 54, 164))
    landed = 1 - p_desc
    fold = 1 - smooth(seg(f, 76, 156))
    afold = 1 - smooth(seg(f, 96, 160))
    straight = 1 - smooth(seg(f, 60, 152))
    look_down = 1 - smooth(seg(f, 90, 150))
    roar = smooth(seg(f, 258, 276)) * (1 - 0.75 * smooth(seg(f, 318, 354)))
    burst = smooth(seg(f, 260, 278)) * (1 - 0.70 * smooth(seg(f, 320, 356)))
    mouth_open = smooth(seg(f, 122, 162))
    idle = landed

    # wing beat
    beat = math.sin(2 * math.pi * (f - 164) / 46.0)
    beat_e = math.sin(2 * math.pi * (f - 164) / 46.0 - 0.7)
    beat_3 = math.sin(2 * math.pi * (f - 164) / 46.0 - 1.3)
    desc_beat = math.sin(f * 0.25)
    w_amp = 7.5 * idle + 6.5 * (1 - idle)
    w_sig = beat * idle + desc_beat * (1 - idle)

    # --- wings: fold -> spread, beat, flare at burst
    add("leftWing", [("Z", 48 * fold - 10 * burst), ("Y", 32 * fold - 16 * burst - w_amp * w_sig)])
    add("rightWing", [("Z", -48 * fold + 10 * burst), ("Y", -32 * fold + 16 * burst + w_amp * w_sig)])
    add("leftUpperWing", [("Z", 22 * fold - 6 * burst), ("Y", 12 * fold - 9 * burst - 0.45 * w_amp * beat_e * idle)])
    add("rightUpperWing", [("Z", -22 * fold + 6 * burst), ("Y", -12 * fold + 9 * burst + 0.45 * w_amp * beat_e * idle)])
    add("leftForeWing", [("Z", 22 * fold), ("Y", 8 * fold - 11 * burst - 0.55 * w_amp * beat_e)])
    add("rightForeWing", [("Z", -22 * fold), ("Y", -8 * fold + 11 * burst + 0.55 * w_amp * beat_e)])
    add("leftWing3", [("Z", 14 * fold), ("Y", -6 * burst - 0.4 * w_amp * beat_3)])
    add("rightWing3", [("Z", -14 * fold), ("Y", 6 * burst + 0.4 * w_amp * beat_3)])

    # --- arms: tucked -> open -> raised at burst
    add("leftShoulder", [("Z", -8 * afold)])
    add("rightShoulder", [("Z", 8 * afold)])
    add("leftArm", [("Z", -36 * afold + 10 * burst), ("Y", 22 * afold - 16 * burst - 2.0 * beat * idle)])
    add("rightArm", [("Z", 36 * afold - 10 * burst), ("Y", -22 * afold + 16 * burst + 2.0 * beat * idle)])
    add("leftForeArm", [("X", 14 * afold - 12 * burst), ("Z", 4 * afold)])
    add("rightForeArm", [("X", 14 * afold - 12 * burst), ("Z", -4 * afold)])
    add("leftHand", [("X", -6 * burst)])
    add("rightHand", [("X", -6 * burst)])

    # --- torso / neck / head / beak
    add("spine", [("X", 3 * look_down - 3 * burst + 0.8 * beat * idle)])
    add("spine1", [("X", 3 * look_down - 3.5 * burst + 0.6 * beat * idle)])
    add("spine2", [("X", 2 * look_down - 2.5 * burst - 0.6 * beat * idle)])
    add("neck", [("X", 5 * look_down - 3.0 * roar)])
    add("neck1", [("X", 5 * look_down - 3.0 * roar)])
    add("head", [("X", 6 * look_down - 5.5 * roar + 0.8 * math.sin(f * 2.6) * roar)])
    add("chin", [("X", -20 * (1 - mouth_open) + 10 * roar + 1.6 * math.sin(f * 2.9) * roar)])

    # --- legs slight dangle
    add("leftThigh", [("X", -4 * beat * idle - 7 * burst)])
    add("rightThigh", [("X", -4 * beat_e * idle - 7 * burst)])
    add("leftleg", [("X", 5 * burst)])
    add("rightleg", [("X", 5 * burst)])

    # --- tail: straight trailing in the sky, curled S hero, travelling wave
    wave_amp = (0.65 * idle + 0.45) * (1.0 + 0.9 * burst)
    for i in TAIL_BONES:
        k = int(i[4:])
        wv = (3.2 + 3.4 * (k / 22.0)) * wave_amp * math.sin(2 * math.pi * (f - 164) / 46.0 - k * 0.44)
        straight_kick = -1.0  # placeholder for readability
        add(i, [("X", 6.4 * straight - 1.6 * burst * math.sin(f * 0.21 - k * 0.3)),
                ("Y", -CONST_TAIL_Y[k] * straight + wv)])


# ----------------------------------------------------------------------------
# 10. camera
# ----------------------------------------------------------------------------
C_POINT = Vector((0.0, -1.15, 3.45))
HEAD_POINT = Vector((0.0, -0.15, 4.95))


def cam_state(f):
    p_desc = 1 - ease_out(seg(f, 54, 164))
    if f <= 78:  # SHOT A: low angle on sun + descending silhouette
        t = (f - 1) / 77.0
        e = smooth(t)
        pos = vlerp(Vector((1.8, -6.8, 0.45)), Vector((0.8, -6.2, 0.55)), e)
        tgt = Vector((0.35 * p_desc, -1.0 + 7.8 * p_desc, 3.4 + 7.0 * p_desc))
        lens = lerp(24.0, 29.0, e)
        roll = 0.0
        fstop = 5.6
    elif f <= 170:  # SHOT B: descent & arrival
        t = (f - 79) / 91.0
        e = smooth(t)
        pos = vlerp(Vector((-5.8, -10.4, 1.15)), Vector((-2.7, -11.8, 1.60)), e)
        tgt = Vector((0.3 * p_desc, -1.0 + 7.8 * p_desc, 3.25 + 6.8 * p_desc - 0.15 * e))
        lens = lerp(27.0, 33.0, e)
        roll = lerp(-2.0, 0.0, e)
        fstop = 5.6
    elif f <= 262:  # SHOT C: hero orbit
        t = (f - 171) / 91.0
        e = smooth(t)
        ang = math.radians(lerp(-24.0, 22.0, e))
        R = lerp(12.8, 11.4, e)
        pos = Vector((C_POINT.x + math.sin(ang) * R, C_POINT.y - math.cos(ang) * R, lerp(1.4, 1.95, e)))
        tgt = Vector((C_POINT.x, C_POINT.y, C_POINT.z + 0.05))
        lens = lerp(35.0, 40.0, e)
        roll = lerp(0.6, -0.4, e)
        fstop = 5.0
    elif f <= 290:  # SHOT D1: push-in 3/4 profile roar close-up (beak opens upward toward the sun)
        t = smooth((f - 263) / 26.0)
        pos = vlerp(Vector((3.7, -7.1, 4.50)), Vector((2.75, -5.95, 4.92)), t)
        tgt = HEAD_POINT + Vector((0.0, 0.10, 0.02 + 0.08 * t))
        lens = lerp(40.0, 47.0, t)
        roll = lerp(-1.2, 0.0, t)
        fstop = 2.8
    elif f <= 318:  # SHOT D2: low wide burst
        t = (f - 291) / 27.0
        e = smooth(t)
        pos = vlerp(Vector((1.9, -9.9, 0.55)), Vector((1.0, -10.7, 0.68)), e)
        tgt = Vector((0.0, -1.25, 3.55))
        lens = lerp(22.0, 25.0, e)
        roll = 0.0
        fstop = 5.6
    else:  # SHOT E: pull-back title hero
        t = (f - 319) / 41.0
        e = smooth(t)
        pos = vlerp(Vector((1.8, -12.6, 1.85)), Vector((0.6, -14.9, 2.15)), e)
        tgt = Vector((0.0, -1.15, 3.50))
        lens = lerp(38.0, 34.0, e)
        roll = 0.0
        fstop = 5.6
    return pos, tgt, lens, roll, fstop


def shake_env(f):
    v = 0.06 * flash_env(f) + 0.10 * burst_env(f)
    if f >= 166:
        v += 0.20 * math.exp(-(f - 166) / 4.5)
    return clamp(v, 0.0, 0.5)


cam_data = bpy.data.cameras.new("CINE_CAM")
cam_data.sensor_width = 36.0
cam = bpy.data.objects.new("CINE_CAM", cam_data)
scene.collection.objects.link(cam)
cam.rotation_mode = "QUATERNION"
scene.camera = cam
cam_data.dof.use_dof = True

# ----------------------------------------------------------------------------
# 11. per-frame state
# ----------------------------------------------------------------------------


def apply_frame(f):
    pose_ra(f)
    off = rig_offset(f)
    ARM.location = BASE_LOC + off
    p_desc = 1 - ease_out(seg(f, 54, 164))
    idle = 1 - p_desc
    yaw = math.radians(-16) * p_desc + math.radians(1.2) * math.sin(2 * math.pi * f / 210) * idle
    tilt = math.radians(4.5) * p_desc
    q_yaw = Quaternion((0, 0, 1), yaw)
    q_tilt = Quaternion((1, 0, 0), tilt)
    ARM.rotation_mode = "QUATERNION"
    ARM.rotation_quaternion = q_yaw @ q_tilt @ BASE_ROT

    pos, tgt, lens, roll, fstop = cam_state(f)
    sh = shake_env(f)
    if sh > 0:
        dx = (math.sin(f * 3.1 + 1.3) * 0.6 + math.sin(f * 7.7) * 0.4) * sh
        dz = (math.cos(f * 2.7) * 0.5 + math.sin(f * 9.1) * 0.35) * sh
        pos = pos + Vector((dx, 0, dz))
        tgt = tgt + Vector((dx * 0.3, 0, dz * 0.3))
    pos = pos + Vector((0.04 * math.sin(f * 0.11), 0, 0.03 * math.sin(f * 0.17)))
    cam.location = pos
    q = (tgt - pos).to_track_quat("-Z", "Y")
    if abs(roll) > 1e-4:
        q = q @ Quaternion((0, 0, 1), math.radians(roll))
    cam.rotation_quaternion = q
    cam_data.lens = lens
    cam_data.dof.focus_distance = (tgt - pos).length
    cam_data.dof.aperture_fstop = fstop

    fl = flash_env(f)
    rb = burst_env(f)
    for nm, (ob, en, fg, rg) in LC.items():
        ob.data.energy = en * (1.0 + fg * fl + rg * rb) * (1.0 + 0.03 * math.sin(f * 1.3))
    sky_flash.inputs[0].default_value = clamp(0.12 * fl + 0.08 * rb, 0.0, 0.34)
    bg.inputs[1].default_value = 0.52 + 0.25 * fl + 0.15 * rb
    sun_core_em.inputs["Strength"].default_value = 2.0 + 1.2 * fl + 2.0 * rb
    sun_halo_em.inputs["Strength"].default_value = 0.42 + 0.30 * fl + 0.50 * rb

    eye_bsdf.inputs["Emission Strength"].default_value = eye_value(f)
    roar = smooth(seg(f, 258, 276)) * (1 - 0.75 * smooth(seg(f, 318, 354)))
    mouth_bsdf.inputs["Emission Strength"].default_value = 0.8 + 5.0 * roar + 1.0 * rb
    fem.inputs["Strength"].default_value = 2.2 + 2.0 * fl + 6.5 * rb
    ember_em.inputs["Strength"].default_value = 9.0 + 7.0 * rb
    spark_em_g.inputs["Strength"].default_value = 28.0 * (0.35 + 0.65 * clamp(rb * 1.3))
    spark_em_w.inputs["Strength"].default_value = 22.0 * (0.35 + 0.65 * clamp(rb * 1.3))

    # flames flicker
    for ob, fx, fy, fh, fw, ph in FLAMES:
        ob.scale = (1.0 + 0.10 * math.sin(f * 0.21 + ph), 1.0,
                    1.0 + 0.18 * math.sin(f * 0.27 + ph * 1.7) + 0.35 * rb)
        ob.location.x = fx + 0.12 * math.sin(f * 0.09 + ph)
        ob.rotation_euler = (0, 0.06 * math.sin(f * 0.13 + ph), 0)

    # ambient embers rising & looping
    for ob, x0, y0, phase, speed, size, sway_a, sway_f, swp in EMBERS:
        ob.hide_render = False
        z = 0.25 + ((phase + (f - 1) * speed) % 8.7)
        x = x0 + sway_a * math.sin((f - 1) * sway_f + swp)
        y = y0 + sway_a * 0.5 * math.cos((f - 1) * sway_f * 0.8 + swp)
        ob.location = (x, y, z)
        sc_e = size * (0.8 + 0.25 * math.sin(f * 0.37 + phase * 2.0))
        ob.scale = (sc_e, sc_e, sc_e)

    for ob, t0, life, p0, p1, s0, s1 in SPARKS:
        if f < t0 or f > t0 + life + 1:
            ob.hide_render = True
            ob.location = p0
            ob.scale = (s0, s0, s0)
        else:
            ob.hide_render = False
            t = clamp((f - t0) / float(life))
            te = 1 - (1 - t) ** 2
            ob.location = p0.lerp(p1, te)
            sc = lerp(s0 * 0.6, s1, te) * (0.25 + 0.75 * (1 - t) ** 0.5)
            ob.scale = (sc, sc, sc)

    # arrival ground ring
    if 164 <= f <= 186:
        st_l = 15.0 * (1 - smooth(seg(f, 166, 184)))
        t = ease_out(seg(f, 164, 182))
        r = 0.6 + 6.2 * t
        ring_g_land.scale = (r, r, r)
        ring_g_land_em.inputs["Strength"].default_value = st_l
        ring_g_land.hide_render = st_l < 0.4
    else:
        ring_g_land.hide_render = True
        ring_g_land.scale = (0.3, 0.3, 0.3)
        ring_g_land_em.inputs["Strength"].default_value = 0.0

    # vertical burst ring
    if 270 <= f <= 300:
        st_v = 18.0 * (1 - smooth(seg(f, 280, 299)))
        t = ease_out(seg(f, 270, 298))
        r = 0.4 + 3.9 * t
        ring_v.scale = (r, r, r)
        ring_v_em.inputs["Strength"].default_value = st_v
        ring_v.hide_render = st_v < 0.4
    else:
        ring_v.hide_render = True
        ring_v.scale = (0.2, 0.2, 0.2)
        ring_v_em.inputs["Strength"].default_value = 0.0

    # burst ground ring
    if 268 <= f <= 304:
        st_g = 22.0 * (1 - smooth(seg(f, 272, 303)))
        t = ease_out(seg(f, 268, 302))
        r = 1.0 + 8.0 * t
        ring_g_burst.scale = (r, r, r)
        ring_g_burst_em.inputs["Strength"].default_value = st_g
        ring_g_burst.hide_render = st_g < 0.4
    else:
        ring_g_burst.hide_render = True
        ring_g_burst.scale = (0.3, 0.3, 0.3)
        ring_g_burst_em.inputs["Strength"].default_value = 0.0

    for ob, emn, delay in ((ring_h1, ring_h1_em, 0), (ring_h2, ring_h2_em, 3), (ring_h3, ring_h3_em, 6)):
        f0 = 270 + delay
        if f0 <= f <= f0 + 28:
            st_h = 13.0 * (1 - smooth(seg(f, f0 + 6, f0 + 27)))
            t = ease_out(seg(f, f0, f0 + 26))
            r = 0.6 + 3.9 * t
            ob.scale = (r, r, r)
            emn.inputs["Strength"].default_value = st_h
            ob.hide_render = st_h < 0.4
        else:
            ob.hide_render = True
            ob.scale = (0.2, 0.2, 0.2)
            emn.inputs["Strength"].default_value = 0.0


# ----------------------------------------------------------------------------
# 12. render settings
# ----------------------------------------------------------------------------
sc = scene
sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.render.fps = FPS
sc.frame_start = 1
sc.frame_end = N
sc.eevee.taa_render_samples = SAMPLES
sc.eevee.use_raytracing = True
try:
    sc.eevee.ray_tracing_method = "SCREEN"
    sc.eevee.ray_tracing_options.resolution_scale = "1"
except Exception as ex:
    print("raytracing opts:", ex)
sc.eevee.use_shadows = True
try:
    sc.eevee.shadow_pool_size = "1024"
    sc.eevee.shadow_resolution_scale = 0.75
    for nm in ("CINE_FILL", "CINE_RIMR", "CINE_TOP", "CINE_UNDER"):
        LC[nm][0].data.use_shadow = False
except Exception as ex:
    print("shadow opts:", ex)
sc.render.resolution_x = 1920
sc.render.resolution_y = 1080
sc.render.resolution_percentage = int(round(100 * SCALE))
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.image_settings.compression = 30
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
sc.view_settings.exposure = 0.0

try:
    sc.use_nodes = True
    ct = sc.node_tree
    ct.nodes.clear()
    rl = ct.nodes.new("CompositorNodeRLayers")
    gl = ct.nodes.new("CompositorNodeGlare")
    gl.glare_type = "BLOOM"
    gl.quality = "HIGH"
    gl.threshold = 1.0
    gl.size = 7
    gl.mix = 0.0
    comp = ct.nodes.new("CompositorNodeComposite")
    ct.links.new(rl.outputs["Image"], gl.inputs["Image"])
    ct.links.new(gl.outputs["Image"], comp.inputs["Image"])
    print("COMPOSITOR_BLOOM_OK")
except Exception as ex:
    print("COMPOSITOR_FAIL", ex)


# ----------------------------------------------------------------------------
# 13. bake / stills / render
# ----------------------------------------------------------------------------
def bake():
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    for f in range(1, N + 1):
        apply_frame(f)
        ARM.keyframe_insert("location", frame=f)
        ARM.keyframe_insert("rotation_quaternion", frame=f)
        for name in ANIM_BONES:
            ARM.pose.bones[name].keyframe_insert("rotation_quaternion", frame=f)
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
        cam_data.keyframe_insert("lens", frame=f)
        cam_data.keyframe_insert("dof.focus_distance", frame=f)
        cam_data.dof.keyframe_insert("aperture_fstop", frame=f)
        for nm, (ob, en, fg, rg) in LC.items():
            ob.data.keyframe_insert("energy", frame=f)
        sky_flash.inputs[0].keyframe_insert("default_value", frame=f)
        bg.inputs[1].keyframe_insert("default_value", frame=f)
        sun_core_em.inputs["Strength"].keyframe_insert("default_value", frame=f)
        sun_halo_em.inputs["Strength"].keyframe_insert("default_value", frame=f)
        eye_bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
        mouth_bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
        fem.inputs["Strength"].keyframe_insert("default_value", frame=f)
        ember_em.inputs["Strength"].keyframe_insert("default_value", frame=f)
        spark_em_g.inputs["Strength"].keyframe_insert("default_value", frame=f)
        spark_em_w.inputs["Strength"].keyframe_insert("default_value", frame=f)
        for ob, fx, fy, fh, fw, ph in FLAMES:
            ob.keyframe_insert("scale", frame=f)
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_euler", frame=f)
        for ob, x0, y0, phase, speed, size, sway_a, sway_f, swp in EMBERS:
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("scale", frame=f)
        for ob, t0, life, p0, p1, s0, s1 in SPARKS:
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("scale", frame=f)
            ob.keyframe_insert("hide_render", frame=f)
        for ob, emn in ((ring_g_land, ring_g_land_em), (ring_v, ring_v_em), (ring_g_burst, ring_g_burst_em),
                        (ring_h1, ring_h1_em), (ring_h2, ring_h2_em), (ring_h3, ring_h3_em)):
            ob.keyframe_insert("scale", frame=f)
            ob.keyframe_insert("hide_render", frame=f)
            emn.inputs["Strength"].keyframe_insert("default_value", frame=f)
        if f % 60 == 0:
            print("BAKED", f)
    sc.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "ra_cinematic.blend"))
    print("SAVED_RA_CINEMATIC_BLEND")


if MODE_STILLS is not None:
    for f in MODE_STILLS:
        apply_frame(f)
        bpy.context.view_layer.update()
        sc.render.filepath = os.path.join(STILLS_DIR, f"still_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print("STILL", f, sc.render.filepath)
elif BAKE_ONLY:
    bake()
elif RENDER:
    bake()
    for f in range(1, N + 1):
        outpath = os.path.join(FRAMES_DIR, f"f{f:04d}.png")
        if os.path.exists(outpath) and os.path.getsize(outpath) > 20000:
            continue
        sc.frame_set(f)
        sc.render.filepath = outpath
        bpy.ops.render.render(write_still=True)
        print("FRAME", f, outpath, flush=True)
    print("ALL_FRAMES_DONE")
else:
    print("nothing to do; pass --stills, --bake-only or --render")