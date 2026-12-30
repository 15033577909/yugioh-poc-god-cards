# -*- coding: utf-8 -*-
"""
Slifer the Sky Dragon — procedural Blender model builder (v3, front-view upright pose)
Run: blender -b --factory-startup --python build_slifer.py

Reference: official S.H.MonsterArts Slifer figure front views + anime/card art.
- Upright cobra-like torso: black segmented belly column on the front, red armored back
- Crown of sharp red blades around a blue forehead gem, narrow yellow eyes, hooked snout
- Double mouths: main mouth + second lower jaw with blue tongue and white triangular teeth
- Huge glossy red bat wings with angular bones, elbow blades, big white wing claws
- Two strong arms with 3 big white talons each, NO legs — lower body is a spiked serpent tail curling on the dais
"""
import bpy, bmesh, math, random, os, sys, time
from mathutils import Vector, Matrix, Euler, Quaternion
from mathutils.geometry import tessellate_polygon

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
BLEND_PATH = os.path.join(OUT_DIR, "slifer_sky_dragon.blend")
GLB_PATH = os.path.join(OUT_DIR, "slifer_sky_dragon.glb")

def clamp(v, a=0.0, b=1.0): return max(a, min(b, v))
def smoothstep(a, b, x):
    t = clamp((x - a) / (b - a)) if b != a else 0.0
    return t * t * (3 - 2 * t)

# ------------------------------------------------------------
# Geometry helpers
# ------------------------------------------------------------
def bm_geom(bm):
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    idx = {v: i for i, v in enumerate(bm.verts)}
    return [v.co.copy() for v in bm.verts], [tuple(idx[v] for v in f.verts) for f in bm.faces]

def geom_ico(radius=1.0, subdiv=2, scale=(1, 1, 1), matrix=None):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
    if matrix is not None:
        bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts)
    g = bm_geom(bm); bm.free(); return g

