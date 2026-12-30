"""Obelisk the Tormentor - cataclysm cinematic (Blender 4.5 + EEVEE Next).

Opens obelisk_dl_model.blend (hero pose, 143-bone rig, official textures),
builds a ruined temple storm stage, layers a full rig/camera/lightning/soul-energy
animation over 360 frames (12 s @ 30 fps), saves obelisk_cinematic.blend.

Run:
  blender.exe -b obelisk_dl_model.blend --python cinematic/obelisk_cinematic.py -- --stills 20,120,170,220,280,300,340 --scale 0.5 --samples 8
  blender.exe -b obelisk_dl_model.blend --python cinematic/obelisk_cinematic.py -- --bake-only
"""
import bpy
import bmesh
import math
import os
import random
import sys
from mathutils import Vector, Matrix, Quaternion

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
CINE = os.path.join(ROOT, "cinematic", "obelisk")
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
ARM = bpy.data.objects["OBELISK_RIG"]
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


# thunder events: (frame, strength)
THUNDER = [
    (12, 0.8), (38, 1.0), (66, 0.9),
    (96, 0.85), (124, 1.0), (150, 0.95), (166, 1.25),
    (190, 0.9), (224, 1.0), (252, 0.9),
    (268, 1.2), (274, 1.5), (284, 1.25), (298, 1.05), (312, 0.95), (336, 0.8),
]


def flash_env(f):
    v = 0.0
    for tf, s in THUNDER:
        if f >= tf:
            dt = f - tf
            v += s * math.exp(-dt / 1.8) * (0.72 + 0.28 * math.cos(dt * 2.8))
    return clamp(v, 0.0, 1.0)


def burst_env(f):
    return smooth(seg(f, 266, 276)) * (1 - 0.72 * smooth(seg(f, 318, 354)))


def eye_value(f):
    v = 0.2
    v = lerp(v, 3.6, smooth(seg(f, 44, 58)))
    v = lerp(v, 2.0, smooth(seg(f, 62, 92)))
    v = lerp(v, 6.2, smooth(seg(f, 262, 276)))
    v = lerp(v, 2.6, smooth(seg(f, 318, 354)))
    return v * (1.0 + 0.07 * math.sin(f * 1.9))


# ----------------------------------------------------------------------------
# 1. clean leftovers from previous runs
# ----------------------------------------------------------------------------
for o in list(bpy.data.objects):
    if o.name.startswith("CINE_") or o.name.startswith("OB_") or o.name == "CINE_CAM":
        bpy.data.objects.remove(o, do_unlink=True)

