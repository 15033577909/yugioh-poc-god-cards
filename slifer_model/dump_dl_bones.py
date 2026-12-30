"""Dump the Duel Links Slifer armature bone hierarchy and rest positions."""
import bpy

DAE = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model\sources\duel_links\Slifer the Executive Producer\MMD_004999.dae"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.collada_import(filepath=DAE)

arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
print("=== BONES ===")
for b in arm.data.bones:
    h = b.head_local
    t = b.tail_local
    print(f"{b.name:28s} parent={b.parent.name if b.parent else '-':24s} head=({h.x:6.3f},{h.y:6.3f},{h.z:6.3f}) tail=({t.x:6.3f},{t.y:6.3f},{t.z:6.3f}) len={b.length:.3f}")