"""Glass City Transit bus, modelled on the real Toledo fleet (owner 2026-12-13: "study actual TARTA bus model").
TARTA runs Gillig Low Floor buses (its newest are 29- and 35-foot Gilligs; every fixed-route bus carries a bike rack)
and its brand colours are navy #1D396A on white. This is a 35-foot Gillig Low Floor-style bus in a parody livery (no
real logos): white body, navy skirt band rising into a sweep at the rear, navy window surround.
Shape notes from the Gillig Low Floor: nearly flat front with a large windshield, a destination sign in a black band
above it, rectangular headlight clusters low on the corners, black bumper; a two-leaf front door AHEAD of the front
axle, a rear door ahead of the rear axle; a flush dark window band with thin black frames; no side windows over the
rear engine bay (louvred engine doors on the back and right rear corner); air-conditioning pod and a raised rear roof
hump over the engine; mirrors on arms; folding bike rack.
Real size: 10.67 m long, 2.59 m wide (102 in), ~3.2 m to the top of the roof pods; front axle 2.3 m behind the nose,
wheelbase 5.82 m (traffic.json "axles": [3.035, 2.755]).
Engine conventions (scripts/traffic.gd _model_mesh): front toward Blender +Y (game -Z), wheels left out, materials by
name: paint, stripe (livery navy, traffic.json "bus_paint2"), glass, trim, chrome, head, tail.
usage: bpyenv/bin/python -I tools/blender/city_bus.py OUT.glb"""
import sys, bpy, bmesh
from mathutils import Vector

OUT = sys.argv[-1] if sys.argv[-1].endswith(".glb") else "assets/models/bus_city.glb"
L, W, H = 10.67, 2.59, 2.95           # body height; pods add ~0.25 on top
hl, hw = L / 2, W / 2
FLOOR = 0.30
AX_F, AX_R = hl - 2.3, hl - 2.3 - 5.82     # Blender y of the axles (+Y is the front)

bpy.ops.wm.read_factory_settings(use_empty=True)
mats = {}
for n, c in [("paint", (0.95, 0.95, 0.93)), ("stripe", (0.11, 0.22, 0.42)), ("glass", (0.02, 0.025, 0.03)), ("trim", (0.035, 0.035, 0.04)),
             ("chrome", (0.6, 0.62, 0.64)), ("head", (1, 1, 0.95)), ("tail", (0.8, 0.05, 0.03))]:
    m = bpy.data.materials.new(n); m.diffuse_color = (*c, 1.0); mats[n] = m

objs = []
def _obj(name, bm, mname):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    me.materials.append(mats[mname]); objs.append(ob); return ob

def box(name, mname, cx, cy, cz, sx, sy, sz, bevel=0.0, segs=3):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co = Vector((cx + v.co.x * sx, cy + v.co.y * sy, cz + v.co.z * sz))
    if bevel > 0: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=segs, affect='EDGES', profile=0.5)
    return _obj(name, bm, mname)