# ----------------------------------------------------------------------------
# 2. world: deep indigo storm clouds + horizon glow + flash mix
# ----------------------------------------------------------------------------
world = bpy.data.worlds.new("OB_WORLD")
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
cr.elements[0].color = (0.0004, 0.0006, 0.002, 1)
cr.elements[1].position = 0.86
cr.elements[1].color = (0.022, 0.038, 0.130, 1)
e = cr.elements.new(0.50); e.color = (0.001, 0.0015, 0.006, 1)
e = cr.elements.new(0.68); e.color = (0.005, 0.010, 0.034, 1)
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
hcol.inputs[1].default_value = (0.012, 0.022, 0.070, 1)
nt.links.new(mr.outputs["Result"], hcol.inputs[2])
sky_add = nt.nodes.new("ShaderNodeMixRGB")
sky_add.blend_type = "ADD"
sky_add.inputs[0].default_value = 1.0
nt.links.new(ramp.outputs["Color"], sky_add.inputs[1])
nt.links.new(hcol.outputs["Color"], sky_add.inputs[2])
sky_flash = nt.nodes.new("ShaderNodeMixRGB")
sky_flash.name = "SKY_FLASH"
sky_flash.blend_type = "MIX"
sky_flash.inputs[2].default_value = (0.16, 0.28, 0.72, 1)
nt.links.new(sky_add.outputs["Color"], sky_flash.inputs[1])
nt.links.new(sky_flash.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 1.0

# ----------------------------------------------------------------------------
# 3. floor: cracked wet basalt plaza + broken pillars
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


bpy.ops.mesh.primitive_plane_add(size=260, location=(0, 0, 0))
floor = bpy.context.object
floor.name = "CINE_FLOOR"
fm = bpy.data.materials.new("CINE_FLOOR_MAT")
fm.use_nodes = True
fnt = fm.node_tree
fb = fnt.nodes["Principled BSDF"]
fb.inputs["Base Color"].default_value = (0.014, 0.018, 0.028, 1)
fb.inputs["Metallic"].default_value = 0.30
fb.inputs["Roughness"].default_value = 0.22
fb.inputs["Coat Weight"].default_value = 0.45
fb.inputs["Coat Roughness"].default_value = 0.06
ftc = fnt.nodes.new("ShaderNodeTexCoord")
fmap = fnt.nodes.new("ShaderNodeMapping")
fmap.inputs["Scale"].default_value = (0.34, 0.34, 0.34)
fnt.links.new(ftc.outputs["Object"], fmap.inputs["Vector"])
fvor = fnt.nodes.new("ShaderNodeTexVoronoi")
fvor.feature = "DISTANCE_TO_EDGE"
fvor.inputs["Scale"].default_value = 1.0
fnt.links.new(fmap.outputs["Vector"], fvor.inputs["Vector"])
fnoise = fnt.nodes.new("ShaderNodeTexNoise")
fnoise.inputs["Scale"].default_value = 2.6
fnoise.inputs["Detail"].default_value = 5.0
fnt.links.new(fmap.outputs["Vector"], fnoise.inputs["Vector"])
fmixh = fnt.nodes.new("ShaderNodeMath"); fmixh.operation = "MULTIPLY_ADD"
fmixh.inputs[1].default_value = 0.55
fnt.links.new(fnoise.outputs["Fac"], fmixh.inputs[0])
fnt.links.new(fvor.outputs["Distance"], fmixh.inputs[2])
fbump = fnt.nodes.new("ShaderNodeBump")
fbump.inputs["Strength"].default_value = 0.30
fbump.inputs["Distance"].default_value = 0.22
fnt.links.new(fmixh.outputs["Value"], fbump.inputs["Height"])
fnt.links.new(fbump.outputs["Normal"], fb.inputs["Normal"])
floor.data.materials.append(fm)

# dark stone material for pillars & debris
stone_mat = bpy.data.materials.new("CINE_STONE_MAT")
stone_mat.use_nodes = True
sb = stone_mat.node_tree.nodes["Principled BSDF"]
sb.inputs["Base Color"].default_value = (0.024, 0.030, 0.048, 1)
sb.inputs["Roughness"].default_value = 0.72
sb.inputs["Metallic"].default_value = 0.10

rnd_p = random.Random(41)
PILLARS = [(-7.6, 6.0, 4.6, 0.9), (-5.0, 7.4, 3.6, 0.8), (-2.8, 6.6, 5.2, 0.85),
           (2.9, 6.8, 4.2, 0.8), (5.3, 7.6, 5.4, 0.9), (7.9, 6.1, 3.4, 0.8),
           (-8.8, 3.0, 2.8, 0.75), (8.9, 3.2, 3.2, 0.8), (-6.3, 9.6, 5.8, 0.95), (6.4, 9.8, 4.8, 0.9)]
for i, (px, py, ph, pw) in enumerate(PILLARS):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(px, py, ph / 2))
    ob = bpy.context.object
    ob.name = f"CINE_PILLAR_{i}"
    ob.scale = (pw, pw, ph)
    ob.rotation_euler = (0, 0, rnd_p.uniform(-0.25, 0.25))
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    md = ob.modifiers.new("BEV", "BEVEL")
    md.width = 0.06
    md.segments = 2
    ob.data.materials.append(stone_mat)

# ----------------------------------------------------------------------------
# 4. lights
# ----------------------------------------------------------------------------
LC = {}
for nm, loc, tgt, en, sz, col, fg, rg in [
    ("CINE_KEY",   (-6.5, -9.5, 7.5), (0.0, 0.5, 2.5), 640,  6.0, (1.0, 0.80, 0.62), 0.10, 0.30),
    ("CINE_FILL",  (7.0, -8.0, 4.0),  (0.0, 0.4, 2.4), 190,  8.0, (0.35, 0.52, 1.00), 0.10, 0.25),
    ("CINE_RIML",  (-8.0, 4.5, 7.2),  (0.0, 0.6, 2.6), 2100, 6.0, (0.22, 0.42, 1.00), 0.20, 0.35),
    ("CINE_RIMR",  (8.0, 4.5, 6.6),   (0.0, 0.5, 2.6), 1700, 6.0, (0.38, 0.34, 1.00), 0.20, 0.35),
    ("CINE_TOP",   (0.3, 5.5, 10.0),  (0.0, 0.5, 2.8), 1050, 7.0, (0.52, 0.38, 1.00), 0.15, 0.30),
    ("CINE_UNDER", (0.0, -2.2, 0.30), (0.0, 0.4, 2.3), 120,  4.5, (0.20, 0.44, 1.00), 0.15, 0.35),
]:
    ob = add_area(nm, loc, tgt, en, sz, col)
    LC[nm] = (ob, en, fg, rg)


# ----------------------------------------------------------------------------
# 5. emission helpers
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
# 6. lightning bolts
# ----------------------------------------------------------------------------
BOLTS = []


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


