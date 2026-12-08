"""Raised view over the densest cluster of parked fleet cars in a built cell (checks the fleet swap).
usage: bpyenv/bin/python tools/photoreal/lotview.py -- WORK CELL_TAG OUT.png"""
import bpy, sys, math
from mathutils import Vector
W, T, OUT = sys.argv[sys.argv.index("--") + 1:][:3]
# where are the cars? (in the cell file itself)
bpy.ops.wm.open_mainfile(filepath=W + "/cells/%s.blend" % T)
pts = [o.matrix_world.translation.copy() for o in bpy.data.objects if o.instance_collection and o.instance_collection.name.startswith("src_fleet_")]
import collections
g = collections.Counter((int(p.x // 40), int(p.y // 40)) for p in pts); (gx, gy), n = g.most_common(1)[0]
c = [p for p in pts if int(p.x // 40) == gx and int(p.y // 40) == gy]; cx = sum(p.x for p in c) / len(c); cy = sum(p.y for p in c) / len(c); cz = sum(p.z for p in c) / len(c)
print("cluster", n, cx, cy, cz)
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
cd = bpy.data.cameras.new("c"); cd.lens = 35; co = bpy.data.objects.new("c", cd); SC.collection.objects.link(co); SC.camera = co
co.location = (cx - 30, cy - 30, cz + 22); co.rotation_euler = (Vector((cx, cy, cz)) - co.location).to_track_quat("-Z", "Y").to_euler()
SC.render.engine = "CYCLES"; SC.cycles.device = "CPU"; SC.cycles.samples = 24; SC.cycles.use_denoising = True
SC.render.resolution_x, SC.render.resolution_y = 1280, 720; SC.render.use_simplify = True; SC.cycles.texture_limit_render = "512"
SC.render.filepath = OUT; bpy.ops.render.render(write_still=True)
