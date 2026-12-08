"""Eye-level street check of built cells (bpy; owner, 2026-12-05: street-level polish).
Links a built cell and its neighbours from WORK/cells/, stands a camera 1.7 m above the real road surface at several
spread-out points on the centre cell's streets (from its area.json), looks along the street and renders each view.
usage: bpyenv/bin/python tools/photoreal/streetcheck.py -- WORK CENTRE_TAG OUT_PREFIX [N_VIEWS] [SAMPLES] [CLASSES] [RING]
  RING 0 (default) links only the centre cell (a dense 3x3 block does not fit in 8 GB), 1 adds the 4 side neighbours
  CENTRE_TAG e.g. r09_c+02 (main map cells only); OUT_PREFIX e.g. /home/claude/sc/r09_c+02 -> ..._1.png ...
  CLASSES: comma list of OSM highway classes to stand on (default residential,tertiary,secondary,primary,unclassified)"""
import bpy, sys, os, json, math, re
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
W, T, OUTP = a[0], a[1], a[2]
N = int(a[3]) if len(a) > 3 else 6; SAMP = int(a[4]) if len(a) > 4 else 32
CLS = (a[5] if len(a) > 5 else "residential,tertiary,secondary,primary,unclassified,living_street").split(",")
m = re.match(r"r(\d+)_c([+-]\d+)$", T); R, C = int(m.group(1)), int(m.group(2))
bpy.ops.wm.read_factory_settings(use_empty=True); SC = bpy.context.scene
with bpy.data.libraries.load(W + "/cells/_preview.blend", link=False) as (src, dst):
    dst.worlds = ["sky"]; dst.objects = ["sun"]
SC.world = dst.worlds[0]; SC.collection.objects.link(dst.objects[0])
NB = [(0, 0)] + ([(-1, 0), (1, 0), (0, -1), (0, 1)] if len(a) > 6 and a[6] == "1" else [])
for dr, dc in NB:
        t = "r%02d_c%+03d" % (R + dr, C + dc); f = W + "/cells/%s.blend" % t
        if not os.path.exists(f): continue
        with bpy.data.libraries.load(f, link=True) as (src, d2):
            d2.collections = [n for n in src.collections if n != "rail_tmp"]
        kids = {ch.name for c in d2.collections for ch in c.children}
        for c in d2.collections:
            if c.name not in kids:
                e = bpy.data.objects.new("place_%s_%s" % (t, c.name), None); e.instance_type = "COLLECTION"; e.instance_collection = c
                SC.collection.objects.link(e)
AREA = json.load(open(W + "/rows/%s/area.json" % T)); x0, y0, x1, y1 = AREA["bbox"]
# candidate spots: points along drivable streets, well inside the cell, then spread out (farthest-point sampling)
cand = []
for rd in AREA["roads"]:
    if rd["tags"].get("highway") not in CLS or (rd["tags"].get("bridge") or rd["tags"].get("tunnel") or rd["tags"].get("layer")): continue
    p = rd["pts"]
    for i in range(len(p) - 1):
        (ax, ay), (bx, by) = p[i], p[i + 1]; L = math.hypot(bx - ax, by - ay)
        if L < 25: continue
        mx, my = (ax + bx) / 2, (ay + by) / 2
        if x0 + 60 < mx < x1 - 60 and y0 + 60 < my < y1 - 60: cand.append((mx, my, (bx - ax) / L, (by - ay) / L, rd["tags"].get("name", "")))
pick = []
if cand:
    pick.append(cand[len(cand) // 2])
    while len(pick) < min(N, len(cand)):
        pick.append(max(cand, key=lambda q: min(math.hypot(q[0] - s[0], q[1] - s[1]) for s in pick)))
dg = bpy.context.evaluated_depsgraph_get()
def ground(x, y):        # the highest road / ground surface under (x, y), skipping trees, poles and wires
    global _ON_ROAD; _ON_ROAD = False; z = 600.0
    for _ in range(40):
        ok, loc, nor, idx, ob, mx = SC.ray_cast(dg, Vector((x, y, z)), Vector((0, 0, -1)))
        if not ok: return None
        if nor.z > 0.85 and not any(k in ob.name.lower() for k in ("leaves", "needles", "wood", "wire", "pole", "lamp", "car", "sign")):
            _ON_ROAD = ob.name.lower().startswith(("roads", "road_paint", "road_bits", "underlay_road")); return loc.z
        z = loc.z - 0.05
    return None
cd = bpy.data.cameras.new("c"); cd.lens = 24; cd.clip_end = 20000
co = bpy.data.objects.new("c", cd); SC.collection.objects.link(co); SC.camera = co
SC.render.engine = "CYCLES"; SC.cycles.device = "CPU"; SC.cycles.samples = SAMP; SC.cycles.use_denoising = True
SC.render.resolution_x, SC.render.resolution_y = 1280, 720; SC.render.use_simplify = True; SC.cycles.texture_limit_render = "512"
os.makedirs(os.path.dirname(OUTP) or ".", exist_ok=True); log = []
for k, (x, y, dx, dy, nm) in enumerate(pick, 1):
    # stand in the right-hand lane (a driver's eye line), only where the ray finds the road itself
    sx, sy = x + dy * 1.8, y - dx * 1.8
    z = ground(sx, sy)
    if z is None or not _ON_ROAD: continue
    co.location = (sx, sy, z + 1.7)
    tgt = Vector((sx + dx * 60, sy + dy * 60, z + 1.4))
    co.rotation_euler = (tgt - co.location).to_track_quat("-Z", "Y").to_euler()
    SC.render.filepath = "%s_%d.png" % (OUTP, k); bpy.ops.render.render(write_still=True)
    log.append({"view": k, "x": round(sx), "y": round(sy), "street": nm, "file": SC.render.filepath}); print("view", log[-1])
    json.dump(log, open(OUTP + "_views.json", "w"), indent=1)   # as it goes: a long render may be stopped
json.dump(log, open(OUTP + "_views.json", "w"), indent=1)