BOLT_DEFS = [
    ("BOLT_0", -10.8, 9.0, 12.0, 1.0, 1.8, 111, 0.050, (0.46, 0.66, 1.0), 27, [12, 38, 252, 284]),
    ("BOLT_1", -4.8, 8.0, 11.2, 0.8, -1.6, 212, 0.040, (0.50, 0.70, 1.0), 29, [66, 96, 190, 268]),
    ("BOLT_2", 1.6, 10.2, 12.8, 1.2, 1.6, 313, 0.055, (0.44, 0.64, 1.0), 25, [38, 124, 224, 274]),
    ("BOLT_3", 7.2, 8.6, 11.4, 0.9, -2.0, 414, 0.044, (0.48, 0.68, 1.0), 28, [12, 150, 190, 298]),
    ("BOLT_4", 12.0, 9.6, 11.8, 1.4, 0.8, 515, 0.054, (0.44, 0.64, 1.0), 25, [66, 166, 268, 312]),
    ("BOLT_5", 4.2, 10.8, 12.8, 1.6, -1.0, 616, 0.058, (0.40, 0.60, 1.0), 23, [96, 224, 274, 336]),
    ("BOLT_6", -7.6, 6.8, 10.4, 0.6, 1.4, 717, 0.034, (0.52, 0.72, 1.0), 30, [190, 274, 284, 298]),
    ("BOLT_7", -1.4, 6.6, 10.0, 0.5, 0.9, 818, 0.032, (0.52, 0.72, 1.0), 29, [124, 268, 284, 312]),
    ("BOLT_8", 3.2, 7.0, 10.2, 0.7, -1.0, 919, 0.036, (0.56, 0.76, 1.0), 30, [166, 274, 284, 298]),
]
for nm, x0, y, zt, zb, dxe, sd, bv, col, st, events in BOLT_DEFS:
    ob = jag_bolt(nm, x0, y, zt, zb, dxe, sd, bevel=bv, color=col, strength=st)
    BOLTS.append((ob, events))
BOLT_FLICKER = [0, 1, 3]


def bolt_on(events, f):
    return any((f - tf) in BOLT_FLICKER for tf in events)


# ----------------------------------------------------------------------------
# 7. rising soul-energy wisps (looping emissive streaks)
# ----------------------------------------------------------------------------
wisp_mat = bpy.data.materials.new("CINE_WISP_MAT")
wisp_mat.use_nodes = True
wnt = wisp_mat.node_tree
wnt.nodes.clear()
wout = wnt.nodes.new("ShaderNodeOutputMaterial")
wtr = wnt.nodes.new("ShaderNodeBsdfTransparent")
wem = wnt.nodes.new("ShaderNodeEmission")
wem.name = "WISP_EM"
wem.inputs["Color"].default_value = (0.30, 0.56, 1.0, 1)
wem.inputs["Strength"].default_value = 2.6
wmix = wnt.nodes.new("ShaderNodeMixShader")
wmix.inputs[0].default_value = 0.38
wnt.links.new(wtr.outputs[0], wmix.inputs[1])
wnt.links.new(wem.outputs[0], wmix.inputs[2])
wnt.links.new(wmix.outputs[0], wout.inputs["Surface"])
try:
    wisp_mat.surface_render_method = "BLENDED"
except Exception:
    wisp_mat.blend_method = "BLEND"

rnd_w = random.Random(517)
WISPS = []
for s in range(0):  # soul-streak wisps disabled (kept clean: lightning + debris only)
    verts, faces = [], []
    cnt = 64
    for _ in range(cnt):
        ang = rnd_w.uniform(0, math.tau)
        rad = rnd_w.uniform(1.1, 4.6)
        x = math.cos(ang) * rad
        y = 0.25 + math.sin(ang) * rad * 0.75 - 0.6
        h = rnd_w.uniform(0.35, 1.05)
        w = 0.018
        tilt = rnd_w.uniform(-0.08, 0.08)
        base = len(verts)
        verts += [(x - w, y, 0.0), (x + w, y, 0.0), (x + w + tilt, y, h), (x - w + tilt, y, h)]
        faces.append((base, base + 1, base + 2, base + 3))
    me = bpy.data.meshes.new(f"WISP_{s}")
    me.from_pydata(verts, [], faces)
    me.materials.append(wisp_mat)
    ob = bpy.data.objects.new(f"CINE_WISP_{s}", me)
    scene.collection.objects.link(ob)
    ob.visible_shadow = False
    WISPS.append((ob, rnd_w.uniform(0, 7.5), rnd_w.uniform(0.032, 0.055)))


# ----------------------------------------------------------------------------
# 8. sparks, debris chunks, shockwave rings, dust puffs
# ----------------------------------------------------------------------------
def ico_mesh(name, radius=1.0, sub=1):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=radius)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


spark_mat_b, spark_em_b = emission_mat("CINE_SPARK_B", (0.38, 0.65, 1.0), 30.0)
spark_mat_w, spark_em_w = emission_mat("CINE_SPARK_W", (0.72, 0.88, 1.0), 24.0)
spark_mesh_b = ico_mesh("CINE_SPARK_MESH_B", 1.0, 1)
spark_mesh_w = ico_mesh("CINE_SPARK_MESH_W", 1.0, 1)
spark_mesh_b.materials.append(spark_mat_b)
spark_mesh_w.materials.append(spark_mat_w)