def catmull(pts, n_per=14):
    P = [Vector(p) for p in pts]
    if len(P) == 2:
        return [P[0].lerp(P[1], i / n_per) for i in range(n_per + 1)]
    ext = [P[0] * 2 - P[1]] + P + [P[-1] * 2 - P[-2]]
    out = []
    for i in range(len(P) - 1):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        for k in range(n_per):
            t = k / n_per; t2 = t * t; t3 = t2 * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t +
                              (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                              (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(P[-1])
    return out

def resample_points(points, n):
    d = [0.0]
    for i in range(1, len(points)): d.append(d[-1] + (points[i] - points[i - 1]).length)
    total = d[-1]; out = []; j = 0
    for i in range(n):
        target = total * i / (n - 1)
        while j < len(d) - 2 and d[j + 1] < target: j += 1
        seg = d[j + 1] - d[j]
        k = 0.0 if seg < 1e-9 else clamp((target - d[j]) / seg)
        out.append(points[j].lerp(points[j + 1], k))
    return out

def frames_along(points, initial_normal=None):
    n = len(points); T = []
    for i in range(n):
        if i == 0: t = points[1] - points[0]
        elif i == n - 1: t = points[-1] - points[-2]
        else: t = points[i + 1] - points[i - 1]
        if t.length < 1e-9: t = Vector((0, 0, 1))
        T.append(t.normalized())
    if initial_normal is None: initial_normal = Vector((0, 1, 0))
    nrm = Vector(initial_normal) - T[0] * Vector(initial_normal).dot(T[0])
    if nrm.length < 1e-5:
        nrm = Vector((1, 0, 0)) - T[0] * T[0].x
    nrm.normalize()
    N = [nrm]; B = [T[0].cross(nrm).normalized()]
    for i in range(1, n):
        v = N[-1] - T[i] * N[-1].dot(T[i])
        if v.length < 1e-5: v = B[-1] - T[i] * B[-1].dot(T[i])
        v.normalize(); N.append(v); B.append(T[i].cross(v).normalized())
    return T, N, B

def tube_geom(points, radii, sides=10, cap=True):
    n = len(points)
    T, N, B = frames_along(points)
    verts = []; faces = []
    for i in range(n):
        r = radii[i]
        for j in range(sides):
            a = 2 * math.pi * j / sides
            verts.append(points[i] + N[i] * (math.cos(a) * r) + B[i] * (math.sin(a) * r))
    for i in range(n - 1):
        for j in range(sides):
            a = i * sides + j; b = i * sides + (j + 1) % sides
            c = (i + 1) * sides + (j + 1) % sides; d = (i + 1) * sides + j
            faces.append((a, b, c, d))
    if cap:
        c0 = len(verts); verts.append(points[0].copy())
        for j in range(sides): faces.append((c0, (j + 1) % sides, j))
        c1 = len(verts); verts.append(points[-1].copy()); base = (n - 1) * sides
        for j in range(sides): faces.append((c1, base + j, base + (j + 1) % sides))
    return verts, faces

def interp_list(vals, t):
    if len(vals) == 1: return vals[0]
    f = clamp(t) * (len(vals) - 1); i = int(f); k = f - i
    i2 = min(i + 1, len(vals) - 1)
    return vals[i] * (1 - k) + vals[i2] * k

def tube_ctrl(ctrl, radii, sides=10, per=10, cap=True):
    pts = catmull(ctrl, per) if len(ctrl) > 2 else [Vector(ctrl[0]).lerp(Vector(ctrl[1]), i / per) for i in range(per + 1)]
    n = len(pts)
    rad = [interp_list(radii, i / (n - 1)) for i in range(n)]
    return tube_geom(pts, rad, sides=sides, cap=cap)

def blade_geom(ctrl, half_widths, half_thicks, per=8, normal0=(0, 0, 1), cap=True):
    """Sharp 4-sided (diamond cross-section) blade along a curve: N axis = blade width, B axis = thickness."""
    pts = catmull(ctrl, per) if len(ctrl) > 2 else [Vector(ctrl[0]).lerp(Vector(ctrl[1]), i / per) for i in range(per + 1)]
    n = len(pts)
    T, N, B = frames_along(pts, initial_normal=Vector(normal0))
    verts = []; faces = []
    for i in range(n):
        t = i / (n - 1)
        w = interp_list(half_widths, t); th = interp_list(half_thicks, t)
        ring = [N[i] * w, B[i] * th, -N[i] * w, -B[i] * th]
        verts += [pts[i] + o for o in ring]
    for i in range(n - 1):
        for j in range(4):
            a = i * 4 + j; b = i * 4 + (j + 1) % 4
            c = (i + 1) * 4 + (j + 1) % 4; d = (i + 1) * 4 + j
            faces.append((a, b, c, d))
    if cap:
        c0 = len(verts); verts.append(pts[0].copy())
        for j in range(4): faces.append((c0, (j + 1) % 4, j))
        c1 = len(verts); verts.append(pts[-1].copy()); base = (n - 1) * 4
        for j in range(4): faces.append((c1, base + j, base + (j + 1) % 4))
    return verts, faces

def tooth_geom(base, tip, r0, bend=(0, 0, 0), sides=4, segs=4, r_tip=0.004):
    base = Vector(base); tip = Vector(tip); bend = Vector(bend)
    pts = []
    for i in range(segs + 1):
        t = i / segs
        pts.append(base.lerp(tip, t) + bend * (4 * t * (1 - t)))
    radii = [r0 * (1 - i / segs) ** 0.9 + r_tip * (i / segs) for i in range(segs + 1)]
    radii[0] = r0; radii[-1] = r_tip
    return tube_geom(pts, radii, sides=sides, cap=True)

def prism_blade(outline, thickness_vec):
    outline = [Vector(p) for p in outline]; tv = Vector(thickness_vec) * 0.5
    n = len(outline)
    verts = [p + tv for p in outline] + [p - tv for p in outline]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append((i, j, n + j, n + i))
    return verts, faces

def superellipse_loft(sections, sides=20, cap=True):
    verts = []; faces = []
    for (y, zc, w, h, p) in sections:
        for j in range(sides):
            a = 2 * math.pi * j / sides
            ca, sa = math.cos(a), math.sin(a)
            x = w * math.copysign(abs(ca) ** (2.0 / p), ca)
            z = h * math.copysign(abs(sa) ** (2.0 / p), sa)
            verts.append(Vector((x, y, zc + z)))
    n = len(sections)
    for i in range(n - 1):
        for j in range(sides):
            a = i * sides + j; b = i * sides + (j + 1) % sides
            c = (i + 1) * sides + (j + 1) % sides; d = (i + 1) * sides + j
            faces.append((a, b, c, d))
    if cap:
        c0 = len(verts); verts.append(Vector((0, sections[0][0], sections[0][1])))
        for j in range(sides): faces.append((c0, (j + 1) % sides, j))
        c1 = len(verts); verts.append(Vector((0, sections[-1][0], sections[-1][1])))
        base = (n - 1) * sides
        for j in range(sides): faces.append((c1, base + j, base + (j + 1) % sides))
    return verts, faces

def faceted_head_loft(sections, cap=True):
    """Angular dragon-skull loft: 8-vertex rings with a sharp top ridge.
    sections: (y, zc, w, h, topf)."""
    verts = []; faces = []
    for (y, zc, w, h, topf) in sections:
        zt = zc + h; zb = zc - h
        ring = [(w * topf, zt), (w * 0.86, zc + 0.28 * h), (w * 0.94, zc - 0.32 * h),
                (w * 0.44, zb), (-w * 0.44, zb), (-w * 0.94, zc - 0.32 * h),
                (-w * 0.86, zc + 0.28 * h), (-w * topf, zt)]
        verts.extend(Vector((x, y, z)) for (x, z) in ring)
    n = len(sections); sides = 8
    for i in range(n - 1):
        for j in range(sides):
            a = i * sides + j; b = i * sides + (j + 1) % sides
            c = (i + 1) * sides + (j + 1) % sides; d = (i + 1) * sides + j
            faces.append((a, b, c, d))
    if cap:
        faces.append(tuple(range(sides)))
        faces.append(tuple(reversed(range((n - 1) * sides, n * sides))))
    return verts, faces

def section_at(sections, y):
    if y >= sections[0][0]: return sections[0][1:]
    if y <= sections[-1][0]: return sections[-1][1:]
    for i in range(len(sections) - 1):
        y0 = sections[i][0]; y1 = sections[i + 1][0]
        if y1 <= y <= y0:
            k = (y0 - y) / (y0 - y1)
            return tuple(sections[i][j] * (1 - k) + sections[i + 1][j] * k for j in range(1, 5))
    return sections[-1][1:]

def recalc_mesh_normals(mesh):
    bm = bmesh.new(); bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh); bm.free()

def make_obj(name, verts, faces, coll, mats=None, mat_idx=None, parent=None,
             smooth=True, matrix=None, location=None, rotation=None):
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    mesh.update(); recalc_mesh_normals(mesh)
    if mats:
        for m in mats: mesh.materials.append(m)
    if mat_idx is not None:
        for p, mi in zip(mesh.polygons, mat_idx): p.material_index = mi
    if smooth:
        for p in mesh.polygons: p.use_smooth = True
    obj = bpy.data.objects.new(name, mesh); coll.objects.link(obj)
    if parent is not None: obj.parent = parent
    if matrix is not None: obj.matrix_local = matrix
    else:
        if location is not None: obj.location = location
        if rotation is not None: obj.rotation_euler = rotation
    return obj

class Accum:
    def __init__(self, name, coll, mats, parent=None):
        self.name = name; self.coll = coll; self.mats = mats; self.parent = parent
        self.v = []; self.f = []; self.mi = []
    def add(self, geom, mat_index=0, matrix=None):
        verts, faces = geom[0], geom[1]
        off = len(self.v)
        for p in verts:
            p = Vector(p)
            if matrix is not None: p = matrix @ p
            self.v.append((p.x, p.y, p.z))
        for f in faces: self.f.append(tuple(i + off for i in f))
        self.mi.extend([mat_index] * len(faces))
    def finish(self, smooth=True):
        return make_obj(self.name, self.v, self.f, self.coll, self.mats, self.mi, self.parent, smooth)

def make_empty(name, coll, parent=None, location=(0, 0, 0), rotation=(0, 0, 0), size=1.0):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = 'PLAIN_AXES'; obj.empty_display_size = size
    coll.objects.link(obj)
    if parent is not None: obj.parent = parent
    obj.location = location; obj.rotation_euler = rotation
    return obj

# ============================================================
# Scene reset / collections
# ============================================================
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
def new_coll(name):
    c = bpy.data.collections.new(name); scene.collection.children.link(c); return c
COL_MODEL = new_coll("SLIFER_MODEL")
COL_STAGE = new_coll("STAGE")
COL_LIGHTS = new_coll("LIGHTS")
COL_CAM = new_coll("CAMERAS")
COL_FX = new_coll("FX")

ROOT = make_empty("SL_Root", COL_MODEL, size=1.5)
# 正面站姿：根节点不旋转，头略微转向镜头即可

# ============================================================
# Materials — glossy anime-figure red / black / white / blue
# ============================================================
def mat_flat(name, color, rough=0.36, metal=0.12, coat=0.0, emission=None, estr=0.0, spec=0.5):
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    b = mat.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*color, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        try: b.inputs["Coat Weight"].default_value = coat
        except Exception: pass
    if spec != 0.5:
        try: b.inputs["Specular IOR Level"].default_value = spec
        except Exception: pass
    if emission is not None:
        b.inputs["Emission Color"].default_value = (*emission, 1.0)
        b.inputs["Emission Strength"].default_value = estr
    return mat

MAT_RED = mat_flat("MAT_Red_Armor", (0.50, 0.011, 0.026), rough=0.30, metal=0.15, coat=0.30)
MAT_RED_DARK = mat_flat("MAT_Red_Dark", (0.16, 0.004, 0.010), rough=0.40, metal=0.12, coat=0.12)
MAT_WING = mat_flat("MAT_Wing_Membrane", (0.22, 0.005, 0.013), rough=0.68, metal=0.0, coat=0.0, spec=0.25)
MAT_BLACK = mat_flat("MAT_Belly_Black", (0.008, 0.010, 0.020), rough=0.22, metal=0.45, coat=0.25)
MAT_FRAME = mat_flat("MAT_Belly_Frame", (0.36, 0.40, 0.50), rough=0.30, metal=0.55)
MAT_IVORY = mat_flat("MAT_Ivory", (0.82, 0.83, 0.82), rough=0.24, metal=0.05, spec=0.55)
MAT_MOUTH_BLUE = mat_flat("MAT_Mouth_Blue", (0.008, 0.045, 0.20), rough=0.40, metal=0.05,
                          emission=(0.01, 0.10, 0.45), estr=0.15)
MAT_MOUTH_DARK = mat_flat("MAT_Mouth_Dark", (0.006, 0.010, 0.030), rough=0.5, metal=0.05)
MAT_EYE = mat_flat("MAT_Eye_Glow", (0.9, 0.52, 0.03), rough=0.25, metal=0.0,
                   emission=(1.0, 0.62, 0.05), estr=4.2)
MAT_PUPIL = mat_flat("MAT_Pupil", (0.0, 0.0, 0.0), rough=1.0, metal=0.0, spec=0.0)
MAT_GEM = mat_flat("MAT_Gem_Blue", (0.008, 0.14, 0.55), rough=0.07, metal=0.15,
                   emission=(0.012, 0.16, 0.9), estr=1.6)
MAT_GLOW = mat_flat("MAT_MouthGlow", (0.08, 0.45, 1.0), rough=0.3,
                    emission=(0.10, 0.55, 1.0), estr=5.0)
MAT_BOLT = mat_flat("MAT_Bolt", (0.3, 0.7, 1.0), rough=0.3, emission=(0.42, 0.75, 1.0), estr=9.0)
MAT_BOLT_SKY = mat_flat("MAT_BoltSky", (0.3, 0.7, 1.0), rough=0.3, emission=(0.48, 0.78, 1.0), estr=16.0)
MAT_RING = mat_flat("MAT_Ring_Ice", (0.5, 0.7, 0.9), rough=0.3, metal=0.3,
                    emission=(0.5, 0.78, 1.0), estr=4.5)
MAT_EMBER = mat_flat("MAT_Ember", (0.8, 0.3, 0.06), rough=0.4, emission=(1.0, 0.42, 0.08), estr=4.0)
MAT_STONE = mat_flat("MAT_Stone", (0.016, 0.020, 0.034), rough=0.36, metal=0.25)

# ============================================================
# Body: upright neck/torso + serpent tail curling on the dais
# ============================================================
GROUND_Z = -5.20
BODY_PTS = [
    (0.00, -0.20, 5.10), (0.00, -0.12, 4.55), (0.00, -0.05, 3.95), (0.00, 0.02, 3.30),
    (0.00, 0.12, 2.60), (0.00, 0.30, 1.90), (0.10, 0.55, 1.20), (0.45, 0.95, 0.45),
    (1.35, 1.35, -0.25), (2.55, 1.55, -0.85), (3.75, 1.45, -1.70), (4.60, 1.05, -2.85),
    (4.55, 0.55, -3.95), (3.55, 0.15, -4.60), (2.00, -0.05, -4.75), (0.40, 0.15, -4.70),
    (-1.00, 0.55, -4.65), (-2.10, 1.05, -4.35), (-2.70, 1.55, -3.90),
]
BODY_RKEYS = [(0.0, 0.56), (0.07, 0.64), (0.17, 0.80), (0.30, 0.90), (0.44, 0.88),
              (0.56, 0.78), (0.68, 0.62), (0.82, 0.44), (0.93, 0.24), (1.0, 0.022)]
COIL_CENTER = Vector((0.5, 1.0, -2.0))

def body_radius(t):
    for i in range(len(BODY_RKEYS) - 1):
        t0, r0 = BODY_RKEYS[i]; t1, r1 = BODY_RKEYS[i + 1]
        if t0 <= t <= t1:
            k = (t - t0) / (t1 - t0); k2 = k * k * (3 - 2 * k)
            return r0 + (r1 - r0) * k2
    return BODY_RKEYS[-1][1]

BODY_PTS_RES = resample_points(catmull(BODY_PTS, 26), 241)
BODY_T, BODY_N, BODY_B = frames_along(BODY_PTS_RES, initial_normal=Vector((0.0, -1.0, 0.0)))
BODY_R = [body_radius(i / (len(BODY_PTS_RES) - 1)) for i in range(len(BODY_PTS_RES))]
SL_Body = make_obj("SL_Body", *tube_geom(BODY_PTS_RES, BODY_R, sides=22, cap=True),
                   COL_MODEL, [MAT_RED], parent=ROOT)

def body_frame_at(t):
    f = clamp(t) * (len(BODY_PTS_RES) - 1)
    i = int(f); k = f - i; i2 = min(i + 1, len(BODY_PTS_RES) - 1)
    P = BODY_PTS_RES[i].lerp(BODY_PTS_RES[i2], k)
    T = BODY_T[i].lerp(BODY_T[i2], k).normalized()
    N = BODY_N[i].lerp(BODY_N[i2], k).normalized()
    B = BODY_B[i].lerp(BODY_B[i2], k).normalized()
    r = BODY_R[i] * (1 - k) + BODY_R[i2] * k
    return P, T, N, B, r

def belly_angle_at(t):
    P, T, N, B, r = body_frame_at(t)
    w_tail = smoothstep(2.0, 0.9, P.z)  # 0 = upright torso (front), 1 = tail coil (toward center)
    front = Vector((0, -1, 0.05)); front = front - T * front.dot(T)
    if front.length < 1e-5: front = Vector((0, -1, 0))
    front.normalize()
    v = COIL_CENTER - P; v = v - T * v.dot(T)
    if v.length < 1e-5: v = front
    v.normalize()
    raw = front * (1 - w_tail) + v * w_tail
    raw = raw - T * raw.dot(T)
    if raw.length < 1e-5: raw = front
    raw.normalize()
    return math.atan2(raw.dot(B), raw.dot(N))

# ---- Belly: pale steel frame + black plates on top ----
def build_belly_layer(name, mat, n, t0, t1, span_frac, arc, radius_off, seg, solidify_thick):
    acc = Accum(name, COL_MODEL, [mat], ROOT)
    span = (t1 - t0) / n
    for k in range(n):
        mid = t0 + span * (k + 0.5)
        ta = mid - span * span_frac * 0.5; tb = mid + span * span_frac * 0.5
        rows = []
        for tt in (ta, tb):
            P, T, N, B, r = body_frame_at(tt)
            a0 = belly_angle_at(tt)
            row = []
            for i in range(seg + 1):
                a = a0 - arc + 2 * arc * i / seg
                row.append(P + (N * math.cos(a) + B * math.sin(a)) * (r + radius_off))
            rows.append(row)
        v = rows[0] + rows[1]; f = []
        for i in range(seg):
            f.append((i, i + 1, seg + 2 + i, seg + 1 + i))
        acc.add((v, f), 0)
    obj = acc.finish(smooth=True)
    m = obj.modifiers.new("Solidify", "SOLIDIFY"); m.thickness = solidify_thick; m.offset = 0.0
    return obj

SL_BellyFrame = build_belly_layer("SL_Belly_Frame", MAT_FRAME, 35, 0.008, 0.935, 0.96, 1.14, 0.028, 9, 0.038)
SL_BellyPlates = build_belly_layer("SL_Belly_Plates", MAT_BLACK, 35, 0.008, 0.935, 0.82, 1.00, 0.064, 8, 0.05)

# ---- Dorsal blade fins ----
def build_dorsal_fins():
    acc = Accum("SL_DorsalFins", COL_MODEL, [MAT_RED], ROOT)
    n = 18
    for k in range(n):
        t = 0.035 + (0.905 - 0.035) * k / (n - 1)
        P, T, N, B, r = body_frame_at(t)
        a0 = belly_angle_at(t)
        belly = N * math.cos(a0) + B * math.sin(a0)
        out = -belly
        if P.z < 2.2:
            out = out + Vector((0, 0, 0.30)) * 0.5
        out = out - T * out.dot(T)
        if out.length < 1e-5: out = Vector((0, 0, 1))
        out.normalize()
        if t < 0.30:
            L = 0.95 - 0.35 * smoothstep(0.10, 0.30, t)
        else:
            L = 1.10 - 0.62 * smoothstep(0.55, 0.92, t)
        L = max(0.45, L)
        base_mid = P + out * (r * 0.93)
        hl = 0.24 + 0.16 * L
        f_front = base_mid - T * hl; f_back = base_mid + T * hl
        tip = base_mid + out * L + T * (0.50 * L)
        thick_vec = T.cross(out).normalized() * 0.11
        acc.add(prism_blade([f_front, f_back, tip], thick_vec), 0)
    return acc.finish(smooth=False)

SL_DorsalFins = build_dorsal_fins()

# ---- Torso flank armor blades (the red hip/rib blades from the figure) ----
def build_flank_blades():
    acc = Accum("SL_FlankBlades", COL_MODEL, [MAT_RED], ROOT)
    specs = [(3.15, 0.78, 0.72), (2.45, 0.86, 1.05), (1.72, 0.82, 0.90)]
    for s in (-1, 1):
        for (z, x0, L) in specs:
            base = Vector((s * x0 * 0.80, 0.14, z + 0.12))
            mid = Vector((s * (x0 + 0.48 * L), 0.06, z - 0.10))
            tip = Vector((s * (x0 + 0.95 * L), 0.02, z - 0.52))
            acc.add(blade_geom([base, mid, tip],
                               [0.17, 0.20, 0.012], [0.065, 0.085, 0.010], per=6, normal0=(0, 0, 1)), 0)
    return acc.finish(smooth=False)

SL_FlankBlades = build_flank_blades()

# ============================================================
# Head (front-facing, crown of blades, blue gem, double mouths)
# ============================================================
HEAD_LOC = Vector((0.0, -1.10, 5.28))
HEAD_ROT = Euler((-0.10, 0.0, -0.50), 'XYZ')
SL_Head = make_empty("SL_Head", COL_MODEL, parent=ROOT, location=HEAD_LOC, rotation=HEAD_ROT, size=1.2)
SL_Head.scale = (1.22, 1.22, 1.22)

# faceted angular dragon skull: (y, zc, w, h, topf)
CRAN_SECTIONS = [
    (1.15, 0.18, 0.50, 0.42, 0.20), (0.55, 0.32, 0.82, 0.60, 0.16),
    (-0.10, 0.38, 0.94, 0.68, 0.13), (-0.75, 0.32, 0.80, 0.56, 0.14),
    (-1.30, 0.24, 0.58, 0.40, 0.18), (-1.80, 0.16, 0.40, 0.28, 0.22),
    (-2.12, 0.10, 0.24, 0.16, 0.26), (-2.28, 0.08, 0.10, 0.06, 0.30),
]
cv, cf = faceted_head_loft(CRAN_SECTIONS)
SL_Cranium = make_obj("SL_Cranium", cv, cf, COL_MODEL, [MAT_RED], parent=SL_Head, smooth=False)

# hooked upper snout tip
beak_outline = [Vector((0, -1.62, 0.38)), Vector((0, -1.98, 0.20)), Vector((0, -2.36, -0.24)),
                Vector((0, -2.10, -0.04)), Vector((0, -1.82, -0.02))]
SL_Beak = make_obj("SL_Beak", *prism_blade(beak_outline, (0.28, 0, 0)),
                   COL_MODEL, [MAT_RED], parent=SL_Head, smooth=False)

# brow ridges + angular cheek plates
pl_acc = Accum("SL_HeadPlates", COL_MODEL, [MAT_RED], SL_Head)
for s in (-1, 1):
    pl_acc.add(blade_geom([(s * 0.16, -0.28, 0.92), (s * 0.52, -0.76, 0.88), (s * 0.94, -1.04, 0.66)],
                          [0.09, 0.13, 0.045], [0.10, 0.13, 0.055], per=7, normal0=(0, 0, 1)), 0)
    # cheek fin plate lying against the side of the skull
    pl_acc.add(blade_geom([(s * 0.86, -0.18, 0.12), (s * 0.88, -0.78, 0.02), (s * 0.72, -1.36, -0.16)],
                          [0.24, 0.22, 0.06], [0.09, 0.085, 0.04], per=7, normal0=(0, 0, 1)), 0)
SL_HeadPlates = pl_acc.finish(smooth=False)

# central tall crest blade (YZ plane)
crest_outline = [Vector((0, 0.16, 0.95)), Vector((0, 0.02, 1.68)), Vector((0, 0.18, 2.26)),
                 Vector((0, 0.72, 2.74)), Vector((0, 1.18, 2.02)), Vector((0, 1.40, 1.38)),
                 Vector((0, 1.22, 0.84))]
SL_CrestFin = make_obj("SL_CrestFin", *prism_blade(crest_outline, (0.38, 0, 0)),
                       COL_MODEL, [MAT_RED], parent=SL_Head, smooth=False)

# crown of thick swept-back curved plates (closer to the figure's layered crest, less "sun rays")
horns_acc = Accum("SL_HeadHorns", COL_MODEL, [MAT_RED], SL_Head)
for s in (-1, 1):
    # inner crown plates: rise then curve strongly backwards
    horns_acc.add(blade_geom([(s * 0.34, 0.08, 0.95), (s * 0.52, 0.36, 1.52),
                              (s * 0.70, 0.82, 2.02), (s * 0.84, 1.42, 2.38)],
                             [0.30, 0.30, 0.22, 0.012], [0.16, 0.15, 0.11, 0.010], per=9), 0, None)
    # outer crown plates: broad, swept up and back
    horns_acc.add(blade_geom([(s * 0.62, 0.16, 0.82), (s * 0.98, 0.48, 1.22),
                              (s * 1.38, 0.98, 1.55), (s * 1.70, 1.62, 1.74)],
                             [0.28, 0.27, 0.19, 0.012], [0.15, 0.14, 0.10, 0.010], per=9), 0, None)
    # mid side blades, swept back
    horns_acc.add(blade_geom([(s * 0.80, 0.10, 0.36), (s * 1.28, 0.36, 0.52),
                              (s * 1.66, 0.95, 0.62)],
                             [0.22, 0.16, 0.012], [0.12, 0.09, 0.010], per=8), 0, None)
    # lower cheek blades
    horns_acc.add(blade_geom([(s * 0.72, -0.10, -0.02), (s * 1.16, 0.16, -0.26),
                              (s * 1.52, 0.74, -0.46)],
                             [0.19, 0.13, 0.012], [0.11, 0.08, 0.010], per=8), 0, None)
    # short brow nubs above the eyes
    horns_acc.add(blade_geom([(s * 0.36, -0.48, 0.88), (s * 0.42, -0.66, 1.00),
                              (s * 0.48, -0.84, 1.12)],
                             [0.10, 0.085, 0.008], [0.075, 0.062, 0.008], per=6), 0, None)
    # rear crown plates behind
    horns_acc.add(blade_geom([(s * 0.55, 0.55, 0.78), (s * 0.72, 0.95, 1.06),
                              (s * 0.88, 1.38, 1.28)],
                             [0.17, 0.12, 0.010], [0.09, 0.07, 0.009], per=6), 0, None)
# central upright sword blade (slightly shorter, swept back a touch)
horns_acc.add(blade_geom([(0, 0.14, 1.02), (0, 0.08, 1.78), (0, 0.16, 2.52)],
                         [0.27, 0.20, 0.012], [0.15, 0.12, 0.012], per=7, normal0=(1, 0, 0)), 0, None)
SL_HeadHorns = horns_acc.finish(smooth=False)

# prominent slanted yellow eyes + black slit pupils
def build_eyes():
    acc = Accum("SL_Eyes", COL_MODEL, [MAT_EYE], SL_Head)
    pup = Accum("SL_Pupils", COL_MODEL, [MAT_PUPIL], SL_Head)
    for s in (-1, 1):
        acc.add(blade_geom([(s * 0.24, -1.40, 0.39), (s * 0.46, -1.30, 0.48), (s * 0.68, -1.11, 0.57)],
                           [0.036, 0.086, 0.030], [0.024, 0.044, 0.020], per=6, normal0=(0, 0, 1)), 0, None)
        pup.add(tooth_geom((s * 0.47, -1.335, 0.43), (s * 0.455, -1.335, 0.575),
                           0.026, sides=4, segs=2, r_tip=0.014), 0, None)
    acc.finish(smooth=False); pup.finish(smooth=False)
build_eyes()

# blue forehead gem (vertical oval cabochon on the forehead)
def build_gem():
    c = Vector((0.0, -0.74, 1.00))
    rot = Matrix.Rotation(0.55, 4, 'X')
    sock = geom_ico(radius=1.0, subdiv=3, scale=(0.195, 0.065, 0.265),
                    matrix=Matrix.Translation(c + Vector((0, 0.045, -0.01))) @ rot)
    make_obj("SL_GemSocket", sock[0], sock[1], COL_MODEL, [MAT_RED_DARK], parent=SL_Head)
    gem = geom_ico(radius=1.0, subdiv=3, scale=(0.155, 0.090, 0.225),
                   matrix=Matrix.Translation(c) @ rot)
    return make_obj("SL_Gem", gem[0], gem[1], COL_MODEL, [MAT_GEM], parent=SL_Head)
SL_Gem = build_gem()

# dark throat backdrop
cav = geom_ico(radius=1.0, subdiv=2, scale=(0.50, 0.92, 0.75), matrix=Matrix.Translation((0, -0.55, -0.62)))
SL_MouthCavity = make_obj("SL_MouthCavity", cav[0], cav[1], COL_MODEL, [MAT_MOUTH_DARK], parent=SL_Head)

# ---- main lower jaw (closes the upper mouth) ----
SL_JawMain = make_empty("SL_JawMain", COL_MODEL, parent=SL_Head, location=(0, 0.05, -0.32), rotation=(0.38, 0, 0), size=0.6)
MID_SECTIONS = [
    (0.28, 0.00, 0.72, 0.21, 3.6), (-0.40, 0.00, 0.68, 0.20, 3.8), (-1.05, 0.01, 0.54, 0.17, 3.8),
    (-1.62, 0.02, 0.38, 0.14, 3.6), (-2.02, 0.03, 0.20, 0.09, 3.3), (-2.22, 0.03, 0.05, 0.03, 3.0),
]
mv, mf = superellipse_loft(MID_SECTIONS, sides=20)
SL_JawMain_Mesh = make_obj("SL_JawMain_Mesh", mv, mf, COL_MODEL, [MAT_RED], parent=SL_JawMain)

# ---- second lower jaw (big open mouth with blue tongue) ----
SL_JawLower = make_empty("SL_JawLower", COL_MODEL, parent=SL_Head, location=(0, 0.05, -0.80), rotation=(0.60, 0, 0), size=0.6)
LOW_SECTIONS = [
    (0.35, 0.00, 0.82, 0.29, 3.8), (-0.40, 0.02, 0.82, 0.30, 4.0), (-1.15, 0.04, 0.68, 0.26, 4.0),
    (-1.85, 0.06, 0.50, 0.21, 3.8), (-2.40, 0.07, 0.30, 0.14, 3.5), (-2.70, 0.08, 0.06, 0.045, 3.0),
]
lv, lf = superellipse_loft(LOW_SECTIONS, sides=20)
SL_JawLower_Mesh = make_obj("SL_JawLower_Mesh", lv, lf, COL_MODEL, [MAT_RED], parent=SL_JawLower)

tg = geom_ico(radius=1.0, subdiv=2, scale=(0.30, 0.74, 0.06),
              matrix=Matrix.Translation((0, -1.25, 0.155)) @ Matrix.Rotation(-0.06, 4, 'X'))
SL_Tongue = make_obj("SL_Tongue", tg[0], tg[1], COL_MODEL, [MAT_MOUTH_BLUE], parent=SL_JawLower)

# ---- teeth ----
def add_tooth_row(acc, sections, ys, dir_sign, sizes, x_inset=0.08, z_lift=0.03, rad=0.055, bend_y=0.05, y_tilt=-0.03):
    for side in (-1, 1):
        for i, y in enumerate(ys):
            zc, w, h, p = section_at(sections, y)
            x = side * (w - x_inset)
            if x < 0.02: continue
            z = zc + dir_sign * (h - z_lift)
            base = Vector((x, y, z)); L = sizes[min(i, len(sizes) - 1)] * 0.86
            tip = base + Vector((side * 0.012, y_tilt, dir_sign * L))
            acc.add(tooth_geom(base, tip, rad, bend=(0, bend_y, 0), sides=4, segs=3), 0)

# upper snout teeth
teeth_u = Accum("SL_UpperTeeth", COL_MODEL, [MAT_IVORY], SL_Head)
add_tooth_row(teeth_u, CRAN_SECTIONS, [-0.45, -0.78, -1.10, -1.42, -1.72, -1.96],
              -1, [0.26, 0.36, 0.28, 0.38, 0.30, 0.38], x_inset=0.075, z_lift=0.035, rad=0.062, bend_y=0.045)
zc, w, h, p = section_at(CRAN_SECTIONS, -2.06)
for x in (-0.105, -0.035, 0.035, 0.105):
    base = Vector((x, -2.06, zc - h + 0.025))
    tip = base + Vector((x * 0.5, -0.05, -0.30))
    teeth_u.add(tooth_geom(base, tip, 0.048, bend=(0, 0.03, 0), sides=4, segs=3), 0)
SL_UpperTeeth = teeth_u.finish(smooth=False)

# main lower jaw teeth (up + small down)
teeth_m = Accum("SL_JawMain_Teeth", COL_MODEL, [MAT_IVORY], SL_JawMain)
ys_m = [-0.26, -0.55, -0.84, -1.13, -1.42, -1.71, -1.96]
add_tooth_row(teeth_m, MID_SECTIONS, ys_m, 1, [0.22, 0.29, 0.24, 0.31, 0.25, 0.30, 0.34],
              x_inset=0.065, z_lift=0.028, rad=0.050, bend_y=0.042, y_tilt=-0.03)
add_tooth_row(teeth_m, MID_SECTIONS, [-0.48, -0.82, -1.16, -1.50, -1.82], -1, [0.18, 0.23, 0.18, 0.23, 0.20],
              x_inset=0.075, z_lift=0.028, rad=0.042, bend_y=0.04, y_tilt=-0.02)
zc, w, h, p = section_at(MID_SECTIONS, -2.12)
for x in (-0.10, -0.035, 0.035, 0.10):
    base = Vector((x, -2.12, zc + h - 0.025))
    tip = Vector((x * 1.3, -2.22, zc + h + 0.27))
    teeth_m.add(tooth_geom(base, tip, 0.042, bend=(0, 0.03, 0), sides=4, segs=3), 0)
SL_JawMain_Teeth = teeth_m.finish(smooth=False)

# second lower jaw teeth (up)
teeth_l = Accum("SL_JawLower_Teeth", COL_MODEL, [MAT_IVORY], SL_JawLower)
ys_l = [-0.30, -0.62, -0.94, -1.26, -1.58, -1.90, -2.20, -2.44]
add_tooth_row(teeth_l, LOW_SECTIONS, ys_l, 1, [0.26, 0.34, 0.28, 0.36, 0.28, 0.34, 0.38, 0.42],
              x_inset=0.075, z_lift=0.028, rad=0.058, bend_y=0.05, y_tilt=-0.03)
zc, w, h, p = section_at(LOW_SECTIONS, -2.54)
for x in (-0.135, -0.045, 0.045, 0.135):
    base = Vector((x, -2.54, zc + h - 0.03))
    tip = Vector((x * 1.3, -2.66, zc + h + 0.33))
    teeth_l.add(tooth_geom(base, tip, 0.050, bend=(0, 0.04, 0), sides=4, segs=3), 0)
SL_JawLower_Teeth = teeth_l.finish(smooth=False)

# chin blades on the big lower jaw
chin_acc = Accum("SL_ChinBlades", COL_MODEL, [MAT_RED], SL_JawLower)
chin_acc.add(blade_geom([(0, -2.20, -0.10), (0, -1.78, -0.48), (0, -1.12, -0.72)],
                        [0.14, 0.11, 0.012], [0.095, 0.072, 0.012], per=8), 0)
for s in (-1, 1):
    chin_acc.add(blade_geom([(s * 0.34, -1.82, -0.12), (s * 0.50, -1.42, -0.44), (s * 0.62, -0.96, -0.58)],
                            [0.115, 0.085, 0.010], [0.072, 0.055, 0.010], per=7), 0)
SL_ChinBlades = chin_acc.finish(smooth=False)

# mouth lightning (thin arcs inside the dark throat; no glowing blobs)
go = Accum("SL_MouthGlow", COL_MODEL, [MAT_GLOW], SL_Head)
go.add(geom_ico(radius=1.0, subdiv=2, scale=(0.07, 0.22, 0.045), matrix=Matrix.Translation((0, -1.35, -0.22))), 0)
SL_MouthGlow = go.finish()
bolt_acc = Accum("SL_MouthBolts", COL_MODEL, [MAT_BOLT], SL_Head)
rng_b = random.Random(31)
def add_bolt(acc, y0, y1, zc, x0, spread, seg=5, rad=0.02):
    pts = []
    for i in range(seg + 1):
        t = i / seg; y = y0 + (y1 - y0) * t
        j = 0.0 if i in (0, seg) else 1.0
        pts.append(Vector((x0 * (1 - t) + rng_b.uniform(-0.10, 0.10) * j, y,
                           zc + rng_b.uniform(-spread, spread) * j)))
    radii = [rad * (1 - i / seg) + 0.005 for i in range(seg + 1)]
    acc.add(tube_geom(pts, radii, sides=4, cap=True), 0)
for zc_m in (-0.30, -1.10):
    for k in range(2):
        add_bolt(bolt_acc, -1.50, -2.40, zc_m + rng_b.uniform(-0.04, 0.04),
                 rng_b.uniform(-0.10, 0.10), 0.07, 5, 0.011)
SL_MouthBolts = bolt_acc.finish(smooth=True)

# ============================================================
# Wings (huge, glossy red bat wings attached behind the shoulders)
# ============================================================
def build_wing(side):
    tag = 'R' if side > 0 else 'L'
    wing = make_empty(f"SL_Wing_{tag}", COL_MODEL, parent=ROOT,
                      location=(side * 0.82, 0.72, 3.84),
                      rotation=(-0.04, -side * 0.10, -0.16 if side > 0 else -0.28), size=1.0)
    wing.scale = (1.15, 1.15, 1.15)
    sx = float(side)
    def P(x, z, y=0.0): return Vector((x * sx, y, z))

    A = (0.0, -1.25); B = (0.85, 0.95); C = (2.65, 2.45); D = (4.05, 3.00)
    T = [(7.85, 3.20), (8.20, 0.35), (6.55, -2.75), (3.90, -4.05)]
    def bez(p0, p1, p2, n=5):
        out = []
        for k in range(1, n + 1):
            t = k / n; mt = 1 - t
            out.append((mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
                        mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]))
        return out
    def bulge(a, b, f=0.16):
        m = ((a[0] + b[0]) * 0.5, (a[1] + b[1]) * 0.5)
        dx, dz = m[0] - D[0], m[1] - D[1]; L = math.hypot(dx, dz) or 1.0
        return (m[0] + dx / L * f, m[1] + dz / L * f)
    outline = [A, B, C, D, T[0]]
    for i in range(len(T) - 1):
        outline += bez(T[i], bulge(T[i], T[i + 1]), T[i + 1], 5)
    outline += [T[-1], A]
    tris = tessellate_polygon([[Vector((x, z, 0.0)) for (x, z) in outline]])
    def camber(x): return 0.14 + 0.20 * (max(0.0, x) / 8.0) ** 1.5
    mem_verts = [Vector((x * sx, camber(x) + 0.04 * math.sin(z * 0.9), z)) for (x, z) in outline]
    mem = make_obj(f"SL_Wing_{tag}_Membrane", mem_verts, [tuple(t) for t in tris], COL_MODEL, [MAT_WING], parent=wing)
    sol = mem.modifiers.new("Solidify", "SOLIDIFY"); sol.thickness = 0.045; sol.offset = 0.0

    bones = Accum(f"SL_Wing_{tag}_Bones", COL_MODEL, [MAT_RED], wing)
    bones.add(blade_geom([P(A[0], A[1], 0.05), P(B[0], B[1], 0.05), P(C[0], C[1], 0.04), P(D[0], D[1], 0.03)],
                         [0.24, 0.23, 0.19, 0.22], [0.17, 0.16, 0.14, 0.16], per=8, normal0=(0, 0, 1)), 0)
    bones.add(blade_geom([P(C[0] - 0.1, C[1] - 0.05, 0.04), P(C[0] + 0.25, C[1] + 0.62, 0.05),
                          P(C[0] + 0.42, C[1] + 1.15, 0.06)],
                         [0.18, 0.12, 0.012], [0.10, 0.075, 0.010], per=6, normal0=(0, 0, 1)), 0)
    bones.add(geom_ico(radius=1.0, subdiv=1, scale=(0.21, 0.19, 0.21), matrix=Matrix.Translation(P(D[0], D[1], 0.03))), 0)
    bones.add(geom_ico(radius=1.0, subdiv=1, scale=(0.18, 0.17, 0.18), matrix=Matrix.Translation(P(C[0], C[1], 0.04))), 0)
    for i, (tx, tz) in enumerate(T):
        base = P(D[0], D[1], 0.04); tip = P(tx, tz, 0.08)
        mid = base.lerp(tip, 0.48) + Vector((0, 0.15 + i * 0.02, 0.10 if i == 0 else 0.02))
        bones.add(blade_geom([base, mid, tip],
                             [0.17, 0.115, 0.018] if i == 0 else [0.13, 0.09, 0.015],
                             [0.12, 0.085, 0.014] if i == 0 else [0.095, 0.07, 0.012], per=7, normal0=(0, 0, 1)), 0)
    for f in (0.35, 0.68):
        px = D[0] + (T[0][0] - D[0]) * f; pz = D[1] + (T[0][1] - D[1]) * f
        bones.add(tooth_geom(P(px, pz, 0.08), P(px + 0.16, pz + 0.48, 0.14), 0.05, sides=4, segs=2), 0)
    bones.finish(smooth=False)

    claws = Accum(f"SL_Wing_{tag}_Claws", COL_MODEL, [MAT_IVORY], wing)
    claws.add(tube_ctrl([P(D[0], D[1] + 0.12, 0.02), P(D[0] + 0.10, D[1] + 0.62, -0.25),
                         P(D[0] + 0.24, D[1] + 1.12, -0.42)],
                        [0.115, 0.085, 0.004], sides=8, per=8), 0)
    claws.add(tube_ctrl([P(B[0] + 0.14, B[1] + 0.08, 0.0), P(B[0] + 0.38, B[1] + 0.45, -0.28),
                         P(B[0] + 0.56, B[1] + 0.78, -0.42)],
                        [0.095, 0.070, 0.004], sides=8, per=8), 0)
    claws.finish(smooth=True)
    return wing

