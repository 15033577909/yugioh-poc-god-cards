"""Slifer the Sky Dragon - storm cinematic (Blender 4.5 + EEVEE Next).

Opens slifer_dl_model.blend (hero pose, 123-bone rig, packed official textures),
builds a dark thunder-storm stage, layers a full rig/camera/lightning animation over
360 frames (12 s @ 30 fps), saves slifer_cinematic.blend and renders frames.

Run:
  blender.exe -b slifer_dl_model.blend --python slifer_cinematic.py -- --stills 20,70,120,160,220,270,285,300,340 --scale 0.5 --samples 8
  blender.exe -b slifer_dl_model.blend --python slifer_cinematic.py -- --render
  blender.exe -b slifer_dl_model.blend --python slifer_cinematic.py -- --bake-only
"""
import bpy
import math
import os
import random
import sys
from mathutils import Vector, Matrix, Quaternion

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
CINE = os.path.join(ROOT, "cinematic")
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
ARM = bpy.data.objects["Slifer_Rig"]
BASE_LOC = ARM.location.copy()
BASE_Q = {pb.name: pb.rotation_quaternion.copy() for pb in ARM.pose.bones}
BASE_SCALE = ARM.scale.copy()
BASE_ROT = ARM.rotation_euler.to_quaternion()

# ----------------------------------------------------------------------------
# timeline helpers
# ----------------------------------------------------------------------------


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


# thunder events: (frame, strength)
THUNDER = [
    (10, 0.75), (30, 1.0), (56, 0.9),
    (90, 0.85), (116, 1.0), (144, 0.95),
    (188, 0.85), (220, 1.0), (248, 0.9),
    (268, 1.25), (276, 1.45), (293, 1.15), (305, 0.95),
    (334, 0.75),
]


def flash_env(f):
    v = 0.0
    for tf, s in THUNDER:
        if f >= tf:
            dt = f - tf
            v += s * math.exp(-dt / 1.8) * (0.72 + 0.28 * math.cos(dt * 2.8))
    return clamp(v, 0.0, 1.0)


def roar_burst(f):
    return smooth(seg(f, 268, 276)) * (1 - 0.72 * smooth(seg(f, 312, 352)))


def eye_value(f):
    v = 0.25
    v = lerp(v, 3.0, smooth(seg(f, 58, 72)))
    v = lerp(v, 1.9, smooth(seg(f, 74, 104)))
    v = lerp(v, 4.8, smooth(seg(f, 263, 276)))
    v = lerp(v, 2.4, smooth(seg(f, 314, 352)))
    return v * (1.0 + 0.06 * math.sin(f * 1.7))


def jewel_value(f):
    v = 0.15
    v = lerp(v, 1.4, smooth(seg(f, 60, 76)))
    v = lerp(v, 1.0, smooth(seg(f, 78, 110)))
    v = lerp(v, 3.6, smooth(seg(f, 264, 278)))
    v = lerp(v, 1.6, smooth(seg(f, 316, 352)))
    return v


# ----------------------------------------------------------------------------
# 1. clean studio, keep the rig + meshes
# ----------------------------------------------------------------------------

for o in list(bpy.data.objects):
    if o.name.startswith("STUDIO_") or o.name == "CAM_STUDIO" or o.name.startswith("SLIFER_CINE_"):
        bpy.data.objects.remove(o, do_unlink=True)
for coll in list(bpy.data.collections):
    if coll.name.startswith("SLIFER_CINE_"):
        bpy.data.collections.remove(coll)

# ----------------------------------------------------------------------------
# 2. world: procedural storm clouds + horizon glow + flash mix
# ----------------------------------------------------------------------------

world = bpy.data.worlds.new("STORM_WORLD")
scene.world = world
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()
out_w = nt.nodes.new("ShaderNodeOutputWorld")
bg = nt.nodes.new("ShaderNodeBackground")
bg.name = "SKY_BG"
nt.links.new(bg.outputs[0], out_w.inputs["Surface"])

tc = nt.nodes.new("ShaderNodeTexCoord")
mp = nt.nodes.new("ShaderNodeMapping")
mp.inputs["Scale"].default_value = (1.0, 1.0, 1.9)
mp.inputs["Rotation"].default_value = (0.0, 0.0, 0.7)
nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
noise = nt.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 2.4
noise.inputs["Detail"].default_value = 9.0
noise.inputs["Roughness"].default_value = 0.62
noise.inputs["Distortion"].default_value = 0.55
nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
ramp = nt.nodes.new("ShaderNodeValToRGB")
cr = ramp.color_ramp
cr.elements[0].position = 0.30
cr.elements[0].color = (0.0005, 0.0008, 0.002, 1)
cr.elements[1].position = 0.86
cr.elements[1].color = (0.030, 0.070, 0.190, 1)
e = cr.elements.new(0.50); e.color = (0.001, 0.002, 0.007, 1)
e = cr.elements.new(0.68); e.color = (0.006, 0.014, 0.042, 1)
nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])

sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
mr = nt.nodes.new("ShaderNodeMapRange")
mr.inputs["From Min"].default_value = -0.12
mr.inputs["From Max"].default_value = 0.22
mr.inputs["To Min"].default_value = 0.0
mr.inputs["To Max"].default_value = 1.0
nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
hcol = nt.nodes.new("ShaderNodeMixRGB")
hcol.blend_type = "MULTIPLY"
hcol.inputs[0].default_value = 1.0
hcol.inputs[1].default_value = (0.010, 0.028, 0.075, 1)
nt.links.new(mr.outputs["Result"], hcol.inputs[2])
sky_add = nt.nodes.new("ShaderNodeMixRGB")
sky_add.blend_type = "ADD"
sky_add.inputs[0].default_value = 1.0
nt.links.new(ramp.outputs["Color"], sky_add.inputs[1])
nt.links.new(hcol.outputs["Color"], sky_add.inputs[2])
sky_flash = nt.nodes.new("ShaderNodeMixRGB")
sky_flash.name = "SKY_FLASH"
sky_flash.blend_type = "MIX"
sky_flash.inputs[2].default_value = (0.14, 0.22, 0.52, 1)
nt.links.new(sky_add.outputs["Color"], sky_flash.inputs[1])
nt.links.new(sky_flash.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 1.0

# ----------------------------------------------------------------------------
# 3. floor: black wet mirror
# ----------------------------------------------------------------------------

bpy.ops.mesh.primitive_plane_add(size=260, location=(0, 0, 0))
floor = bpy.context.object
floor.name = "CINE_FLOOR"
fm = bpy.data.materials.new("CINE_FLOOR_MAT")
fm.use_nodes = True
fnt = fm.node_tree
fb = fnt.nodes["Principled BSDF"]
fb.inputs["Base Color"].default_value = (0.006, 0.009, 0.016, 1)
fb.inputs["Metallic"].default_value = 0.35
fb.inputs["Roughness"].default_value = 0.10
fb.inputs["Coat Weight"].default_value = 0.7
fb.inputs["Coat Roughness"].default_value = 0.03
fnoise = fnt.nodes.new("ShaderNodeTexNoise")
fnoise.inputs["Scale"].default_value = 1.3
fnoise.inputs["Detail"].default_value = 4.0
fbump = fnt.nodes.new("ShaderNodeBump")
fbump.inputs["Strength"].default_value = 0.055
fbump.inputs["Distance"].default_value = 0.06
fnt.links.new(fnoise.outputs["Fac"], fbump.inputs["Height"])
fnt.links.new(fbump.outputs["Normal"], fb.inputs["Normal"])
floor.data.materials.append(fm)

# ----------------------------------------------------------------------------
# 4. lights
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
# name: (object, base energy, flash gain, roar gain)
for nm, loc, tgt, en, sz, col, fg, rg in [
    ("CINE_KEY",   (-6.5, -9.5, 7.5), (0.3, 0.6, 2.5), 1250, 6.0, (1.0, 0.74, 0.52), 0.10, 0.30),
    ("CINE_FILL",  (7.0, -8.0, 3.6),  (0.3, 0.4, 2.4), 480,  8.0, (0.35, 0.50, 1.00), 0.10, 0.20),
    ("CINE_RIML",  (-8.0, 4.0, 6.5),  (0.2, 0.8, 2.4), 4200, 6.0, (0.20, 0.40, 1.00), 0.20, 0.30),
    ("CINE_RIMR",  (8.0, 4.0, 6.0),   (0.3, 0.8, 2.4), 3400, 6.0, (0.35, 0.32, 1.00), 0.20, 0.30),
    ("CINE_TOP",   (0.3, 5.5, 9.5),   (0.2, 0.7, 2.6), 2400, 7.0, (0.55, 0.35, 1.00), 0.15, 0.25),
    ("CINE_UNDER", (0.3, -2.0, 0.25), (0.3, 0.5, 2.2), 220,  4.0, (1.00, 0.24, 0.10), 0.15, 0.30),
]:
    ob = add_area(nm, loc, tgt, en, sz, col)
    LC[nm] = (ob, en, fg, rg)

# ----------------------------------------------------------------------------
# 5. thunder materials helper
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


# ----------------------------------------------------------------------------
# 6. lightning bolts (procedural jagged curves + branches)
# ----------------------------------------------------------------------------

BOLTS = []  # (object, [event frames], seed-derived pattern)


def jag_bolt(name, x0, y, z_top, z_bot, dx_end, seed, bevel=0.03,
             color=(0.62, 0.80, 1.0), strength=46.0):
    rnd = random.Random(seed)
    n = 15
    pts = []
    for i in range(n + 1):
        t = i / n
        env = math.sin(math.pi * t) ** 0.45
        x = x0 + dx_end * t + rnd.uniform(-0.62, 0.62) * env
        z = z_top + (z_bot - z_top) * t
        yy = y + rnd.uniform(-0.35, 0.35) * env
        pts.append((x, yy, z))
    pts[0] = (x0, y, z_top)
    pts[-1] = (x0 + dx_end, y, z_bot)
    splines = [pts]
    for _ in range(rnd.randint(2, 3)):
        k = rnd.randint(3, n - 4)
        bx, by, bz = pts[k]
        sign = rnd.choice([-1, 1])
        L = rnd.uniform(1.8, 3.8)
        bp = [(bx, by, bz)]
        segs = rnd.randint(4, 6)
        for j in range(1, segs + 1):
            tt = j / segs
            bp.append((bx + sign * L * 0.72 * tt + rnd.uniform(-0.35, 0.35),
                       by + rnd.uniform(-0.25, 0.25),
                       bz - L * 0.62 * tt + rnd.uniform(-0.25, 0.25)))
        splines.append(bp)
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = bevel
    cu.bevel_resolution = 1
    cu.resolution_u = 1
    for sp_pts in splines:
        sp = cu.splines.new("POLY")
        sp.points.add(len(sp_pts) - 1)
        for i, p in enumerate(sp_pts):
            sp.points[i].co = (p[0], p[1], p[2], 1)
    ob = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(ob)
    mat, em = emission_mat(name + "_MAT", color, strength)
    cu.materials.append(mat)
    return ob


# (name, x0, y, ztop, zbot, dx_end, seed, bevel, color, strength, [event frames])
BOLT_DEFS = [
    ("BOLT_0", -10.5, 8.5, 11.0, 1.0, 2.0, 101, 0.045, (0.42, 0.62, 1.0), 26, [10, 30, 248, 293]),
    ("BOLT_1", -4.6, 7.5, 10.5, 0.8, -1.6, 202, 0.036, (0.48, 0.66, 1.0), 28, [56, 90, 188, 268]),
    ("BOLT_2", 1.2, 9.5, 12.0, 1.2, 1.8, 303, 0.050, (0.40, 0.60, 1.0), 24, [30, 116, 220, 276]),
    ("BOLT_3", 6.8, 8.0, 10.8, 0.9, -2.2, 404, 0.040, (0.46, 0.64, 1.0), 27, [10, 144, 188, 293]),
    ("BOLT_4", 11.5, 9.0, 11.2, 1.4, 1.0, 505, 0.050, (0.42, 0.62, 1.0), 24, [56, 144, 248, 305]),
    ("BOLT_5", 3.6, 10.2, 12.2, 1.6, -1.2, 606, 0.055, (0.38, 0.58, 1.0), 22, [90, 220, 268, 334]),
    ("BOLT_6", -7.4, 6.4, 9.8, 0.6, 1.4, 707, 0.030, (0.50, 0.68, 1.0), 29, [188, 270, 276, 293]),
    ("BOLT_7", -1.2, 6.2, 9.5, 0.5, 1.0, 808, 0.028, (0.50, 0.68, 1.0), 28, [116, 248, 276, 305]),
]
for nm, x0, y, zt, zb, dxe, sd, bv, col, st, events in BOLT_DEFS:
    ob = jag_bolt(nm, x0, y, zt, zb, dxe, sd, bevel=bv, color=col, strength=st)
    BOLTS.append((ob, events))
# flicker pattern per event: on at +0,+1, off +2, on +3, off +4.. (short double pulse)
BOLT_FLICKER = [0, 1, 3]


def bolt_visible(events, f):
    for tf in events:
        if (f - tf) in BOLT_FLICKER:
            return False  # hide_render = False -> visible
    return True  # hidden


# ----------------------------------------------------------------------------
# 7. rain: 10 falling sheets of thin emissive quads
# ----------------------------------------------------------------------------

rain_mat = bpy.data.materials.new("CINE_RAIN_MAT")
rain_mat.use_nodes = True
rnt = rain_mat.node_tree
rnt.nodes.clear()
rout = rnt.nodes.new("ShaderNodeOutputMaterial")
rtr = rnt.nodes.new("ShaderNodeBsdfTransparent")
rem = rnt.nodes.new("ShaderNodeEmission")
rem.inputs["Color"].default_value = (0.42, 0.55, 0.90, 1)
rem.inputs["Strength"].default_value = 1.8
rmix = rnt.nodes.new("ShaderNodeMixShader")
rmix.inputs[0].default_value = 0.13
rnt.links.new(rtr.outputs[0], rmix.inputs[1])
rnt.links.new(rem.outputs[0], rmix.inputs[2])
rnt.links.new(rmix.outputs[0], rout.inputs["Surface"])
try:
    rain_mat.surface_render_method = "BLENDED"
except Exception:
    rain_mat.blend_method = "BLEND"

rnd_r = random.Random(77)
RAIN = []  # (object, phase, speed)
for s in range(9):
    verts = []
    faces = []
    cnt = 150
    for _ in range(cnt):
        x = rnd_r.uniform(-12.0, 12.0)
        y = rnd_r.uniform(-6.5, 6.5)
        h = rnd_r.uniform(0.35, 0.75)
        w = 0.007
        tilt = rnd_r.uniform(0.04, 0.12)
        base = len(verts)
        verts += [(x, y, 0.0), (x + w, y, 0.0), (x + w + tilt, y, h), (x + tilt, y, h)]
        faces.append((base, base + 1, base + 2, base + 3))
    me = bpy.data.meshes.new(f"RAIN_{s}")
    me.from_pydata(verts, [], faces)
    me.materials.append(rain_mat)
    ob = bpy.data.objects.new(f"CINE_RAIN_{s}", me)
    scene.collection.objects.link(ob)
    ob.visible_shadow = False
    RAIN.append((ob, rnd_r.uniform(0, 16.0), rnd_r.uniform(0.50, 0.68)))

# ----------------------------------------------------------------------------
# 8. roar sparks + shockwave rings
# ----------------------------------------------------------------------------


def ico_mesh(name, radius=1.0, sub=1):
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=radius)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


