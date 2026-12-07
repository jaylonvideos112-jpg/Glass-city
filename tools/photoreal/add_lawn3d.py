"""Add the render-time lawn blades (lawn3d.py) to cells that are already built, without rebuilding them (bpy).
Opens each cell, puts the lawn_blades Geometry Nodes modifier on its "grass" object with the cell's own map offset
(scene gc_offset), and saves in place. Cells that already have it are skipped. New builds get it from build_downtown.
usage: bpyenv/bin/python tools/photoreal/add_lawn3d.py -- WORK/cells/*.blend"""
import bpy, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
OPT = {}
src = open(os.path.join(HERE, "lawn3d.py")).read().split('if "grass" in bpy.data.objects')[0]   # the functions only
files = [a for a in sys.argv[sys.argv.index("--") + 1:] if a.endswith(".blend") and not os.path.basename(a).startswith("_")]
n = 0
for f in files:
    bpy.ops.wm.open_mainfile(filepath=f)
    g = bpy.data.objects.get("grass")
    if g is None or g.library is not None or "lawn_blades" in g.modifiers: continue
    exec(src)
    off = tuple(bpy.context.scene.get("gc_offset", (0.0, 0.0)))[:2]
    add_lawn_blades(g, off)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=f, compress=True)
    n += 1; print("lawn3d", os.path.basename(f), off, flush=True)
print("done", n)