SL_Wing_R = build_wing(1)
SL_Wing_L = build_wing(-1)

# ============================================================
# Arms (no legs — Slifer is a two-armed serpent dragon)
# ============================================================
def build_arm(side):
    tag = 'R' if side > 0 else 'L'
    acc = Accum(f"SL_Arm_{tag}", COL_MODEL, [MAT_RED], ROOT)
    ctrl = [Vector((side * 0.95, -0.10, 3.50)), Vector((side * 1.85, -0.42, 2.92)),
            Vector((side * 2.45, -1.12, 2.12)), Vector((side * 2.68, -1.72, 1.72))]
    acc.add(tube_ctrl(ctrl, [0.56, 0.50, 0.43, 0.36], sides=10, per=8), 0)
    acc.add(geom_ico(radius=1.0, subdiv=2, scale=(0.60, 0.60, 0.60), matrix=Matrix.Translation(ctrl[0])), 0)
    palm = ctrl[-1] + Vector((side * 0.02, -0.22, -0.06))
    acc.add(geom_ico(radius=1.0, subdiv=2, scale=(0.46, 0.52, 0.40),
                     matrix=Matrix.Translation(palm) @ Matrix.Rotation(-0.35, 4, 'X')), 0)
    # big curved shoulder pauldron blade + secondary shoulder fin + elbow blade
    acc.add(blade_geom([ctrl[0] + Vector((side * 0.02, 0.02, 0.14)), ctrl[0] + Vector((side * 0.42, 0.06, 0.72)),
                        ctrl[0] + Vector((side * 0.62, 0.22, 1.28)), ctrl[0] + Vector((side * 0.58, 0.52, 1.66))],
                       [0.32, 0.32, 0.22, 0.012], [0.15, 0.14, 0.10, 0.010], per=8, normal0=(0, 0, 1)), 0)
    acc.add(blade_geom([ctrl[0] + Vector((side * 0.10, 0.04, 0.05)), ctrl[0] + Vector((side * 0.70, 0.20, 0.30)),
                        ctrl[0] + Vector((side * 1.10, 0.42, 0.42))],
                       [0.22, 0.16, 0.010], [0.11, 0.08, 0.010], per=6, normal0=(0, 0, 1)), 0)
    acc.add(blade_geom([ctrl[1] + Vector((0, 0.05, 0.0)), ctrl[1] + Vector((side * 0.60, 0.24, 0.34)),
                        ctrl[1] + Vector((side * 1.05, 0.46, 0.50))],
                       [0.24, 0.17, 0.010], [0.11, 0.08, 0.010], per=6, normal0=(0, 0, 1)), 0)
    acc.finish(smooth=True)

    claws = Accum(f"SL_ArmClaws_{tag}", COL_MODEL, [MAT_IVORY], ROOT)
    for i in (-1, 0, 1):
        b = palm + Vector((side * i * 0.20, -0.28, -0.14))
        tip = b + Vector((side * i * 0.22, -0.86 - 0.08 * (1 - abs(i)), -1.02))
        mid = b.lerp(tip, 0.5) + Vector((0, -0.22, -0.04))
        claws.add(tube_geom(catmull([b, mid, tip], 6),
                            [0.175 * (1 - k / 12) ** 0.85 + 0.004 for k in range(13)], sides=7, cap=True), 0)
    tb = palm + Vector((-side * 0.34, -0.02, -0.04)); tt = tb + Vector((-side * 0.30, -0.42, -0.55))
    claws.add(tube_geom(catmull([tb, tb.lerp(tt, 0.5) + Vector((0, -0.10, 0.02)), tt], 5),
                        [0.115 * (1 - k / 10) ** 0.85 + 0.004 for k in range(11)], sides=7, cap=True), 0)
    claws.finish(smooth=True)

