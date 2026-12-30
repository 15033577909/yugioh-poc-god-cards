"""Render animation frames from the baked slifer_cinematic.blend (resume-safe).

Usage:
  blender.exe -b slifer_cinematic.blend --python render_cine.py -- --out <dir> --scale 100 --samples 16 --start 1 --end 360 --step 1
"""
import bpy
import os
import sys
import time

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def arg(flag, default):
    return argv[argv.index(flag) + 1] if flag in argv else default

out_dir = arg("--out", r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model\cinematic\frames")
scale = int(arg("--scale", "100"))
samples = int(arg("--samples", "16"))
start = int(arg("--start", "1"))
end = int(arg("--end", "360"))
step = int(arg("--step", "1"))
prefix = arg("--prefix", "f")
os.makedirs(out_dir, exist_ok=True)

sc = bpy.context.scene
sc.render.resolution_percentage = scale
sc.eevee.taa_render_samples = samples
t0 = time.time()
done = 0
for f in range(start, end + 1, step):
    outpath = os.path.join(out_dir, f"{prefix}{f:04d}.png")
    if os.path.exists(outpath) and os.path.getsize(outpath) > 8000:
        continue
    sc.frame_set(f)
    sc.render.filepath = outpath
    bpy.ops.render.render(write_still=True)
    done += 1
    if done % 10 == 0:
        el = time.time() - t0
        print(f"PROGRESS frame={f} done={done} elapsed={el:.1f}s avg={el/done:.2f}s/frame", flush=True)
print(f"DONE frames={done} total={time.time()-t0:.1f}s", flush=True)