rnd_s = random.Random(921)
SPARKS = []
SPARK_ORIGIN = Vector((0.0, 0.05, 2.65))
for i in range(110):
    blue = (i % 4 != 0)
    ob = bpy.data.objects.new(f"CINE_SPARK_{i:02d}", spark_mesh_b if blue else spark_mesh_w)
    scene.collection.objects.link(ob)
    ob.visible_shadow = False
    ang = rnd_s.uniform(0, math.tau)
    up = rnd_s.uniform(0.05, 1.0)
    dirv = Vector((math.cos(ang) * 0.95, math.sin(ang) * 0.65, up)).normalized()
    radius = rnd_s.uniform(1.6, 6.8)
    p0 = SPARK_ORIGIN + Vector((rnd_s.uniform(-0.5, 0.5), rnd_s.uniform(-0.4, 0.4), rnd_s.uniform(-0.7, 0.9)))
    p1 = SPARK_ORIGIN + dirv * radius + Vector((0, 0, -0.025 * radius * radius * 0.2))
    t0 = rnd_s.randint(266, 286)
    life = rnd_s.randint(16, 32)
    s0 = rnd_s.uniform(0.004, 0.011) if blue else rnd_s.uniform(0.003, 0.007)
    SPARKS.append((ob, t0, life, p0, p1, s0, s0 * rnd_s.uniform(1.5, 2.3)))
for i in range(56):
    blue = (i % 2 == 0)
    ob = bpy.data.objects.new(f"CINE_SPARK_B{i:02d}", spark_mesh_b if blue else spark_mesh_w)
    scene.collection.objects.link(ob)
    ob.visible_shadow = False
    ang = rnd_s.uniform(0, math.tau)
    up = rnd_s.uniform(0.0, 1.0)
    dirv = Vector((math.cos(ang) * 1.0, math.sin(ang) * 0.55, up)).normalized()
    radius = rnd_s.uniform(1.0, 5.2)
    p0 = SPARK_ORIGIN + Vector((rnd_s.uniform(-0.6, 0.6), rnd_s.uniform(-0.5, 0.5), rnd_s.uniform(-0.8, 1.0)))
    p1 = p0 + dirv * radius + Vector((0, 0, -0.05 * radius))
    t0 = rnd_s.randint(274, 296)
    life = rnd_s.randint(14, 28)
    s0 = rnd_s.uniform(0.0035, 0.009) if blue else rnd_s.uniform(0.0025, 0.006)
    SPARKS.append((ob, t0, life, p0, p1, s0, s0 * rnd_s.uniform(1.5, 2.2)))

# floating rock debris launched by the burst
rock_mesh = ico_mesh("CINE_ROCK_MESH", 1.0, 1)
rock_mesh.materials.append(stone_mat)
rnd_k = random.Random(613)
DEBRIS = []
for i in range(24):
    ob = bpy.data.objects.new(f"CINE_ROCK_{i:02d}", rock_mesh)
    scene.collection.objects.link(ob)
    ang = rnd_k.uniform(0, math.tau)
    r0 = rnd_k.uniform(0.9, 2.6)
    p0 = Vector((math.cos(ang) * r0, 0.35 + math.sin(ang) * r0 * 0.7, rnd_k.uniform(0.15, 2.6)))
    out = Vector((math.cos(ang), math.sin(ang) * 0.7, 0.0))
    p1 = p0 + out * rnd_k.uniform(0.9, 2.6) + Vector((0, 0, rnd_k.uniform(1.4, 4.4)))
    s0 = rnd_k.uniform(0.045, 0.14)
    t0 = rnd_k.randint(268, 304)
    sc_len = rnd_k.uniform(26, 46)
    spin = Vector((rnd_k.uniform(-0.09, 0.09), rnd_k.uniform(-0.09, 0.09), rnd_k.uniform(-0.09, 0.09)))
    DEBRIS.append((ob, t0, sc_len, p0, p1, s0, spin))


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
        faces.append((a, a + 1, b + 1))
        faces.append((a, b + 1, b))
        faces.append((a, b, b + 1))
        faces.append((a + 1, b + 1, a))
        faces.append((a, b + 1, a + 1))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    return me


def make_ring(name, width, loc, rot=(0, 0, 0), color=(0.42, 0.70, 1.0)):
    mat, em = emission_mat(name + "_MAT", color, 0.0)
    ob = bpy.data.objects.new(name, make_ring_mesh(name + "_MESH", width, 128))
    ob.data.materials.append(mat)
    ob.location = loc
    ob.rotation_euler = rot
    scene.collection.objects.link(ob)
    ob.visible_shadow = False
    return ob, em