build_arm(1); build_arm(-1)

# ============================================================
# Stage: storm backdrop, dais, icy rings, sky lightning, embers
# ============================================================
def mat_backdrop():
    mat = bpy.data.materials.new("MAT_Backdrop"); mat.use_nodes = True
    nt = mat.node_tree; nodes = nt.nodes; links = nt.links; nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    em = nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 1.1
    tc = nodes.new("ShaderNodeTexCoord")
    sep = nodes.new("ShaderNodeSeparateXYZ"); links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    mx = nodes.new("ShaderNodeMath"); mx.operation = 'SUBTRACT'; mx.inputs[1].default_value = 0.5
    links.new(sep.outputs["X"], mx.inputs[0])
    my = nodes.new("ShaderNodeMath"); my.operation = 'SUBTRACT'; my.inputs[1].default_value = 0.47
    links.new(sep.outputs["Y"], my.inputs[0])
    mx2 = nodes.new("ShaderNodeMath"); mx2.operation = 'MULTIPLY'
    links.new(mx.outputs[0], mx2.inputs[0]); links.new(mx.outputs[0], mx2.inputs[1])
    my2 = nodes.new("ShaderNodeMath"); my2.operation = 'MULTIPLY'
    links.new(my.outputs[0], my2.inputs[0]); links.new(my.outputs[0], my2.inputs[1])
    add = nodes.new("ShaderNodeMath"); add.operation = 'ADD'
    links.new(mx2.outputs[0], add.inputs[0]); links.new(my2.outputs[0], add.inputs[1])
    root = nodes.new("ShaderNodeMath"); root.operation = 'SQRT'; links.new(add.outputs[0], root.inputs[0])
    mul = nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY'; links.new(root.outputs[0], mul.inputs[0]); mul.inputs[1].default_value = 1.45
    ramp = nodes.new("ShaderNodeValToRGB"); cr = ramp.color_ramp
    cr.elements[0].position = 0.0; cr.elements[0].color = (0.020, 0.050, 0.115, 1)
    cr.elements[1].position = 0.95; cr.elements[1].color = (0.0005, 0.001, 0.003, 1)
    e = cr.elements.new(0.42); e.color = (0.005, 0.014, 0.040, 1)
    links.new(mul.outputs[0], ramp.inputs["Fac"])
    noise = nodes.new("ShaderNodeTexNoise"); noise.inputs["Scale"].default_value = 4.5; noise.inputs["Detail"].default_value = 8.0
    noise.inputs["Roughness"].default_value = 0.65
    links.new(tc.outputs["Generated"], noise.inputs["Vector"])
    nr = nodes.new("ShaderNodeValToRGB")
    nr.color_ramp.elements[0].position = 0.40; nr.color_ramp.elements[0].color = (0.15, 0.15, 0.15, 1)
    nr.color_ramp.elements[1].position = 0.68; nr.color_ramp.elements[1].color = (2.1, 2.1, 2.1, 1)
    links.new(noise.outputs["Fac"], nr.inputs["Fac"])
    mix = nodes.new("ShaderNodeMixRGB"); mix.blend_type = 'MULTIPLY'; mix.inputs["Fac"].default_value = 1.0
    links.new(ramp.outputs["Color"], mix.inputs["Color1"]); links.new(nr.outputs["Color"], mix.inputs["Color2"])
    links.new(mix.outputs["Color"], em.inputs["Color"]); links.new(em.outputs["Emission"], out.inputs["Surface"])
    return mat

