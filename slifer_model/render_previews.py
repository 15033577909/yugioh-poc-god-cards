# -*- coding: utf-8 -*-
"""
Render Slifer preview shots.
Usage:
  blender -b slifer_sky_dragon.blend --python render_previews.py -- --draft hero
  blender -b slifer_sky_dragon.blend --python render_previews.py -- --draft hero head side low
  blender -b slifer_sky_dragon.blend --python render_previews.py -- --final all
"""
import bpy, os, sys, time

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
RENDER_DIR = os.path.join(OUT_DIR, "renders")
os.makedirs(RENDER_DIR, exist_ok=True)

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
draft = "--draft" in argv
final = "--final" in argv
shots = [a for a in argv if not a.startswith("--")]
if not shots or "all" in shots:
    shots = ["hero", "head", "side", "low"]

scene = bpy.context.scene

SHOT_CFG = {
    "hero": ("CAM_Hero", "slifer_hero", 1920, 1080),
    "head": ("CAM_Head", "slifer_head_closeup", 1600, 1200),
    "side": ("CAM_Side", "slifer_side", 1920, 1080),
    "low": ("CAM_Low", "slifer_low_angle", 1920, 1080),
}

if draft:
    scene.cycles.samples = 24
    scene.cycles.use_adaptive_sampling = True
    scale = 0.5
else:
    scene.cycles.samples = 128
    scale = 1.0

for shot in shots:
    cam, stem, rx, ry = SHOT_CFG[shot]
    scene.camera = bpy.data.objects[cam]
    scene.render.resolution_x = int(rx * scale)
    scene.render.resolution_y = int(ry * scale)
    scene.render.resolution_percentage = 100
    suffix = "_draft" if draft else ""
    scene.render.filepath = os.path.join(RENDER_DIR, stem + suffix + ".png")
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    print(f"RENDERED {shot} -> {scene.render.filepath} in {time.time() - t0:.1f}s", flush=True)
print("RENDER_ALL_DONE")