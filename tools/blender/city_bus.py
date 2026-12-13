"""Glass City Transit bus (2026-12-12, owner: "keep working to make the game look good"; the opening bus was a plain
yellow box). A 40-foot low-floor city bus in the engine's vehicle conventions (scripts/traffic.gd _model_mesh):
real size 12.2 m long, 2.6 m wide, 3.2 m tall, front toward Blender +Y (game -Z), wheels left out (the game adds them
at the axles), materials by name: paint (body, the livery's main colour), stripe (livery band, traffic.json
"bus_paint2"), glass, trim (black: bumpers, skirts, wheel wells, window frames), chrome, head, tail.
usage: bpyenv/bin/python -I tools/blender/city_bus.py OUT.glb"""
import sys, bpy, bmesh
from mathutils import Vector

OUT = sys.argv[-1] if sys.argv[-1].endswith(".glb") else "assets/models/bus_city.glb"
L, W, H = 12.2, 2.6, 3.2
hl, hw = L / 2, W / 2
FLOOR = 0.32                       # body skirt above the road

bpy.ops.wm.read_factory_settings(use_empty=True)
mats = {}
def mat(name, col):
    m = bpy.data.materials.new(name); m.diffuse_color = (*col, 1.0); mats[name] = m; return m
for n, c in [("paint", (0.92, 0.92, 0.9)), ("stripe", (0.1, 0.3, 0.7)), ("glass", (0.02, 0.03, 0.04)), ("trim", (0.04, 0.04, 0.045)),
             ("chrome", (0.6, 0.62, 0.64)), ("head", (1, 1, 0.95)), ("tail", (0.8, 0.05, 0.03))]:
    mat(n, c)

objs = []
def box(name, mname, cx, cy, cz, sx, sy, sz, bevel=0.0, segs=3):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((cx + v.co.x * sx, cy + v.co.y * sy, cz + v.co.z * sz))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=segs, affect='EDGES', profile=0.5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    me.materials.append(mats[mname]); objs.append(ob); return ob

def arch(name, x, y, z, r):
    """a thin dark disc on the body side, centred on the axle: reads as the wheel arch"""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=28, radius1=r, radius2=r, depth=0.014)
    for v in bm.verts:
        v.co = Vector((x + v.co.z, y + v.co.x, z + v.co.y))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(ob)
    me.materials.append(mats["trim"]); objs.append(ob); return ob

# body shell: rounded box
box("body", "paint", 0, 0, FLOOR + (H - FLOOR) / 2, W, L, H - FLOOR, bevel=0.16, segs=4)
# roof pod (air conditioning) and a low roof fairing
box("ac", "paint", 0, -hl * 0.35, H + 0.14, W * 0.72, 2.4, 0.28, bevel=0.1)
box("fairing", "paint", 0, hl * 0.55, H + 0.06, W * 0.6, 3.2, 0.12, bevel=0.05)
# livery band along the lower sides and across the back
for sx in (-1, 1):
    box("stripe_%d" % sx, "stripe", sx * (hw + 0.004), 0.3, FLOOR + 0.62, 0.01, L - 1.2, 0.34)
    box("stripe2_%d" % sx, "stripe", sx * (hw + 0.004), -0.6, FLOOR + 0.92, 0.01, L - 3.4, 0.08)
box("stripe_back", "stripe", 0, -(hl + 0.004), FLOOR + 0.62, W - 0.4, 0.01, 0.34)
# side windows: one long dark band with black frames (pillars), and the door glass on the right side (+x)
win_lo, win_hi = FLOOR + 1.12, H - 0.32
for sx in (-1, 1):
    x = sx * (hw + 0.006)
    box("winband_%d" % sx, "glass", x, -0.3, (win_lo + win_hi) / 2, 0.012, L - 2.6, win_hi - win_lo)
    n = 7
    y0, y1 = -hl + 1.0, hl - 1.6
    for i in range(n + 1):
        y = y0 + (y1 - y0) * i / n
        box("pillar_%d_%d" % (sx, i), "trim", x + sx * 0.004, y, (win_lo + win_hi) / 2, 0.014, 0.09, win_hi - win_lo + 0.04)
