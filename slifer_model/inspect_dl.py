"""Inspect the official Duel Links Slifer model (FBX) inside Blender."""
import bpy
import os
import sys

SRC = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model\sources\duel_links\Slifer the Executive Producer\MMD_004999.dae"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.collada_import(filepath=SRC)

print("=== OBJECTS ===")
for o in bpy.context.scene.objects:
    extra = ""
    if o.type == "MESH":
        me = o.data
        extra = f" verts={len(me.vertices)} polys={len(me.polygons)} mats={[m.name if m else None for m in me.materials]} uvs={[u.name for u in me.uv_layers]} vgroups={len(o.vertex_groups)}"
    elif o.type == "ARMATURE":
        extra = f" bones={len(o.data.bones)}"
    print(f"{o.type:9s} {o.name!r} parent={o.parent.name if o.parent else None} loc={tuple(round(v,3) for v in o.location)} rot={tuple(round(v,3) for v in o.rotation_euler)} scale={tuple(round(v,3) for v in o.scale)} dims={tuple(round(v,3) for v in o.dimensions)}{extra}")

print("=== ACTIONS ===")
for a in bpy.data.actions:
    print(a.name, a.frame_range[:])

print("=== MATERIALS ===")
for m in bpy.data.materials:
    print("MAT", m.name, "use_nodes", m.use_nodes)
    if m.use_nodes:
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE":
                print("   IMG", n.image.filepath if n.image else None, "->", [l.to_socket.name for l in n.outputs[0].links])

print("=== IMAGES ===")
for img in bpy.data.images:
    print(img.name, img.filepath, tuple(img.size))

print("=== WORLD BBOX ===")
import mathutils
mins = [1e9, 1e9, 1e9]
maxs = [-1e9, -1e9, -1e9]
for o in bpy.context.scene.objects:
    if o.type == "MESH":
        for c in o.bound_box:
            w = o.matrix_world @ mathutils.Vector(c)
            for i in range(3):
                mins[i] = min(mins[i], w[i]); maxs[i] = max(maxs[i], w[i])
print("min", [round(v, 3) for v in mins], "max", [round(v, 3) for v in maxs])
print("size", [round(maxs[i] - mins[i], 3) for i in range(3)])