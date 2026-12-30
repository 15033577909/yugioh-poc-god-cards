"""Probe how additive rest-space rotations affect the saved hero pose (for calibrating animation deltas)."""
import bpy, os, sys, math
from mathutils import Matrix, Vector

OUT = os.path.join(os.environ["TEMP"], "slifer_dl", "probe")
os.makedirs(OUT, exist_ok=True)
AX = {"X": (1, 0, 0), "Y": (0, 1, 0), "Z": (0, 0, 1)}

arm = bpy.data.objects["Slifer_Rig"]
base = {pb.name: pb.rotation_quaternion.copy() for pb in arm.pose.bones}


def reset():
    for pb in arm.pose.bones:
        pb.rotation_quaternion = base[pb.name].copy()


def add(bone, rots, scale=None):
    pb = arm.pose.bones[bone]
    rest = pb.bone.matrix_local.to_3x3()
    R = Matrix.Identity(3)
    for axis, deg in rots:
        R = Matrix.Rotation(math.radians(deg), 3, Vector(AX[axis])) @ R
    add_l = (rest.inverted() @ R @ rest).to_quaternion()
    pb.rotation_quaternion = add_l @ base[bone]
    if scale is not None:
        pb.scale = tuple(s * scale for s in pb.scale)


TESTS = {
    "wing_fold": lambda: [
        add("leftWing", [("Z", 62), ("Y", -18)]), add("rightWing", [("Z", -62), ("Y", 18)]),
        add("leftWing2", [("Z", 26), ("Y", -8)]), add("rightWing2", [("Z", -26), ("Y", 8)]),
        add("leftWing3", [("Z", 14)]), add("rightWing3", [("Z", -14)]),
        add("leftWingPinky", [("Z", -18)]), add("rightWingPinky", [("Z", 18)]),
        add("leftWingPinky01", [("Z", -10)]), add("rightWingPinky01", [("Z", 10)]),
        add("leftWingIndex", [("Z", 12)]), add("rightWingIndex", [("Z", -12)]),
    ],
    "wing_half": lambda: [
        add("leftWing", [("Z", 32), ("Y", -8)]), add("rightWing", [("Z", -32), ("Y", 8)]),
        add("leftWing2", [("Z", 14), ("Y", -4)]), add("rightWing2", [("Z", -14), ("Y", 4)]),
        add("leftWing3", [("Z", 8)]), add("rightWing3", [("Z", -8)]),
    ],
    "jaw_closed": lambda: [add("downChin", [("X", -32)]), add("upperChin", [("X", 10)])],
    "arms_fold": lambda: [
        add("leftUpperArm", [("Y", 44), ("X", 22)]), add("rightUpperArm", [("Y", -44), ("X", 22)]),
        add("leftForeArm", [("Y", 40), ("X", 45)]), add("rightForeArm", [("Y", -40), ("X", 45)]),
    ],
    "head_up": lambda: [add(b, [("X", -7)]) for b in ("neck", "neck01", "neck02", "neck03", "neck04")] + [add("head", [("X", -6)])],
    "head_down": lambda: [add(b, [("X", 7)]) for b in ("neck", "neck01", "neck02", "neck03", "neck04")] + [add("head", [("X", 6)])],
    "roar_max": lambda: [add("downChin", [("X", 12)]), add("upperChin", [("X", -5)])],
}

sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.eevee.taa_render_samples = 8
sc.render.resolution_x = 1280
sc.render.resolution_y = 720
sc.camera = bpy.data.objects["CAM_STUDIO"]
which = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else list(TESTS)
for name in which:
    reset()
    TESTS[name]()
    bpy.context.view_layer.update()
    sc.render.filepath = os.path.join(OUT, f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print("PROBE", name, sc.render.filepath)