ring_v, ring_v_em = make_ring("CINE_RING_AIR", 0.013, (0.0, -0.05, 2.75), (math.radians(90), 0, 0))
ring_g_land, ring_g_land_em = make_ring("CINE_RING_LAND", 0.018, (0.0, 0.25, 0.06), (0, 0, 0))
ring_g_burst, ring_g_burst_em = make_ring("CINE_RING_BURST", 0.026, (0.0, 0.25, 0.09), (0, 0, 0))
ring_h1, ring_h1_em = make_ring("CINE_RING_H1", 0.011, (0.0, 0.15, 1.25), (0, 0, 0))
ring_h2, ring_h2_em = make_ring("CINE_RING_H2", 0.011, (0.0, 0.15, 2.35), (0, 0, 0))
ring_h3, ring_h3_em = make_ring("CINE_RING_H3", 0.011, (0.0, 0.15, 3.45), (0, 0, 0))

# dust puffs for the landing slam
dust_mat = bpy.data.materials.new("CINE_DUST_MAT")
dust_mat.use_nodes = True
dnt = dust_mat.node_tree
dnt.nodes.clear()
dout = dnt.nodes.new("ShaderNodeOutputMaterial")
dtr = dnt.nodes.new("ShaderNodeBsdfTransparent")
dem = dnt.nodes.new("ShaderNodeEmission")
dem.inputs["Color"].default_value = (0.11, 0.14, 0.22, 1)
dem.inputs["Strength"].default_value = 0.8
dmix = dnt.nodes.new("ShaderNodeMixShader")
dmix.inputs[0].default_value = 0.26
dnt.links.new(dtr.outputs[0], dmix.inputs[1])
dnt.links.new(dem.outputs[0], dmix.inputs[2])
dnt.links.new(dmix.outputs[0], dout.inputs["Surface"])
try:
    dust_mat.surface_render_method = "BLENDED"
except Exception:
    dust_mat.blend_method = "BLEND"
dust_mesh = ico_mesh("CINE_DUST_MESH", 1.0, 3)
dust_mesh.materials.append(dust_mat)
rnd_d = random.Random(731)
DUST = []
for i in range(0):  # dust puffs disabled (translucent spheres read as flat discs on camera)
    ob = bpy.data.objects.new(f"CINE_DUST_{i:02d}", dust_mesh)
    scene.collection.objects.link(ob)
    ob.visible_shadow = False
    a = math.tau * i / 18 + rnd_d.uniform(-0.15, 0.15)
    DUST.append((ob, a, rnd_d.uniform(0.7, 1.3), rnd_d.uniform(2.8, 4.2),
                 rnd_d.randint(0, 8), rnd_d.uniform(0.22, 0.42), rnd_d.randint(14, 24)))

# ----------------------------------------------------------------------------
# 9. eye material
# ----------------------------------------------------------------------------
def principled(mat):
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    raise RuntimeError("no principled in " + mat.name)


eye_bsdf = principled(bpy.data.materials["MT_Eye1"])
eye_bsdf.inputs["Emission Color"].default_value = (1.0, 0.30, 0.08, 1)

