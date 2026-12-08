"""Render a built cell from any camera position (checks of single features: bridges, stadiums, pools).
usage: bpyenv/bin/python tools/photoreal/lookat.py -- WORK CELL_TAG OUT.png CX,CY[,CZ_ABOVE_GROUND] TX,TY[,TZ_ABOVE_GROUND] [LENS] [SAMPLES]
Camera and target are in the cell's real plan coordinates; heights are metres above the ground found under them."""
import bpy, sys, os
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
W, T, OUT = a[0], a[1], a[2]
cam = [float(v) for v in a[3].split(",")]; tgt = [float(v) for v in a[4].split(",")]
LENS = float(a[5]) if len(a) > 5 else 28; SAMP = int(a[6]) if len(a) > 6 else 32
bpy.ops.wm.read_factory_settings(use_empty=True); SC = bpy.context.scene
with bpy.data.libraries.load(W + "/cells/_preview.blend", link=False) as (src, dst):
    dst.worlds = ["sky"]; dst.objects = ["sun"]
SC.world = dst.worlds[0]; SC.collection.objects.link(dst.objects[0])
with bpy.data.libraries.load(W + "/cells/%s.blend" % T, link=True) as (src, d2):
    d2.collections = [n for n in src.collections if n != "rail_tmp"]
kids = {ch.name for c in d2.collections for ch in c.children}
for c in d2.collections:
    if c.name not in kids:
        e = bpy.data.objects.new("place_" + c.name, None); e.instance_type = "COLLECTION"; e.instance_collection = c; SC.collection.objects.link(e)
dg = bpy.context.evaluated_depsgraph_get()
def ground(x, y):
    z = 600.0
    for _ in range(40):
        ok, loc, nor, idx, ob, mx = SC.ray_cast(dg, Vector((x, y, z)), Vector((0, 0, -1)))
        if not ok: return 0.0
        if nor.z > 0.7 and not any(k in ob.name.lower() for k in ("leaves", "needles", "wood", "wire", "pole", "lamp", "car_", "sign")): return loc.z
        z = loc.z - 0.05
    return 0.0
cz = ground(cam[0], cam[1]) + (cam[2] if len(cam) > 2 else 1.7); tz = ground(tgt[0], tgt[1]) + (tgt[2] if len(tgt) > 2 else 1.0)
cd = bpy.data.cameras.new("c"); cd.lens = LENS; cd.clip_end = 20000; co = bpy.data.objects.new("c", cd); SC.collection.objects.link(co); SC.camera = co
co.location = (cam[0], cam[1], cz); co.rotation_euler = (Vector((tgt[0], tgt[1], tz)) - co.location).to_track_quat("-Z", "Y").to_euler()
SC.render.engine = "CYCLES"; SC.cycles.device = "CPU"; SC.cycles.samples = SAMP; SC.cycles.use_denoising = True
SC.render.resolution_x, SC.render.resolution_y = 1280, 720; SC.render.use_simplify = True; SC.cycles.texture_limit_render = "512"
SC.render.filepath = OUT; bpy.ops.render.render(write_still=True)