spark_mat_b, spark_em_b = emission_mat("CINE_SPARK_BLUE", (0.35, 0.62, 1.0), 28.0)
spark_mat_w, spark_em_w = emission_mat("CINE_SPARK_WARM", (1.0, 0.55, 0.22), 16.0)
spark_mesh_b = ico_mesh("CINE_SPARK_MESH_B", 1.0, 1)
spark_mesh_w = ico_mesh("CINE_SPARK_MESH_W", 1.0, 1)
spark_mesh_b.materials.append(spark_mat_b)
spark_mesh_w.materials.append(spark_mat_w)

rnd_s = random.Random(909)
SPARKS = []  # (obj, t0, life, p0, p1, s0, s1)
SPARK_ORIGIN = Vector((0.42, 0.20, 2.92))
for i in range(96):
    blue = (i % 3 != 0)
    ob = bpy.data.objects.new(f"CINE_SPARK_{i:02d}", spark_mesh_b if blue else spark_mesh_w)
    scene.collection.objects.link(ob)
    ob.visible_shadow = False
    # direction: mostly forward (-Y), spread up/down/sideways
    ang = rnd_s.uniform(0, math.tau)
    up = rnd_s.uniform(-0.75, 0.85)
    dirv = Vector((math.cos(ang) * 0.85, -rnd_s.uniform(0.45, 1.0), up)).normalized()
    radius = rnd_s.uniform(1.4, 7.0)
    p0 = SPARK_ORIGIN + Vector((rnd_s.uniform(-0.25, 0.25), rnd_s.uniform(-0.1, 0.25), rnd_s.uniform(-0.35, 0.25)))
    p1 = SPARK_ORIGIN + dirv * radius + Vector((0, 0, -0.045 * radius * radius * 0.25))
    t0 = rnd_s.randint(267, 284)
    life = rnd_s.randint(16, 30)
    s0 = rnd_s.uniform(0.006, 0.016) if blue else rnd_s.uniform(0.004, 0.010)
    SPARKS.append((ob, t0, life, p0, p1, s0, s0 * rnd_s.uniform(1.6, 2.4)))