# doors (right side): front door behind the windshield and a centre door
for (yc, wd) in ((hl - 1.05, 1.15), (-0.4, 1.2)):
    x = hw + 0.012
    box("door_%.1f" % yc, "glass", x, yc, FLOOR + (H - 0.35 - FLOOR) / 2 + 0.05, 0.014, wd, H - 0.45 - FLOOR)
    box("doorframe_%.1f" % yc, "trim", x + 0.004, yc, FLOOR + (H - 0.35 - FLOOR) / 2 + 0.05, 0.012, 0.05, H - 0.45 - FLOOR)
# windshield: big raked glass with a destination sign above it
box("windshield", "glass", 0, hl + 0.006, FLOOR + 1.05 + (H - 0.55 - FLOOR - 1.05) / 2, W - 0.22, 0.014, H - 0.55 - FLOOR - 1.05)
box("dest_sign", "head", 0, hl + 0.01, H - 0.3, W - 0.6, 0.012, 0.26)
box("dest_frame", "trim", 0, hl + 0.006, H - 0.3, W - 0.45, 0.012, 0.36)
box("rear_window", "glass", 0, -(hl + 0.006), H - 0.75, W - 0.5, 0.012, 0.75)
# bumpers, skirts and wheel wells
box("bumper_f", "trim", 0, hl + 0.06, FLOOR + 0.22, W - 0.05, 0.16, 0.36, bevel=0.05)
box("bumper_r", "trim", 0, -(hl + 0.06), FLOOR + 0.22, W - 0.05, 0.16, 0.36, bevel=0.05)
AXLE = 0.27 * L                   # traffic.json "axle": 0.27
for sx in (-1, 1):
    box("skirt_%d" % sx, "trim", sx * (hw + 0.002), 0, FLOOR + 0.08, 0.012, L - 0.6, 0.16)
    for ay in (AXLE, -AXLE):
        pass
# wheel arches: cut round openings out of the body (and its skirt / stripes) over each axle, with a dark wheel house
# inside so you see the wheel against shadow, not through the bus
cutters = []
for ay in (AXLE, -AXLE):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.64, radius2=0.64, depth=W + 0.4)
    for v in bm.verts:
        v.co = Vector((v.co.z, ay + v.co.x, 0.5 + v.co.y))
    me = bpy.data.meshes.new("cut"); bm.to_mesh(me); bm.free()
    cu = bpy.data.objects.new("cut", me); bpy.context.collection.objects.link(cu); cutters.append(cu)
    box("wheelhouse_%.1f" % ay, "trim", 0, ay, 0.72, W - 0.06, 1.34, 0.86)
for ob in list(objs):
    if ob.name.startswith(("body", "skirt", "stripe", "pillar", "winband", "door", "wheelhouse")):
        if ob.name.startswith("wheelhouse"): continue
        for cu in cutters:
            mod = ob.modifiers.new("arch", "BOOLEAN"); mod.operation = 'DIFFERENCE'; mod.object = cu; mod.solver = 'EXACT'
        bpy.context.view_layer.objects.active = ob
        for mname in [m.name for m in ob.modifiers]: bpy.ops.object.modifier_apply(modifier=mname)
for cu in cutters: bpy.data.objects.remove(cu)

# lights
for sx in (-1, 1):
    box("head_%d" % sx, "head", sx * (hw - 0.32), hl + 0.012, FLOOR + 0.62, 0.42, 0.012, 0.16)
    box("tail_%d" % sx, "tail", sx * (hw - 0.28), -(hl + 0.012), FLOOR + 0.95, 0.22, 0.012, 0.42)
box("mirror_l", "trim", -(hw + 0.25), hl - 0.2, H - 0.9, 0.08, 0.12, 0.42)
box("mirror_r", "trim", hw + 0.25, hl - 0.2, H - 0.9, 0.08, 0.12, 0.42)
box("bike_rack", "chrome", 0, hl + 0.2, FLOOR + 0.55, W * 0.6, 0.06, 0.4)

bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.join()
bpy.ops.export_scene.gltf(filepath=OUT, export_format='GLB', use_selection=False, export_apply=True)
print("wrote", OUT)