def build_stage():
    bd_mesh = bpy.data.meshes.new("BG_mesh"); w, h = 170.0, 96.0
    bd_mesh.from_pydata([(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [], [(0, 1, 2, 3)])
    bd_mesh.update()
    bd = bpy.data.objects.new("BG_Backdrop", bd_mesh); COL_STAGE.objects.link(bd)
    bd.location = (0, 30.0, 3.0); bd_mesh.materials.append(mat_backdrop())
    gm = bpy.data.meshes.new("Ground_mesh"); S = 160.0
    gm.from_pydata([(-S, -S, 0), (S, -S, 0), (S, S, 0), (-S, S, 0)], [], [(0, 1, 2, 3)])
    gm.update(); gm.materials.append(MAT_STONE)
    ground = bpy.data.objects.new("ST_Ground", gm); COL_STAGE.objects.link(ground)
    ground.location = (0, 0, GROUND_Z)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=9.4, depth=0.34, location=(0, 0, GROUND_Z + 0.20))
    dais = bpy.context.object; dais.name = "ST_Dais"
    for c in list(dais.users_collection): c.objects.unlink(dais)
    COL_STAGE.objects.link(dais); dais.data.materials.append(MAT_STONE)
    bev = dais.modifiers.new("Bevel", "BEVEL"); bev.width = 0.12; bev.segments = 3
    for p in dais.data.polygons: p.use_smooth = True
    def add_ring(radius, minor, z, mat):
        bpy.ops.mesh.primitive_torus_add(major_segments=128, minor_segments=8, major_radius=radius, minor_radius=minor, location=(0, 0, z))
        ob = bpy.context.object; ob.name = "ST_Ring"
        for c in list(ob.users_collection): c.objects.unlink(ob)
        COL_STAGE.objects.link(ob); ob.data.materials.append(mat)
        for p in ob.data.polygons: p.use_smooth = True
    add_ring(8.5, 0.05, GROUND_Z + 0.39, MAT_RING)
    add_ring(7.75, 0.022, GROUND_Z + 0.39, MAT_RING)
    # sky lightning bolts behind the dragon
    rng = random.Random(42)
    sky = Accum("FX_SkyLightning", COL_STAGE, [MAT_BOLT_SKY], None)
    def add_sky_bolt(x0, x1, z0, z1, y, segs=8, rad=0.045, branch=True):
        pts = []
        for i in range(segs + 1):
            t = i / segs; j = 0.0 if i in (0, segs) else 1.0
            pts.append(Vector((x0 + (x1 - x0) * t + rng.uniform(-0.75, 0.75) * j,
                               y + rng.uniform(-0.25, 0.25) * j,
                               z0 + (z1 - z0) * t)))
        sky.add(tube_geom(pts, [rad * (1 - 0.75 * i / segs) for i in range(segs + 1)], sides=5, cap=True), 0)
        if branch:
            for _ in range(2):
                idx = rng.randint(2, max(3, segs - 2)); pb = pts[idx].copy()
                d = Vector((rng.choice((-1, 1)) * rng.uniform(0.8, 1.8), rng.uniform(-0.2, 0.2), -rng.uniform(1.2, 2.4)))
                p1 = pb + d * 0.5 + Vector((rng.uniform(-0.2, 0.2), 0, 0)); p2 = pb + d
                sky.add(tube_geom([pb, p1, p2], [rad * 0.55, rad * 0.35, 0.008], sides=4, cap=True), 0)
    add_sky_bolt(-12.5, -9.8, 13.5, 0.8, 26.6, 9, 0.070)
    add_sky_bolt(10.2, 12.8, 13.8, 1.6, 26.8, 9, 0.070)
    add_sky_bolt(-5.8, -4.6, 12.5, 3.4, 26.4, 7, 0.052)
    add_sky_bolt(6.0, 7.2, 12.0, 4.2, 26.7, 7, 0.048)
    sky.finish(smooth=True)
    rng2 = random.Random(7); emb = Accum("FX_Embers", COL_FX, [MAT_EMBER], None)
    cnt = 0
    for i in range(240):
        if cnt >= 55: break
        x = rng2.uniform(-10, 10); y = rng2.uniform(-6, 6); z = rng2.uniform(-3.5, 10.5)
        if abs(x) < 3.0 and -2.5 < y < 2.5 and z < 8.0: continue
        emb.add(geom_ico(radius=rng2.uniform(0.015, 0.038), subdiv=1, matrix=Matrix.Translation((x, y, z))), 0); cnt += 1
    emb.finish()

build_stage()

# ============================================================
# Lights
# ============================================================
def add_area_light(name, location, target, energy, color, size=5.0):
    data = bpy.data.lights.new(name + "_data", type='AREA')
    data.energy = energy; data.color = color; data.size = size
    ob = bpy.data.objects.new(name, data); COL_LIGHTS.objects.link(ob)
    ob.location = location
    ob.rotation_euler = (Vector(target) - Vector(location)).to_track_quat('-Z', 'Y').to_euler()
    return ob

def add_point_light(name, location, energy, color, radius=0.4, parent=None):
    data = bpy.data.lights.new(name + "_data", type='POINT')
    data.energy = energy; data.color = color; data.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, data); COL_LIGHTS.objects.link(ob)
    ob.location = location
    if parent is not None: ob.parent = parent
    return ob