# ----------------------------------------------------------------------------
# 10. rig animation
# ----------------------------------------------------------------------------
ANIM_BONES = [
    "L_Arm", "R_Arm", "L_ForeArm", "R_ForeArm", "L_Hand", "R_Hand",
    "L_UpLeg", "R_UpReg", "L_Leg", "R_Reg", "L_Foot", "R_Foot",
    "Spine", "Spine1", "Spine2", "Neck", "Neck1", "Head", "Jaw",
    "L_Wing", "R_Wing", "L_Wing1", "R_Wing1", "L_Wing2", "R_Wing2", "L_Wing3", "R_Wing3",
]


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
    for name in ANIM_BONES:
        ARM.pose.bones[name].rotation_quaternion = BASE_Q[name].copy()

    p_desc = 1 - ease_out(seg(f, 58, 166))
    landed = 1 - p_desc
    fold = 1 - smooth(seg(f, 98, 164))          # wings folded -> hero spread
    afold = 1 - smooth(seg(f, 122, 168))        # arms hanging -> hero flex
    crouch = smooth(seg(f, 148, 166)) * (1 - smooth(seg(f, 176, 206)))
    mouth = smooth(seg(f, 142, 168))
    look_up = 1 - smooth(seg(f, 92, 150))
    roar = smooth(seg(f, 260, 276)) * (1 - 0.75 * smooth(seg(f, 318, 354)))
    burst_up = smooth(seg(f, 256, 277)) * (1 - 0.72 * smooth(seg(f, 322, 356)))
    idle = landed
    bob = 0.045 * math.sin(2 * math.pi * (f - 166) / 80) * idle
    trem = 0.032 * math.sin(f * 3.3) * roar
    x_off = -0.18 * p_desc
    y_off = 1.25 * p_desc
    z_off = 7.4 * p_desc + bob + trem - 0.30 * crouch
    yaw = math.radians(16) * p_desc + math.radians(1.0) * math.sin(2 * math.pi * f / 190) * idle
    tilt = math.radians(-2.0) * p_desc

    # --- wings
    sway = math.sin(2 * math.pi * (f - 166) / 80)
    lag = math.sin(2 * math.pi * (f - 166) / 80 - 0.6)
    add("L_Wing", [("Z", 44 * fold - 12 * burst_up), ("X", -10 * fold + 10 * burst_up + 2.2 * sway * idle)])
    add("R_Wing", [("Z", -44 * fold + 12 * burst_up), ("X", -10 * fold + 10 * burst_up + 2.2 * sway * idle)])
    add("L_Wing1", [("Z", 18 * fold - 6 * burst_up + 1.6 * lag * idle)])
    add("R_Wing1", [("Z", -18 * fold + 6 * burst_up - 1.6 * lag * idle)])
    add("L_Wing2", [("Z", 12 * fold - 5 * burst_up)])
    add("R_Wing2", [("Z", -12 * fold + 5 * burst_up)])
    add("L_Wing3", [("Z", 10 * fold - 4 * burst_up)])
    add("R_Wing3", [("Z", -10 * fold + 4 * burst_up)])

    # --- arms: hanging -> hero flex -> overhead at burst
    fl = math.sin(2 * math.pi * (f - 166) / 80)
    add("L_Arm", [("Z", -38 * afold + 88 * burst_up), ("Y", 6 * afold + 12 * burst_up - 2.0 * fl * idle)])
    add("R_Arm", [("Z", 38 * afold - 88 * burst_up), ("Y", -6 * afold - 12 * burst_up + 2.0 * fl * idle)])
    add("L_ForeArm", [("Z", -58 * afold - 38 * burst_up), ("Y", 8 * burst_up)])
    add("R_ForeArm", [("Z", 58 * afold + 38 * burst_up), ("Y", -8 * burst_up)])
    add("L_Hand", [("X", 6 * roar)])
    add("R_Hand", [("X", 6 * roar)])

    # --- legs / crouch
    add("L_UpLeg", [("X", -7 * crouch - 4 * fold)])
    add("R_UpReg", [("X", -7 * crouch - 4 * fold)])
    add("L_Leg", [("X", 20 * crouch + 6 * fold)])
    add("R_Reg", [("X", 20 * crouch + 6 * fold)])
    add("L_Foot", [("X", -13 * crouch - 3 * fold)])
    add("R_Foot", [("X", -13 * crouch - 3 * fold)])

    # --- torso / head / jaw
    add("Spine", [("X", 5 * crouch - 2.5 * burst_up + 0.8 * fl * idle)])
    add("Spine1", [("X", 5 * crouch - 3.0 * burst_up + 0.7 * fl * idle)])
    add("Spine2", [("X", 3 * crouch - 2.5 * burst_up - 0.7 * fl * idle)])
    add("Neck", [("X", -5.0 * look_up + 3.5 * crouch - 3.0 * roar)])
    add("Neck1", [("X", -4.5 * look_up + 3.5 * crouch - 3.0 * roar)])
    add("Head", [("X", -6.0 * look_up + 4.5 * crouch - 4.0 * roar + 0.6 * math.sin(f * 2.4) * roar)])
    add("Jaw", [("X", -20.0 * (1 - mouth) + 11.0 * roar + 1.4 * math.sin(f * 2.8) * roar)])

    return Vector((x_off, y_off, z_off)), yaw, tilt


# ----------------------------------------------------------------------------
# 11. camera path
# ----------------------------------------------------------------------------
C_POINT = Vector((0.0, 0.25, 2.15))
HEAD_POINT = Vector((0.0, -0.12, 3.35))


