"""Judge a photocar model where it will live: parked on a real street of a built map cell (bpy).
Links the cell's collections from WORK/cells, imports the car .glb, parks it at the curb of a street segment (on the
road surface found by ray casting), and renders an eye-level view of it.
usage: bpyenv/bin/python tools/blender/carscene.py -- WORK CELL CAR.glb OUT.png x0,y0,x1,y1 [side=1] [back=0] [cam=dist,angle_deg,height] [samples=64]
  x0,y0,x1,y1: a straight street segment (plan metres); the car parks along it, curb offset 3.1 m to the right (side=-1: left)"""
import bpy, sys, math, os
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
W, CELL, CAR, OUT = a[:4]; x0, y0, x1, y1 = map(float, a[4].split(","))
opt = dict(t.split("=", 1) for t in a[5:] if "=" in t)
side = float(opt.get("side", 1)); dist, ang, ch = map(float, opt.get("cam", "7.5,35,1.55").split(","))
bpy.ops.wm.read_factory_settings(use_empty=True); SC = bpy.context.scene
with bpy.data.libraries.load(W + "/cells/_preview.blend", link=False) as (s_, d_):
    d_.worlds = ["sky"]; d_.objects = ["sun"]
SC.world = d_.worlds[0]; SC.collection.objects.link(d_.objects[0])
with bpy.data.libraries.load(W + "/cells/%s.blend" % CELL, link=True) as (s_, d2):
    d2.collections = [n for n in s_.collections if n != "rail_tmp"]
kids = {ch_.name for c in d2.collections for ch_ in c.children}
for c in d2.collections:
    if c.name not in kids:
        e = bpy.data.objects.new("p" + c.name, None); e.instance_type = "COLLECTION"; e.instance_collection = c; SC.collection.objects.link(e)
dg = bpy.context.evaluated_depsgraph_get()
def ground(x, y):
    z = 600.0
    for _ in range(40):
        ok, loc, nor, i, ob, m = SC.ray_cast(dg, Vector((x, y, z)), Vector((0, 0, -1)))
        if not ok: return 0.0
        if nor.z > 0.85 and ob.name.lower().startswith(("roads", "road_", "underlay", "lot", "curb", "sidewalk", "grass")): return loc.z
        z = loc.z - 0.05
    return 0.0
d = Vector((x1 - x0, y1 - y0, 0)); L = d.length; d.normalize(); rgt = Vector((d.y, -d.x, 0)) * side
t_ = float(opt.get("along", 0.5)); mid = Vector((x0 + (x1 - x0) * t_, y0 + (y1 - y0) * t_, 0)) + rgt * 3.1
mid.z = ground(mid.x, mid.y)
before = set(bpy.data.objects)
if CAR.endswith(".blend"):
    with bpy.data.libraries.load(CAR, link=False) as (s_, d3):
        d3.objects = [n for n in s_.objects if n not in ("cam", "sun")]
    for o in d3.objects:
        if o is not None and o.type not in ("CAMERA", "LIGHT") and o.name != "Plane": SC.collection.objects.link(o)
else:
    bpy.ops.import_scene.gltf(filepath=CAR)
car = [o for o in bpy.data.objects if o not in before and o.type not in ("CAMERA", "LIGHT")]
root = bpy.data.objects.new("car", None); SC.collection.objects.link(root)
for o in car:
    if o.parent is None: o.parent = root
root.location = mid; root.rotation_euler = (0, 0, math.atan2(d.y, d.x) + (math.pi if opt.get("back") == "1" else 0))
# camera: in the street, at an angle off the car's nose
th = math.atan2(d.y, d.x) + math.radians(ang)
cp = mid + Vector((math.cos(th), math.sin(th), 0)) * dist - rgt * 1.2
cp.z = ground(cp.x, cp.y) + ch
cd = bpy.data.cameras.new("cam"); cd.lens = float(opt.get("lens", 35)); co = bpy.data.objects.new("cam", cd); SC.collection.objects.link(co)
co.location = cp; co.rotation_euler = (mid + Vector((0, 0, 0.75)) - cp).to_track_quat("-Z", "Y").to_euler(); SC.camera = co
SC.render.engine = "CYCLES"; SC.cycles.samples = int(opt.get("samples", 64)); SC.cycles.use_denoising = True
SC.render.resolution_x, SC.render.resolution_y = 1280, 720; SC.render.use_simplify = True; SC.cycles.texture_limit_render = "1024"
SC.view_settings.view_transform = "AgX"
SC.render.filepath = OUT; bpy.ops.render.render(write_still=True); print("rendered", OUT)