TARGET_C = (0, 0.2, 2.0)
add_area_light("L_KeyWhite", (-10.0, -13.0, 10.5), TARGET_C, 3300, (1.0, 0.93, 0.88), 9.0)
add_area_light("L_RimBlue", (-12.0, 5.5, 9.5), TARGET_C, 3600, (0.14, 0.38, 1.0), 6.5)
add_area_light("L_RimWarm", (9.5, 6.0, 10.5), TARGET_C, 2800, (1.0, 0.24, 0.08), 7.0)
add_area_light("L_Top", (0.0, 2.0, 15.0), TARGET_C, 1500, (0.55, 0.72, 1.0), 8.0)
add_area_light("L_FillWarm", (-7.5, -9.0, 0.0), TARGET_C, 500, (1.0, 0.42, 0.2), 6.0)
add_area_light("L_FillCool", (9.0, -8.5, 1.5), TARGET_C, 380, (0.35, 0.55, 1.0), 6.0)
add_point_light("L_MouthUpper", (0, -1.35, -0.22), 6, (0.2, 0.55, 1.0), 0.22, SL_Head)
add_point_light("L_MouthLower", (0, -1.60, -0.90), 6, (0.2, 0.55, 1.0), 0.24, SL_Head)
add_point_light("L_Gem", (0, -1.20, 1.22), 12, (0.22, 0.6, 1.0), 0.2, SL_Head)