def side_poly(name, mname, sx, pts):
    """a thin panel on one side of the bus from (y, z) outline points: a prism 1 cm thick"""
    bm = bmesh.new()
    x0 = sx * (hw + 0.003); x1 = sx * (hw + 0.013)
    a = [bm.verts.new(Vector((x0, y, z))) for y, z in pts]
    b = [bm.verts.new(Vector((x1, y, z))) for y, z in pts]
    bm.faces.new(a[::-1]); bm.faces.new(b)
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([a[i], a[j], b[j], b[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, mname)

# ---------------------------------------------------------------- body
box("body", "paint", 0, 0, FLOOR + (H - FLOOR) / 2, W, L, H - FLOOR, bevel=0.14, segs=4)
box("ac_pod", "paint", 0, 0.6, H + 0.11, W * 0.78, 3.0, 0.24, bevel=0.1)
box("engine_hump", "paint", 0, -hl + 1.3, H + 0.08, W * 0.9, 2.2, 0.2, bevel=0.08)

# ---------------------------------------------------------------- livery: navy skirt band that sweeps up at the rear
for sx in (-1, 1):
    side_poly("band_%d" % sx, "stripe", sx, [(hl - 0.2, FLOOR + 0.06), (-hl + 2.9, FLOOR + 0.06), (-hl + 2.9, FLOOR + 0.52), (hl - 0.2, FLOOR + 0.52)])
    side_poly("sweep_%d" % sx, "stripe", sx, [(-hl + 2.9, FLOOR + 0.06), (-hl + 0.18, FLOOR + 0.06), (-hl + 0.18, H - 0.22), (-hl + 0.9, H - 0.22), (-hl + 2.9, FLOOR + 0.52)])
box("band_back", "stripe", 0, -hl - 0.004, (FLOOR + 0.06 + H - 0.22) / 2, W - 0.2, 0.01, H - 0.28 - FLOOR)

# ---------------------------------------------------------------- windows (none over the engine bay)
win_lo, win_hi = FLOOR + 1.0, H - 0.28
y_front = hl - 1.4                        # behind the front door
y_rear = -hl + 2.7                        # the engine bay starts here
for sx in (-1, 1):
    x = sx * (hw + 0.006)
    box("winsurround_%d" % sx, "stripe", x, (y_front + y_rear) / 2, (win_lo + win_hi) / 2, 0.01, y_front - y_rear + 0.16, win_hi - win_lo + 0.16)
    box("winband_%d" % sx, "glass", x + sx * 0.003, (y_front + y_rear) / 2, (win_lo + win_hi) / 2, 0.01, y_front - y_rear, win_hi - win_lo)
    n = 5
    for i in range(n + 1):
        y = y_rear + (y_front - y_rear) * i / n
        box("frame_%d_%d" % (sx, i), "trim", x + sx * 0.006, y, (win_lo + win_hi) / 2, 0.01, 0.07, win_hi - win_lo)
    box("sill_%d" % sx, "trim", x + sx * 0.006, (y_front + y_rear) / 2, win_lo + 0.5, 0.01, y_front - y_rear, 0.035)
# driver's window (left, behind the windshield)
box("driver_win", "glass", -(hw + 0.006), hl - 0.78, (win_lo + win_hi) / 2 - 0.05, 0.012, 1.0, win_hi - win_lo + 0.25)

# ---------------------------------------------------------------- doors (right side, +x): front door ahead of the front axle, rear door ahead of the rear axle
for (yc, wd, name) in ((hl - 0.8, 1.05, "front"), (AX_R + 1.5, 1.15, "rear")):
    x = hw + 0.008
    zc = FLOOR + (H - 0.32 - FLOOR) / 2
    box("doorframe_%s" % name, "trim", x, yc, zc, 0.01, wd + 0.1, H - 0.32 - FLOOR)
    box("door_%s" % name, "glass", x + 0.003, yc, zc, 0.01, wd, H - 0.4 - FLOOR)
    box("doorsplit_%s" % name, "trim", x + 0.006, yc, zc, 0.01, 0.06, H - 0.4 - FLOOR)

# ---------------------------------------------------------------- front
yf = hl + 0.006
wz = FLOOR + 1.0 + (H - 0.5 - FLOOR - 1.0) / 2; wh = H - 0.5 - FLOOR - 1.0
box("windshield", "glass", 0, yf, wz, W - 0.12, 0.012, wh)
box("windshield_split", "trim", 0, yf + 0.004, wz, 0.05, 0.01, wh)
box("dest_band", "trim", 0, yf, H - 0.27, W - 0.2, 0.012, 0.42)
box("dest_sign", "head", 0, yf + 0.004, H - 0.27, W - 0.9, 0.01, 0.2)
for sx in (-1, 1):
    box("headcluster_%d" % sx, "trim", sx * (hw - 0.36), yf, FLOOR + 0.66, 0.6, 0.012, 0.3)
    box("head_%d" % sx, "head", sx * (hw - 0.44), yf + 0.004, FLOOR + 0.66, 0.36, 0.01, 0.18)
    box("turn_%d" % sx, "tail", sx * (hw - 0.13), yf + 0.004, FLOOR + 0.66, 0.1, 0.01, 0.18)
box("bumper_f", "trim", 0, hl + 0.07, FLOOR + 0.2, W - 0.04, 0.16, 0.34, bevel=0.05)
box("rack_bar", "chrome", 0, hl + 0.24, FLOOR + 0.42, W * 0.62, 0.05, 0.05)
for sx in (-1, 0, 1):
    box("rack_arm_%d" % sx, "chrome", sx * 0.55, hl + 0.36, FLOOR + 0.3, 0.05, 0.3, 0.04)

# ---------------------------------------------------------------- back: engine door with louvres, tail lamps
yb = -hl - 0.012
box("engine_door", "paint", 0, yb, FLOOR + 0.78, W - 0.5, 0.012, 1.1)
for i in range(7):
    box("louvre_%d" % i, "trim", 0, yb - 0.006, FLOOR + 0.38 + i * 0.13, W - 0.8, 0.01, 0.05)
box("rear_window", "glass", 0, yb, H - 0.62, W - 0.7, 0.012, 0.55)
for sx in (-1, 1):
    box("tail_%d" % sx, "tail", sx * (hw - 0.2), yb - 0.006, FLOOR + 1.45, 0.18, 0.01, 0.5)
    box("tailrev_%d" % sx, "head", sx * (hw - 0.2), yb - 0.006, FLOOR + 1.08, 0.18, 0.01, 0.14)
box("bumper_r", "trim", 0, -hl - 0.07, FLOOR + 0.2, W - 0.04, 0.16, 0.34, bevel=0.05)
for i in range(6):
    box("rad_%d" % i, "trim", hw + 0.016, -hl + 1.3, FLOOR + 0.95 + i * 0.12, 0.01, 1.0, 0.05)

# ---------------------------------------------------------------- mirrors on arms
for sx in (-1, 1):
    box("mirror_arm_%d" % sx, "trim", sx * (hw + 0.18), hl + 0.15, H - 0.55, 0.36, 0.04, 0.04)
    box("mirror_%d" % sx, "trim", sx * (hw + 0.34), hl + 0.2, H - 0.75, 0.08, 0.14, 0.4, bevel=0.02)

# ---------------------------------------------------------------- skirts and wheel arches
for sx in (-1, 1):
    box("skirt_%d" % sx, "trim", sx * (hw + 0.002), 0, FLOOR + 0.04, 0.012, L - 0.4, 0.1)
cutters = []
for ay in (AX_F, AX_R):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.62, radius2=0.62, depth=W + 0.6)
    for v in bm.verts: v.co = Vector((v.co.z, ay + v.co.x, 0.5 + v.co.y))
    me = bpy.data.meshes.new("cut"); bm.to_mesh(me); bm.free()
    cu = bpy.data.objects.new("cut", me); bpy.context.collection.objects.link(cu); cutters.append(cu)
    box("wheelhouse_%.1f" % ay, "trim", 0, ay, 0.7, W - 0.06, 1.3, 0.82)
for ob in list(objs):
    if ob.name.startswith(("body", "band", "sweep", "skirt", "door", "winsurround", "winband", "frame", "sill", "rad")):
        for cu in cutters:
            mod = ob.modifiers.new("arch", "BOOLEAN"); mod.operation = 'DIFFERENCE'; mod.object = cu; mod.solver = 'EXACT'
        bpy.context.view_layer.objects.active = ob
        for mname in [m.name for m in ob.modifiers]: bpy.ops.object.modifier_apply(modifier=mname)
for cu in cutters: bpy.data.objects.remove(cu)

bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.join()
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=False, export_apply=True)
print("wrote", OUT)