def cam_state(f):
    if f <= 78:  # SHOT A: low angle up into the storm
        t = (f - 1) / 77.0
        e = smooth(t)
        pos = vlerp(Vector((2.0, -5.9, 0.40)), Vector((0.95, -5.3, 0.48)), e)
        p_desc = 1 - ease_out(seg(f, 58, 166))
        tgt = Vector((0.0, 0.25 + 1.15 * p_desc, 2.0 + 7.6 * p_desc - 0.2 * e))
        lens = lerp(30.0, 32.0, e)
        roll = 0.0
        fstop = 5.6
    elif f <= 170:  # SHOT B: descent + landing slam
        t = (f - 79) / 91.0
        e = smooth(t)
        p_desc = 1 - ease_out(seg(f, 58, 166))
        pos = vlerp(Vector((-5.4, -9.2, 1.0)), Vector((-2.6, -10.6, 1.45)), e)
        tgt = Vector((0.05, 0.25 + 1.15 * p_desc, 2.1 + 5.3 * p_desc - 0.35 * e))
        lens = lerp(29.0, 34.0, e)
        roll = lerp(-2.0, 0.0, e)
        fstop = 5.6
    elif f <= 262:  # SHOT C: hero orbit
        t = (f - 171) / 91.0
        e = smooth(t)
        ang = math.radians(lerp(-24.0, 22.0, e))
        R = lerp(11.6, 10.0, e)
        pos = Vector((C_POINT.x + math.sin(ang) * R, C_POINT.y - math.cos(ang) * R, lerp(1.25, 1.75, e)))
        tgt = Vector((C_POINT.x, C_POINT.y, C_POINT.z + 0.08))
        lens = lerp(34.0, 39.0, e)
        roll = lerp(0.6, -0.4, e)
        fstop = 5.0
    elif f <= 290:  # SHOT D1: punch-in during SOUL ENERGY MAX
        t = smooth((f - 263) / 26.0)
        pos = vlerp(Vector((1.35, -7.6, 2.10)), Vector((0.60, -5.35, 2.70)), t)
        tgt = HEAD_POINT + Vector((0.0, -0.05, 0.08 + 0.25 * t))
        lens = lerp(42.0, 52.0, t)
        roll = lerp(-1.5, 0.0, t)
        fstop = 2.8
    elif f <= 318:  # SHOT D2: low wide burst
        t = (f - 291) / 27.0
        e = smooth(t)
        pos = vlerp(Vector((1.9, -7.0, 0.55)), Vector((1.1, -7.8, 0.68)), e)
        tgt = Vector((0.0, 0.30, 2.70))
        lens = lerp(24.0, 27.0, e)
        roll = 0.0
        fstop = 5.6
    else:  # SHOT E: settling hero pull-back
        t = (f - 319) / 41.0
        e = smooth(t)
        pos = vlerp(Vector((1.6, -10.2, 1.65)), Vector((0.5, -12.6, 1.95)), e)
        tgt = Vector((0.0, 0.30, 2.25))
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
    if f >= 166:
        v += 0.40 * math.exp(-(f - 166) / 4.5)
    v += 0.13 * burst_env(f)
    return clamp(v, 0.0, 0.55)


cam_data = bpy.data.cameras.new("CINE_CAM")
cam_data.sensor_width = 36.0
cam = bpy.data.objects.new("CINE_CAM", cam_data)
scene.collection.objects.link(cam)
cam.rotation_mode = "QUATERNION"
scene.camera = cam
cam_data.dof.use_dof = True

# ----------------------------------------------------------------------------
# 12. per-frame state
# ----------------------------------------------------------------------------