world = bpy.data.worlds.new("SL_World"); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
bg.inputs["Color"].default_value = (0.005, 0.009, 0.022, 1.0)
bg.inputs["Strength"].default_value = 0.35

# ============================================================
# Cameras
# ============================================================
def add_camera(name, loc, target, lens=50.0, dof_dist=None, fstop=8.0):
    cam_data = bpy.data.cameras.new(name + "_data"); cam_data.lens = lens; cam_data.sensor_width = 36.0
    cam = bpy.data.objects.new(name, cam_data); COL_CAM.objects.link(cam)
    cam.location = loc
    cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    if dof_dist is not None:
        cam_data.dof.use_dof = True; cam_data.dof.focus_distance = dof_dist; cam_data.dof.aperture_fstop = fstop
    return cam

CAM_HERO = add_camera("CAM_Hero", (-5.5, -38.0, 6.4), (0.25, 0.0, 2.05), lens=50.0)
CAM_HEAD = add_camera("CAM_Head", (3.2, -18.8, 7.4), (-0.25, -2.3, 5.78), lens=50.0, dof_dist=16.6, fstop=8.0)
CAM_LOW = add_camera("CAM_Low", (6.5, -26.5, 0.2), (0.2, -0.6, 3.5), lens=38.0)
CAM_SIDE = add_camera("CAM_Side", (17.5, -31.0, 8.2), (0.2, 0.2, 2.2), lens=45.0)
scene.camera = CAM_HERO