# spawn wave 2 (secondary burst at roar peak)
for i in range(48):
    blue = (i % 2 == 0)
    ob = bpy.data.objects.new(f"CINE_SPARK_B{i:02d}", spark_mesh_b if blue else spark_mesh_w)
    scene.collection.objects.link(ob)
    ob.visible_shadow = False
    ang = rnd_s.uniform(0, math.tau)
    up = rnd_s.uniform(-0.35, 0.95)
    dirv = Vector((math.cos(ang) * 1.0, -rnd_s.uniform(0.2, 0.8), up)).normalized()
    radius = rnd_s.uniform(1.0, 4.8)
    p0 = SPARK_ORIGIN + Vector((rnd_s.uniform(-0.35, 0.35), rnd_s.uniform(-0.1, 0.2), rnd_s.uniform(-0.5, 0.25)))
    p1 = p0 + dirv * radius + Vector((0, 0, -0.07 * radius))
    t0 = rnd_s.randint(274, 292)
    life = rnd_s.randint(14, 26)
    s0 = rnd_s.uniform(0.005, 0.013) if blue else rnd_s.uniform(0.003, 0.008)
    SPARKS.append((ob, t0, life, p0, p1, s0, s0 * rnd_s.uniform(1.5, 2.2)))


def make_ring_mesh(name, width=0.022, segs=128):
    verts = []
    faces = []
    for i in range(segs):
        a0 = math.tau * i / segs
        a1 = math.tau * (i + 1) / segs
        for a in (a0, a1):
            c, s = math.cos(a), math.sin(a)
            verts.append((c, s, 0.0))
            verts.append((c * (1 - width), s * (1 - width), 0.0))
    for i in range(segs):
        j = (i + 1) % segs
        a = i * 2
        b = j * 2
        faces.append((a, a + 1, b + 1))      # inner-ish
        faces.append((a, b + 1, b))          # outer band
        faces.append((a, b, b + 1))
        faces.append((a + 1, b + 1, a))
        faces.append((a, b + 1, a + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    return me


ring_mat_g, ring_em_g = emission_mat("CINE_RING_G_MAT", (0.30, 0.58, 1.0), 0.0)
ring_mat_v, ring_em_v = emission_mat("CINE_RING_V_MAT", (0.55, 0.75, 1.0), 0.0)
ring_g = bpy.data.objects.new("CINE_RING_GROUND", make_ring_mesh("CINE_RING_G_MESH", 0.014, 160))
ring_g.data.materials.append(ring_mat_g)
ring_g.location = (0.35, 0.15, 0.045)
scene.collection.objects.link(ring_g)
ring_g.visible_shadow = False
ring_g.hide_render = True  # ground ring reads as a flat line from the low camera; kept hidden
ring_v = bpy.data.objects.new("CINE_RING_AIR", make_ring_mesh("CINE_RING_V_MESH", 0.010, 128))
ring_v.data.materials.append(ring_mat_v)
ring_v.location = (0.42, 0.25, 2.95)
ring_v.rotation_euler = (math.radians(90), 0, 0)
scene.collection.objects.link(ring_v)
ring_v.visible_shadow = False

# ----------------------------------------------------------------------------
# 9. materials: eye + jewel emissive animation
# ----------------------------------------------------------------------------

eye_mat = bpy.data.materials["eye_ma"]
jewel_mat = bpy.data.materials["jewelry_ma"]


def principled(mat):
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    raise RuntimeError("no principled in " + mat.name)


eye_bsdf = principled(eye_mat)
jewel_bsdf = principled(jewel_mat)
jewel_bsdf.inputs["Emission Color"].default_value = (0.12, 0.40, 1.0, 1)

# ----------------------------------------------------------------------------
# 10. animation: rig pose per frame
# ----------------------------------------------------------------------------

ANIM_BONES = (
    ["underBody", "upperBody", "tail"] + [f"tail{i:02d}" for i in range(1, 12)]
    + ["spine", "spine1", "spine2", "spine3", "spine4", "spine5", "Spine6"]
    + ["neck", "neck01", "neck02", "neck03", "neck04", "head", "downChin", "upperChin"]
    + ["leftWing", "rightWing", "leftWing2", "rightWing2", "leftWing3", "rightWing3",
       "leftWingPinky", "leftWingPinky01", "rightWingPinky", "rightWingPinky01",
       "leftWingIndex", "leftWingIndex01", "rightWingIndex", "rightWingIndex01"]
    + ["leftUpperArm", "rightUpperArm", "leftForeArm", "rightForeArm",
       "leftIndexBase", "leftMiddleBase", "leftPinkyBase",
       "rightIndexBase", "rightMiddleBase", "rightPinkyBase"]
)


def add(bone, rots):
    if not rots:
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
    """Returns (location offset, yaw, tilt) and applies pose bone deltas."""
    for name in ANIM_BONES:
        ARM.pose.bones[name].rotation_quaternion = BASE_Q[name].copy()

    p_desc = 1 - ease_out(seg(f, 68, 172))        # 1 = hovering high, 0 = landed
    landed = 1 - p_desc
    fold = 1 - smooth(seg(f, 96, 170))            # wings folded -> spread
    afold = 1 - smooth(seg(f, 118, 170))          # arms crossed -> spread
    mouth = smooth(seg(f, 130, 170))              # closed -> open
    look_up = 1 - smooth(seg(f, 92, 150))         # looking up -> at camera
    roar = smooth(seg(f, 262, 279)) * (1 - 0.75 * smooth(seg(f, 316, 352)))
    idle = landed
    bob = 0.07 * math.sin(2 * math.pi * (f - 170) / 84) * idle
    # slight tremble during the roar
    trem_z = 0.03 * math.sin(f * 2.9) * roar
    x_off = -0.25 * p_desc
    y_off = 1.9 * p_desc
    z_off = 5.8 * p_desc + bob + trem_z
    yaw = math.radians(24) * p_desc + math.radians(1.2) * math.sin(2 * math.pi * f / 180) * idle
    tilt = math.radians(-2.5) * p_desc

    # --- tail wave & coil
    for i in range(1, 12):
        b = f"tail{i:02d}"
        amp = (1.4 + 0.36 * i) * (0.45 + 0.55 * idle)
        ph = 2 * math.pi * f / 78 - i * 0.55
        dz = amp * math.sin(ph)
        dx = 0.45 * amp * math.sin(ph + 1.2)
        if i >= 6:
            dz += 6.0 * fold
        else:
            dz += 2.0 * fold
        add(b, [("Z", dz), ("X", dx)])
    add("tail", [("Z", 2.2 * math.sin(2 * math.pi * f / 78 + 0.3) * (0.5 + 0.5 * idle))])

    # --- lower / upper trunk
    add("underBody", [("Z", 1.2 * math.sin(2 * math.pi * f / 110) * idle)])
    add("upperBody", [("X", 1.6 * roar), ("Z", 1.0 * math.sin(2 * math.pi * f / 105)* idle)])
    spine_names = ["spine", "spine1", "spine2", "spine3", "spine4", "spine5", "Spine6"]
    for k, b in enumerate(spine_names):
        dz = 1.5 * math.sin(2 * math.pi * f / 95 - k * 0.45) * idle
        dx = 0.9 * math.sin(2 * math.pi * f / 95 - k * 0.45 + 1.0) * idle + (1.2 * roar if k >= 3 else 0.0)
        add(b, [("Z", dz), ("X", dx)])

    # --- neck & head
    for k, b in enumerate(["neck", "neck01", "neck02", "neck03", "neck04"]):
        dx = -7.0 * look_up + 5.5 * roar + (0.5 * math.sin(f * 2.1) * roar)
        dz = 1.1 * math.sin(2 * math.pi * f / 90 - 0.6 - k * 0.15) * idle
        add(b, [("X", dx), ("Z", dz)])
    add("head", [("X", -6.0 * look_up + 4.5 * roar + 0.6 * math.sin(f * 2.3) * roar),
                 ("Y", 2.5 * math.sin(2 * math.pi * f / 120) * idle)])

    # --- jaws
    add("downChin", [("X", -32.0 * (1 - mouth) + 12.0 * roar + 1.2 * math.sin(f * 2.4) * roar)])
    add("upperChin", [("X", 10.0 * (1 - mouth) - 5.0 * roar - 0.6 * math.sin(f * 2.4) * roar)])

    # --- wings: fold -> spread, idle flap, roar flare
    fl = math.sin(2 * math.pi * (f - 170) / 84)
    lag = math.sin(2 * math.pi * (f - 170) / 84 - 0.55)
    lag2 = math.sin(2 * math.pi * (f - 170) / 84 - 1.1)
    add("leftWing", [("Z", 62 * fold - 6 * roar), ("Y", -18 * fold - 7 * fl - 14 * roar)])
    add("rightWing", [("Z", -62 * fold + 6 * roar), ("Y", 18 * fold + 7 * fl + 14 * roar)])
    add("leftWing2", [("Z", 26 * fold - 4 * roar), ("Y", -8 * fold - 5 * lag)])
    add("rightWing2", [("Z", -26 * fold + 4 * roar), ("Y", 8 * fold + 5 * lag)])
    add("leftWing3", [("Z", 14 * fold - 3 * roar), ("Y", -4 * lag2)])
    add("rightWing3", [("Z", -14 * fold + 3 * roar), ("Y", 4 * lag2)])
    add("leftWingPinky", [("Z", -18 * fold - 4 * lag2)])
    add("rightWingPinky", [("Z", 18 * fold + 4 * lag2)])
    add("leftWingPinky01", [("Z", -10 * fold - 2 * lag2)])
    add("rightWingPinky01", [("Z", 10 * fold + 2 * lag2)])
    add("leftWingIndex", [("Z", 12 * fold + 3 * lag2)])
    add("rightWingIndex", [("Z", -12 * fold - 3 * lag2)])
    add("leftWingIndex01", [("Z", 6 * fold)])
    add("rightWingIndex01", [("Z", -6 * fold)])

    # --- arms: crossed -> spread, flare on roar
    add("leftUpperArm", [("Y", 44 * afold - 3.5 * fl - 9 * roar), ("X", 22 * afold)])
    add("rightUpperArm", [("Y", -44 * afold + 3.5 * fl + 9 * roar), ("X", 22 * afold)])
    add("leftForeArm", [("Y", 40 * afold), ("X", 45 * afold - 8 * roar)])
    add("rightForeArm", [("Y", -40 * afold), ("X", 45 * afold - 8 * roar)])
    for b, sgn in (("leftIndexBase", -1), ("leftMiddleBase", -1), ("leftPinkyBase", -1),
                   ("rightIndexBase", 1), ("rightMiddleBase", 1), ("rightPinkyBase", 1)):
        add(b, [("Y", sgn * 6.0 * roar)])

    return Vector((x_off, y_off, z_off)), yaw, tilt


# ----------------------------------------------------------------------------
# 11. camera path (per-frame)
# ----------------------------------------------------------------------------

C_POINT = Vector((0.30, 0.55, 2.05))
HEAD_POINT = Vector((0.42, 0.40, 3.02))


def cam_state(f):
    """Returns (pos, target, lens, roll_deg, fstop)."""
    if f <= 78:  # SHOT A: low-angle silhouette high in the storm
        t = (f - 1) / 77.0
        e = smooth(t)
        pos = vlerp(Vector((1.8, -5.2, 0.38)), Vector((1.0, -4.2, 0.48)), e)
        p_desc = 1 - ease_out(seg(f, 68, 172))
        tgt = Vector((0.15, 0.5 + 1.6 * p_desc, 2.0 + 5.2 * p_desc - 0.2 * e))
        lens = lerp(24.0, 28.0, e)
        roll = 0.0
        fstop = 5.6
    elif f <= 170:  # SHOT B: descent into the storm
        t = (f - 79) / 91.0
        e = smooth(t)
        p_desc = 1 - ease_out(seg(f, 68, 172))
        pos = vlerp(Vector((-5.2, -8.8, 1.0)), Vector((-2.6, -9.9, 1.5)), e)
        tgt = Vector((0.25, 0.35 + 1.6 * p_desc, 2.0 + 5.1 * p_desc - 0.4 * e))
        lens = lerp(29.0, 34.0, e)
        roll = lerp(-2.0, 0.0, e)
        fstop = 5.6
    elif f <= 262:  # SHOT C: hero orbit
        t = (f - 171) / 91.0
        e = smooth(t)
        ang = math.radians(lerp(-25.0, 23.0, e))
        R = lerp(10.6, 9.2, e)
        pos = Vector((C_POINT.x + math.sin(ang) * R, C_POINT.y - math.cos(ang) * R, lerp(1.25, 1.7, e)))
        tgt = Vector((C_POINT.x, C_POINT.y, C_POINT.z + 0.10))
        lens = lerp(34.0, 39.0, e)
        roll = lerp(0.6, -0.4, e)
        fstop = 5.0
    elif f <= 289:  # SHOT D1: punch-in on the roar
        t = smooth((f - 263) / 26.0)
        pos = vlerp(Vector((1.35, -7.8, 2.0)), Vector((0.72, -5.35, 2.55)), t)
        tgt = HEAD_POINT + Vector((0.0, -0.05, 0.02))
        lens = lerp(44.0, 54.0, t)
        roll = lerp(-1.5, 0.0, t)
        fstop = 2.8
    elif f <= 318:  # SHOT D2: low wide roar
        t = (f - 290) / 28.0
        e = smooth(t)
        pos = vlerp(Vector((1.9, -6.6, 0.50)), Vector((1.2, -7.3, 0.62)), e)
        tgt = Vector((0.25, 0.5, 2.45))
        lens = lerp(25.0, 28.0, e)
        roll = 0.0
        fstop = 5.6
    else:  # SHOT E: settling hero pull-back
        t = (f - 319) / 41.0
        e = smooth(t)
        pos = vlerp(Vector((1.6, -9.7, 1.65)), Vector((0.55, -11.9, 1.95)), e)
        tgt = Vector((0.30, 0.55, 2.02))
        lens = lerp(38.0, 35.0, e)
        roll = 0.0
        fstop = 5.6
    return pos, tgt, lens, roll, fstop


def shake_env(f):
    v = 0.0
    for tf, s in THUNDER:
        if f >= tf:
            dt = f - tf
            v += s * 0.055 * math.exp(-dt / 4.0)
    v += 0.11 * roar_burst(f)
    return clamp(v, 0.0, 0.4)


cam_data = bpy.data.cameras.new("CINE_CAM")
cam_data.sensor_width = 36.0
cam = bpy.data.objects.new("CINE_CAM", cam_data)
scene.collection.objects.link(cam)
cam.rotation_mode = "QUATERNION"
scene.camera = cam
cam_data.dof.use_dof = True

# ----------------------------------------------------------------------------
# 12. apply all dynamic state for a frame
# ----------------------------------------------------------------------------


def apply_frame(f):
    # --- rig
    off, yaw, tilt = rig_state(f)
    ARM.location = BASE_LOC + off
    q_yaw = Quaternion((0, 0, 1), yaw)
    q_tilt = Quaternion((0, 1, 0), tilt)
    ARM.rotation_mode = "QUATERNION"
    ARM.rotation_quaternion = q_yaw @ q_tilt @ BASE_ROT

    # --- camera
    pos, tgt, lens, roll, fstop = cam_state(f)
    sh = shake_env(f)
    if sh > 0:
        dx = (math.sin(f * 3.1 + 1.3) * 0.6 + math.sin(f * 7.7) * 0.4) * sh
        dz = (math.cos(f * 2.7) * 0.5 + math.sin(f * 9.1) * 0.35) * sh
        pos = pos + Vector((dx, 0, dz))
        tgt = tgt + Vector((dx * 0.3, 0, dz * 0.3))
    # gentle handheld drift
    pos = pos + Vector((0.045 * math.sin(f * 0.11), 0, 0.035 * math.sin(f * 0.17)))
    cam.location = pos
    q = (tgt - pos).to_track_quat("-Z", "Y")
    if abs(roll) > 1e-4:
        q = q @ Quaternion((0, 0, 1), math.radians(roll))
    cam.rotation_quaternion = q
    cam_data.lens = lens
    cam_data.dof.focus_distance = (tgt - pos).length
    cam_data.dof.aperture_fstop = fstop

    # --- lights & sky
    fl = flash_env(f)
    rb = roar_burst(f)
    for nm, (ob, en, fg, rg) in LC.items():
        ob.data.energy = en * (1.0 + fg * fl + rg * rb) * (1.0 + 0.03 * math.sin(f * 1.3))
    sky_flash.inputs[0].default_value = clamp(0.12 * fl + 0.04 * rb, 0.0, 0.30)
    bg.inputs[1].default_value = 0.55 + 0.45 * fl + 0.15 * rb

    # --- emissive materials
    eye_bsdf.inputs["Emission Strength"].default_value = eye_value(f)
    jewel_bsdf.inputs["Emission Strength"].default_value = jewel_value(f)
    spark_em_b.inputs["Strength"].default_value = 28.0 * (0.35 + 0.65 * clamp(rb * 1.3))
    spark_em_w.inputs["Strength"].default_value = 16.0 * (0.35 + 0.65 * clamp(rb * 1.3))

    # --- bolts visibility
    for ob, events in BOLTS:
        ob.hide_render = not (not bolt_visible(events, f))

    # --- rain
    for ob, phase, speed in RAIN:
        ob.location.z = 16.0 - ((phase + (f - 1) * speed) % 16.0)

    # --- sparks
    for ob, t0, life, p0, p1, s0, s1 in SPARKS:
        if f < t0 or f > t0 + life + 1:
            ob.hide_render = True
            ob.location = p0
            ob.scale = (s0, s0, s0)
        else:
            ob.hide_render = False
            t = clamp((f - t0) / float(life))
            # ease-out flight
            te = 1 - (1 - t) ** 2
            ob.location = p0.lerp(p1, te)
            sc = lerp(s0 * 0.6, s1, te) * (0.25 + 0.75 * (1 - t) ** 0.5)
            ob.scale = (sc, sc, sc)

    # --- shockwave ring (vertical, facing camera)
    rg2 = ease_out(seg(f, 270, 295))
    if f < 270 or f > 297:
        ring_v.hide_render = True
        ring_v.scale = (0.2, 0.2, 0.2)
        ring_em_v.inputs["Strength"].default_value = 0.0
    else:
        ring_v.hide_render = False
        rr2 = 0.25 + 2.3 * rg2
        ring_v.scale = (rr2, rr2, rr2)
        ring_em_v.inputs["Strength"].default_value = 15.0 * (1 - smooth(seg(f, 277, 296)))


# ----------------------------------------------------------------------------
# 13. render configuration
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

# compositor: bloom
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
# 14. bake / stills / render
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
        eye_bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
        jewel_bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=f)
        spark_em_b.inputs["Strength"].keyframe_insert("default_value", frame=f)
        spark_em_w.inputs["Strength"].keyframe_insert("default_value", frame=f)
        for ob, events in BOLTS:
            ob.keyframe_insert("hide_render", frame=f)
        for ob, phase, speed in RAIN:
            ob.keyframe_insert("location", index=2, frame=f)
        for ob, t0, life, p0, p1, s0, s1 in SPARKS:
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("scale", frame=f)
            ob.keyframe_insert("hide_render", frame=f)
        ring_v.keyframe_insert("scale", frame=f)
        ring_v.keyframe_insert("hide_render", frame=f)
        ring_em_v.inputs["Strength"].keyframe_insert("default_value", frame=f)
        if f % 60 == 0:
            print("BAKED", f)
    sc.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "slifer_cinematic.blend"))
    print("SAVED_CINEMATIC_BLEND")


if MODE_STILLS is not None:
    for f in MODE_STILLS:
        apply_frame(f)
        bpy.context.view_layer.update()
        sc.render.filepath = os.path.join(STILLS_DIR, f"still_{f:04d}.png")
        bpy.ops.render.render(write_still=True)
        print("STILL", f, sc.render.filepath)
elif RENDER:
    if not os.path.exists(os.path.join(ROOT, "slifer_cinematic.blend")):
        bake()
    else:
        # rebuild keyframes deterministically (blend may be outdated after edits)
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
elif BAKE_ONLY:
    bake()
else:
    print("nothing to do; pass --stills, --render or --bake-only")