"""Round-trip check: import the exported GLB into a clean Blender scene, report stats and render a preview.

Usage:
  blender.exe -b --factory-startup --python verify_dl_glb.py
"""
import bpy
import os
from mathutils import Vector

ROOT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model"
GLB = os.path.join(ROOT, "slifer_dl_model.glb")
OUT = os.path.join(ROOT, "renders", "dl_glb_check.png")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=GLB)
scene = bpy.context.scene

meshes = [o for o in bpy.data.objects if o.type == "MESH"]
arms = [o for o in bpy.data.objects if o.type == "ARMATURE"]
print("GLB_MESH_OBJECTS", len(meshes))
print("GLB_POLYGONS", sum(len(o.data.polygons) for o in meshes))
print("GLB_ARMATURES", [(a.name, len(a.data.bones)) for a in arms])
print("GLB_MATERIALS", sorted(m.name for m in bpy.data.materials if m.users > 0))
print("GLB_IMAGES", [(i.name, tuple(i.size), i.packed_file is not None) for i in bpy.data.images if i.users > 0])
print("GLB_ACTIONS", [a.name for a in bpy.data.actions])

deps = bpy.context.evaluated_depsgraph_get()
mins = Vector((1e9, 1e9, 1e9))
maxs = Vector((-1e9, -1e9, -1e9))
for o in meshes:
    oe = o.evaluated_get(deps)
    me = oe.to_mesh()
    for v in me.vertices:
        w = oe.matrix_world @ v.co
        for k in range(3):
            mins[k] = min(mins[k], w[k])
            maxs[k] = max(maxs[k], w[k])
    oe.to_mesh_clear()
print("GLB_BOUNDS", tuple(round(v, 2) for v in mins), tuple(round(v, 2) for v in maxs))

# quick studio render
center = (mins + maxs) * 0.5
size = maxs - mins
world = bpy.data.worlds.new("W")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.08, 0.09, 0.11, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
scene.world = world

bpy.ops.mesh.primitive_plane_add(size=80, location=(center.x, center.y, mins.z - 0.02))
floor = bpy.context.object
m = bpy.data.materials.new("FLOOR")
m.use_nodes = True
m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.18, 0.19, 0.21, 1)
m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
floor.data.materials.append(m)

def area(name, loc, energy, sz, col=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA")
    d.energy = energy
    d.size = sz
    d.color = col
    o = bpy.data.objects.new(name, d)
    scene.collection.objects.link(o)
    o.location = loc
    d2 = (center - Vector(loc))
    o.rotation_euler = d2.to_track_quat("-Z", "Y").to_euler()

area("K", (center.x - 5, center.y - 7, center.z + 6), 1600, 5)
area("F", (center.x + 7, center.y - 4, center.z + 2), 600, 6, (0.8, 0.85, 1.0))
area("R", (center.x + 3, center.y + 6, center.z + 6), 1400, 4, (0.7, 0.8, 1.0))

cam_data = bpy.data.cameras.new("C")
cam_data.lens = 50
cam = bpy.data.objects.new("C", cam_data)
scene.collection.objects.link(cam)
dist = max(size.z * 1.55, size.x * 0.95) + 2.2
cam.location = Vector((center.x - dist * 0.28, center.y - dist * 0.95, center.z + dist * 0.10))
cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
scene.camera = cam

scene.render.engine = "CYCLES"
scene.cycles.samples = 32
scene.cycles.use_denoising = True
scene.render.resolution_x = 1200
scene.render.resolution_y = 800
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("GLB_CHECK_RENDERED", OUT)