# ============================================================
# Render settings
# ============================================================
scene.render.engine = 'CYCLES'
scene.render.resolution_x = 1920; scene.render.resolution_y = 1080; scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'; scene.render.image_settings.color_mode = 'RGBA'
scene.render.film_transparent = False
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'; prefs.get_devices()
    for d in prefs.devices: d.use = (d.type == 'OPTIX')
    scene.cycles.device = 'GPU'
except Exception as e:
    print("Cycles GPU warning:", e)
scene.cycles.samples = 96; scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6; scene.cycles.diffuse_bounces = 3; scene.cycles.glossy_bounces = 4
scene.cycles.transmission_bounces = 2; scene.cycles.transparent_max_bounces = 4
scene.cycles.use_adaptive_sampling = True; scene.cycles.adaptive_threshold = 0.02
try:
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception as e:
    print("color mgmt warning:", e)
scene.view_settings.exposure = 0.25

def setup_compositor():
    try:
        scene.use_nodes = True
        nt = scene.node_tree
        if nt is None: return
        for n in list(nt.nodes): nt.nodes.remove(n)
        rl = nt.nodes.new('CompositorNodeRLayers'); comp = nt.nodes.new('CompositorNodeComposite')
        try:
            gl = nt.nodes.new('CompositorNodeGlare')
            try: gl.glare_type = 'FOG_GLOW'
            except Exception: pass
            for attr, val in [('quality', 'HIGH'), ('threshold', 1.1), ('size', 7), ('mix', -0.82)]:
                if hasattr(gl, attr):
                    try: setattr(gl, attr, val)
                    except Exception: pass
            for key, val in [('Threshold', 1.1), ('Strength', 0.55), ('Size', 0.55), ('Saturation', 1.0)]:
                if key in gl.inputs:
                    try: gl.inputs[key].default_value = val
                    except Exception: pass
            nt.links.new(rl.outputs['Image'], gl.inputs['Image'])
            nt.links.new(gl.outputs['Image'], comp.inputs['Image'])
        except Exception as e:
            print("glare warning:", e)
            nt.links.new(rl.outputs['Image'], comp.inputs['Image'])
    except Exception as e:
        print("compositor warning:", e)
setup_compositor()

tot_v = 0; tot_f = 0
for ob in COL_MODEL.all_objects:
    if ob.type == 'MESH':
        tot_v += len(ob.data.vertices); tot_f += len(ob.data.polygons)
print("MODEL_STATS verts", tot_v, "faces", tot_f)
print("Objects:", len(bpy.data.objects), "meshes:", len(bpy.data.meshes))
bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)

try:
    bpy.ops.object.select_all(action='DESELECT')
    for ob in COL_MODEL.all_objects: ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=GLB_PATH, export_format='GLB', use_selection=True,
                              export_apply=True, export_yup=True, export_animations=False,
                              export_cameras=False, export_lights=False)
    print("GLB exported:", GLB_PATH)
except Exception as e:
    print("GLB export warning:", e)
print("BUILD_DONE")