def apply_frame(f):
    off, yaw, tilt = rig_state(f)
    ARM.location = BASE_LOC + off
    q_yaw = Quaternion((0, 0, 1), yaw)
    q_tilt = Quaternion((0, 1, 0), tilt)
    ARM.rotation_mode = "QUATERNION"
    ARM.rotation_quaternion = q_yaw @ q_tilt @ BASE_ROT

    pos, tgt, lens, roll, fstop = cam_state(f)
    sh = shake_env(f)
    if sh > 0:
        dx = (math.sin(f * 3.1 + 1.3) * 0.6 + math.sin(f * 7.7) * 0.4) * sh
        dz = (math.cos(f * 2.7) * 0.5 + math.sin(f * 9.1) * 0.35) * sh
        pos = pos + Vector((dx, 0, dz))
        tgt = tgt + Vector((dx * 0.3, 0, dz * 0.3))
    pos = pos + Vector((0.045 * math.sin(f * 0.11), 0, 0.035 * math.sin(f * 0.17)))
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
    sky_flash.inputs[0].default_value = clamp(0.13 * fl + 0.05 * rb, 0.0, 0.32)
    bg.inputs[1].default_value = 0.52 + 0.45 * fl + 0.18 * rb

    eye_bsdf.inputs["Emission Strength"].default_value = eye_value(f)
    spark_em_b.inputs["Strength"].default_value = 30.0 * (0.35 + 0.65 * clamp(rb * 1.3))
    spark_em_w.inputs["Strength"].default_value = 24.0 * (0.35 + 0.65 * clamp(rb * 1.3))
    wem.inputs["Strength"].default_value = 2.6 + 2.2 * rb

    for ob, events in BOLTS:
        ob.hide_render = not bolt_on(events, f)

    for ob, phase, speed in WISPS:
        ob.location.z = -0.6 + ((phase + (f - 1) * speed) % 7.5)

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

    # debris chunks
    for ob, t0, sc_len, p0, p1, s0, spin in DEBRIS:
        if f < t0:
            ob.hide_render = True
            ob.location = p0
            ob.scale = (s0, s0, s0)
            ob.rotation_euler = (0, 0, 0)
        else:
            ob.hide_render = False
            t = clamp((f - t0) / float(sc_len))
            te = 1 - (1 - t) ** 2
            ob.location = p0.lerp(p1, te)
            ob.scale = (s0, s0, s0)
            ob.rotation_euler = (spin.x * (f - t0), spin.y * (f - t0), spin.z * (f - t0))

    # landing ground ring
    if 166 <= f <= 186:
        st_l = 16.0 * (1 - smooth(seg(f, 168, 184)))
        t = ease_out(seg(f, 166, 184))
        r = 0.6 + 5.8 * t
        ring_g_land.scale = (r, r, r)
        ring_g_land_em.inputs["Strength"].default_value = st_l
        ring_g_land.hide_render = st_l < 0.4
    else:
        ring_g_land.hide_render = True
        ring_g_land.scale = (0.3, 0.3, 0.3)
        ring_g_land_em.inputs["Strength"].default_value = 0.0

    # dust puffs
    for ob, ang, r0, r1, delay, size, life in DUST:
        t0 = 166 + delay
        if f < t0 or f > t0 + life:
            ob.hide_render = True
            ob.scale = (0.01, 0.01, 0.01)
        else:
            ob.hide_render = False
            t = (f - t0) / float(life)
            r = lerp(r0, r1, ease_out(t))
            ob.location = (math.cos(ang) * r, 0.25 + math.sin(ang) * r * 0.85, 0.18 + 0.95 * t)
            fade = (0.45 + 0.55 * math.sin(math.pi * min(1.0, t * 1.4))) * (1 - smooth(seg(t, 0.55, 1.0)))
            sc = size * fade
            ob.scale = (sc, sc, sc)

    # burst vertical ring
    if 272 <= f <= 300:
        st_v = 18.0 * (1 - smooth(seg(f, 280, 299)))
        t = ease_out(seg(f, 272, 298))
        r = 0.3 + 3.3 * t
        ring_v.scale = (r, r, r)
        ring_v_em.inputs["Strength"].default_value = st_v
        ring_v.hide_render = st_v < 0.4
    else:
        ring_v.hide_render = True
        ring_v.scale = (0.2, 0.2, 0.2)
        ring_v_em.inputs["Strength"].default_value = 0.0

    # burst ground ring
    if 270 <= f <= 304:
        st_g = 22.0 * (1 - smooth(seg(f, 274, 303)))
        t = ease_out(seg(f, 270, 302))
        r = 0.9 + 7.0 * t
        ring_g_burst.scale = (r, r, r)
        ring_g_burst_em.inputs["Strength"].default_value = st_g
        ring_g_burst.hide_render = st_g < 0.4
    else:
        ring_g_burst.hide_render = True
        ring_g_burst.scale = (0.3, 0.3, 0.3)
        ring_g_burst_em.inputs["Strength"].default_value = 0.0

    # three stacked horizontal rings
    for ob, emn, z0, delay in ((ring_h1, ring_h1_em, 1.25, 0), (ring_h2, ring_h2_em, 2.35, 3), (ring_h3, ring_h3_em, 3.45, 6)):
        f0 = 272 + delay
        if f0 <= f <= f0 + 28:
            st_h = 13.0 * (1 - smooth(seg(f, f0 + 6, f0 + 27)))
            t = ease_out(seg(f, f0, f0 + 26))
            r = 0.5 + 3.6 * t
            ob.scale = (r, r, r)
            emn.inputs["Strength"].default_value = st_h
            ob.hide_render = st_h < 0.4
        else:
            ob.hide_render = True
            ob.scale = (0.2, 0.2, 0.2)
            emn.inputs["Strength"].default_value = 0.0


# ----------------------------------------------------------------------------
# 13. render config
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
sc.view_settings.exposure = -0.35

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
        spark_em_b.inputs["Strength"].keyframe_insert("default_value", frame=f)
        spark_em_w.inputs["Strength"].keyframe_insert("default_value", frame=f)
        wem.inputs["Strength"].keyframe_insert("default_value", frame=f)
        for ob, events in BOLTS:
            ob.keyframe_insert("hide_render", frame=f)
        for ob, phase, speed in WISPS:
            ob.keyframe_insert("location", index=2, frame=f)
        for ob, t0, life, p0, p1, s0, s1 in SPARKS:
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("scale", frame=f)
            ob.keyframe_insert("hide_render", frame=f)
        for ob, t0, sc_len, p0, p1, s0, spin in DEBRIS:
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("rotation_euler", frame=f)
            ob.keyframe_insert("scale", frame=f)
            ob.keyframe_insert("hide_render", frame=f)
        for ob, emn in ((ring_g_land, ring_g_land_em), (ring_v, ring_v_em), (ring_g_burst, ring_g_burst_em),
                        (ring_h1, ring_h1_em), (ring_h2, ring_h2_em), (ring_h3, ring_h3_em)):
            ob.keyframe_insert("scale", frame=f)
            ob.keyframe_insert("hide_render", frame=f)
            emn.inputs["Strength"].keyframe_insert("default_value", frame=f)
        for ob, ang, r0, r1, delay, size, life in DUST:
            ob.keyframe_insert("location", frame=f)
            ob.keyframe_insert("scale", frame=f)
            ob.keyframe_insert("hide_render", frame=f)
        if f % 60 == 0:
            print("BAKED", f)
    sc.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "obelisk_cinematic.blend"))
    print("SAVED_OBELISK_CINEMATIC_BLEND")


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