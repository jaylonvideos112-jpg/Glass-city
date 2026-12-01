"""Blender (bpy) per-model vehicles for GLASS CITY's Toledo fleet (source_data/toledo_fleet.json).

Unlike tools/blender/cars.py (one generic body per type), every model here gets its own build function, with its
own proportions, grille, headlights, taillights, bumpers and trim, so that a 2007-13 full-size pickup reads as that
truck at a glance. All names and badges are parody: no real logos (the badge is an original oval plate).

Construction: bevelled solids (bmesh hulls and boxes) for the panels, wheel arches cut with booleans plus a raised
painted flare, glass as thin panels just proud of the greenhouse, lights and grille as separate parts.
Materials follow the contract with scripts/traffic.gd: paint, glass, chrome, trim, head, tail.
Axes: Blender +Y = front (= Godot -Z), +Z up, origin on the ground under the body centre. Axles at +-0.32 L
(where traffic.gd puts its wheels). Wheels are added only for the preview render, not exported.

usage: bpyenv/bin/python tools/blender/fleet_cars.py OUTDIR MODEL [preview=PNG] [paint=#rrggbb]
models: corvane_stockman (Corvane Stockman 1500 crew cab, 2007-13 style; fleet rank 1)
The Corvane badge is an original flat hexagon plate."""
import sys, math, bpy, bmesh
from mathutils import Vector

ARGS = [a for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else sys.argv[1:]
OUT, MODEL = ARGS[0], ARGS[1]
OPT = dict(a.split("=", 1) for a in ARGS[2:] if "=" in a)


def hexc(s):
    s = s.lstrip("#"); c = [int(s[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def mat(name, col, metal=0.0, rough=0.5, emit=None, es=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = es
    return m


M = {}
PARTS = []          # exported
PREVIEW_ONLY = []   # wheels, ground
REF = [0.0, 0.0, 1.2]   # cab centre, set by each model (panels push away from it)


def link(me, name, kind):
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    if kind: o.data.materials.append(M[kind])
    return o


def bevel(o, w, seg=3, angle=50):
    bpy.context.view_layer.objects.active = o
    b = o.modifiers.new("b", "BEVEL"); b.width = w; b.segments = seg; b.limit_method = "ANGLE"
    b.angle_limit = math.radians(angle); b.harden_normals = False
    bpy.ops.object.modifier_apply(modifier="b")


def hull(name, pts, kind, bev=0.0, seg=3, keep=True):
    """Convex solid through the given points."""
    bm = bmesh.new()
    for p in pts: bm.verts.new(p)
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    # drop the loose verts the hull leaves inside
    for v in [v for v in bm.verts if not v.link_faces]: bm.verts.remove(v)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(me, name, kind)
    if bev > 0: bevel(o, bev, seg)
    if keep: PARTS.append(o)
    return o


def box(name, x0, x1, y0, y1, z0, z1, kind, bev=0.0, seg=3, keep=True):
    return hull(name, [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], kind, bev, seg, keep)


def mirror_x(pts): return [(-x, y, z) for x, y, z in pts]


def cyl(name, r, depth, loc, rot, kind, verts=20, bev=0.0, keep=True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object; o.name = name
    o.data.materials.append(M[kind])
    if bev > 0: bevel(o, bev, 2, 40)
    if keep: PARTS.append(o)
    return o


def cut(o, cutter):
    bpy.context.view_layer.objects.active = o
    m = o.modifiers.new("cut", "BOOLEAN"); m.object = cutter; m.operation = "DIFFERENCE"; m.solver = "EXACT"
    bpy.ops.object.modifier_apply(modifier="cut")


def arch_cutters(axles, r, zc, W):
    cs = []
    for y in axles:
        for sx in (-1, 1):
            bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=0.62, location=(sx * W * 0.5, y, zc),
                                                rotation=(0, math.pi / 2, 0))
            cs.append(bpy.context.active_object)
    return cs


def liner_faces(o, axles, r, zc, W):
    """Faces left by the arch cylinders (the inside of the wheel well) become dark trim."""
    if "trim" not in [m.name for m in o.data.materials]: o.data.materials.append(M["trim"])
    ti = [m.name for m in o.data.materials].index("trim")
    for f in o.data.polygons:
        c = f.center
        for y in axles:
            d = math.hypot(c.y - y, c.z - zc)
            if abs(d - r) < 0.012 and abs(c.x) < W * 0.5 + 0.01 and abs(f.normal.x) < 0.5:
                f.material_index = ti


def arch_flare(name, y, zc, r_in, r_out, x_in, x_out, a0=-12, a1=192, steps=40, square=0.0):
    """Raised painted lip around a wheel arch, seen from the side: a band from r_in to r_out, standing out from
    x_in to x_out. square>0 flattens the top of the arc toward the boxy flares of the era's trucks."""
    bm = bmesh.new(); rings = []
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        ca, sa = math.cos(a), math.sin(a)
        def P(rr, xx):
            dy, dz = rr * ca, rr * sa
            if square > 0 and dz > 0:   # pull the crown flatter and the shoulders out
                dz = dz * (1 - square * 0.15) + square * 0.15 * rr * (1 if dz > rr * 0.6 else dz / (rr * 0.6))
            return bm.verts.new((xx, y + dy, zc + dz))
        rings.append([P(r_in, x_in), P(r_out, x_in), P(r_out, x_out * 0.6 + x_in * 0.4), P(r_in + 0.012, x_out)])
    for a, b in zip(rings, rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(me, name, "paint"); PARTS.append(o)
    return o


def panel(name, quad, kind, off=0.004, keep=True):
    """A thin flat plate on the quad (4 points, outward winding), pushed `off` along its normal."""
    a, b, c, d = [Vector(p) for p in quad]
    n = (b - a).cross(d - a).normalized()
    ctr = (a + b + c + d) / 4
    if n.dot(ctr - Vector(REF)) < 0: n = -n          # always push away from the cab's centre
    pts = [p + n * off for p in (a, b, c, d)] + [p + n * (off - 0.006) for p in (a, b, c, d)]
    return hull(name, [tuple(p) for p in pts], kind, 0.0, keep=keep)


def lerp(a, b, t): return a + (b - a) * t


# ------------------------------------------------------------------------------------------------------------------
# Shared toolkit for lofted (curved) bodies: tools/blender/cars.py does the body; these put model-specific lamps,
# grilles and trim on it as patches that follow the curved surface.
sys.path.insert(0, __import__("os").path.dirname(__file__))
import cars as CB
from mathutils.bvhtree import BVHTree
import numpy as np

BV = {"bvh": None}


def rrect(u0, v0, u1, v1, r, seg=4):
    """Rounded rectangle outline (counter-clockwise) in the patch's (u, v) plane."""
    r = min(r, abs(u1 - u0) / 2 - 1e-4, abs(v1 - v0) / 2 - 1e-4)
    pts = []
    for cx, cy, a0 in ((u1 - r, v0 + r, -90), (u1 - r, v1 - r, 0), (u0 + r, v1 - r, 90), (u0 + r, v0 + r, 180)):
        for i in range(seg + 1):
            a = math.radians(a0 + 90 * i / seg)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def poly_round(pts, r=0.02, seg=3):
    """Round every corner of a polygon outline by r."""
    out = []
    n = len(pts)
    for i in range(n):
        p0, p1, p2 = Vector((*pts[i - 1], 0)), Vector((*pts[i], 0)), Vector((*pts[(i + 1) % n], 0))
        a, b = (p0 - p1), (p2 - p1)
        rr = min(r, a.length * 0.45, b.length * 0.45)
        if rr < 1e-4:
            out.append(pts[i]); continue
        s0, s1 = p1 + a.normalized() * rr, p1 + b.normalized() * rr
        for k in range(seg + 1):
            t = k / seg
            q = (s0 * (1 - t) ** 2 + p1 * 2 * t * (1 - t) + s1 * t * t)
            out.append((q.x, q.y))
    return out


def conform(name, poly, side, kind, off=0.006, depth=0.012, grid=0.025, keep=True):
    """A plate shaped like `poly` (outline in the view plane), projected onto the body along a view axis and
    raised `off` above it, with short walls sunk `depth` into the body. side: 'front', 'rear', 'left', 'right'.
    front/rear: (u, v) = (x, z); left/right: (u, v) = (y, z)."""
    bvh = BV["bvh"]
    if side == "front": org = lambda u, v: (Vector((u, 50, v)), Vector((0, -1, 0)))
    elif side == "rear": org = lambda u, v: (Vector((u, -50, v)), Vector((0, 1, 0)))
    elif side == "right": org = lambda u, v: (Vector((50, u, v)), Vector((-1, 0, 0)))
    else: org = lambda u, v: (Vector((-50, u, v)), Vector((1, 0, 0)))
    bm = bmesh.new()
    vs = [bm.verts.new((u, v, 0)) for u, v in poly]
    try:
        bm.faces.new(vs)
    except ValueError:
        bm.free(); return None
    us = [u for u, v in poly]; ws = [v for u, v in poly]
    for k in np.arange(min(us) + grid, max(us), grid):
        g = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=g, plane_co=(k, 0, 0), plane_no=(1, 0, 0))
    for k in np.arange(min(ws) + grid, max(ws), grid):
        g = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=g, plane_co=(0, k, 0), plane_no=(0, 1, 0))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    hitp, hitn, bad = {}, {}, set()
    for v in bm.verts:
        o, d = org(v.co.x, v.co.y)
        h = bvh.ray_cast(o, d)
        if h[0] is None: bad.add(v); continue
        n = h[1] if h[1].dot(d) < 0 else -h[1]
        hitp[v] = h[0]; hitn[v] = n
    if bad:
        bmesh.ops.delete(bm, geom=list(bad), context="VERTS")
    if not bm.faces:
        bm.free(); return None
    for v in bm.verts:
        v.co = hitp[v] + hitn[v] * off
    bnd = [e for e in bm.edges if e.is_boundary]
    ret = bmesh.ops.extrude_edge_only(bm, edges=bnd)
    new = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
    # each new vert sits on an old boundary vert: push it into the body
    old_by_pos = {}
    for v in bm.verts:
        if v in hitp: old_by_pos[tuple(round(c, 6) for c in v.co)] = v
    for v in new:
        q = old_by_pos.get(tuple(round(c, 6) for c in v.co))
        if q is not None: v.co = hitp[q] - hitn[q] * depth
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = link(me, name, kind)
    if keep: PARTS.append(o)
    return o


def both(fn, poly, *a, **k):
    """Run a conform patch for a right-side outline and its mirror on the left (front/rear views)."""
    fn(poly, *a, **k)
    fn([(-u, v) for u, v in reversed(poly)], *a, **k)


def lofted(name, p):
    """Body from cars.py's lofted builder with this model's profile; returns the object, glass etc. classified."""
    o = CB.build_body(name, p)
    CB.classify(o, p, M)
    bpy.context.view_layer.objects.active = o
    dm = o.modifiers.new("dec", "DECIMATE"); dm.decimate_type = "DISSOLVE"; dm.angle_limit = math.radians(0.6)
    dm.delimit = {"MATERIAL", "SHARP"}
    bpy.ops.object.modifier_apply(modifier="dec")
    tr = o.modifiers.new("tri", "TRIANGULATE"); bpy.ops.object.modifier_apply(modifier="tri")
    # face-classified glass has stair-stepped edges: paint it over and lay clean glass patches on top instead
    gi = [m.name for m in o.data.materials].index("glass"); pi = [m.name for m in o.data.materials].index("paint")
    for f in o.data.polygons:
        if f.material_index == gi: f.material_index = pi
    PARTS.insert(0, o)
    BV["bvh"] = BVHTree.FromObject(o, bpy.context.evaluated_depsgraph_get())
    return o



def roof_z(p, y):
    L, W, H = p["size"]
    return H * CB.interp(p["top"], y / L)


def glasshouse(p, pillars, inset=0.065, belt_gap=0.035, ws=(0.06, 0.05), rw=(0.06, 0.05), ws_w=(0.74, 0.62),
               rw_w=(0.7, 0.6), pillar_w=0.08, dark_pillars=True, rw_z0=None):
    """Clean glass: side windows that follow the roofline (split at the pillars), windscreen and back light."""
    L, W, H = p["size"]
    belt = H * p["belt"] + belt_gap
    ys = np.linspace(L / 2, -L / 2, 260)
    inside = [y for y in ys if roof_z(p, y) - inset > belt + 0.06]
    y_front, y_back = max(inside), min(inside)
    cuts = sorted([y_back - 0.01] + [c * L for c in pillars] + [y_front + 0.01], reverse=True)
    for sx, side in ((1, "right"), (-1, "left")):
        for a, b in zip(cuts, cuts[1:]):
            y0 = a - (pillar_w / 2 if a < y_front else 0.0)
            y1 = b + (pillar_w / 2 if b > y_back else 0.0)
            seg = [y for y in np.linspace(y0, y1, 30) if roof_z(p, y) - inset > belt + 0.03]
            if len(seg) < 2: continue
            top = [(y, roof_z(p, y) - inset) for y in seg]
            outline = [(seg[-1], belt), (seg[0], belt)] + top     # counter-clockwise-ish; conform doesn't care
            outline = [(u, max(v, belt)) for u, v in outline]
            conform("side_glass", poly_round(outline[:2] + top[::max(1, len(top) // 12)] + [top[-1]], 0.025, 2),
                    side, "glass", 0.004, 0.015, 0.04)
        if dark_pillars:
            for c in pillars:
                y = c * L
                conform("pillar", [(y - pillar_w / 2, belt - 0.01), (y + pillar_w / 2, belt - 0.01),
                                   (y + pillar_w / 2, roof_z(p, y) - inset + 0.02), (y - pillar_w / 2, roof_z(p, y) - inset + 0.02)],
                        side, "trim", 0.005, 0.01, 0.04)
    # windscreen: seen from the front, between the cowl and the roof's front edge
    roof_t = [t for t, v in p["top"] if v >= 0.96]
    rf, rr = max(roof_t) * L, min(roof_t) * L
    rf_t, rr_t = rf / L, rr / L
    zc = H * min(((t, v) for t, v in p["top"] if t > rf_t + 1e-3), key=lambda tv: tv[0])[1]   # cowl: last point before the roof
    z0, z1 = zc + ws[0], H - ws[1]
    conform("windscreen", poly_round([(-ws_w[0], z0), (ws_w[0], z0), (ws_w[1], z1), (-ws_w[1], z1)], 0.05), "front", "glass", 0.004, 0.015, 0.04)
    zd = H * max(((t, v) for t, v in p["top"] if t < rr_t - 1e-3), key=lambda tv: tv[0])[1]   # deck at the back light's base
    z0, z1 = (rw_z0 if rw_z0 else zd + rw[0]), H - rw[1]
    conform("backlight", poly_round([(-rw_w[0], z0), (rw_w[0], z0), (rw_w[1], z1), (-rw_w[1], z1)], 0.06), "rear", "glass", 0.004, 0.015, 0.04)


def hit(origin, d):
    h = BV["bvh"].ray_cast(Vector(origin), Vector(d))
    return h[0], h[1]


def side_basics(p, door_seams, handles, mirror_y, mirror_z, rocker=True, chrome_handles=False):
    """Mirrors, door seams, handles, rocker trim, plates — the parts every car has, placed on the real surface."""
    L, W, H = p["size"]
    for sx in (-1, 1):
        side = "right" if sx > 0 else "left"
        for y in door_seams:
            z0, z1 = p["sill"] + 0.08, H * p["belt"] - 0.01
            conform("seam", [(y - 0.004, z0), (y + 0.004, z0), (y + 0.004, z1), (y - 0.004, z1)], side, "trim", 0.001, 0.006, 0.05)
        for y in handles:
            z = H * p["belt"] - 0.08
            conform("handle", rrect(y - 0.13, z - 0.022, y, z + 0.022, 0.018), side, "chrome" if chrome_handles else "paint", 0.012, 0.02, 0.03)
        pos, n = hit((sx * W, mirror_y, mirror_z), (-sx, 0, 0))
        if pos:
            box("mirror", min(pos.x, pos.x + sx * 0.2), max(pos.x, pos.x + sx * 0.2), pos.y - 0.12, pos.y, pos.z - 0.06, pos.z + 0.08, "paint", 0.03)
            box("mirror_arm", min(pos.x - sx * 0.02, pos.x + sx * 0.06), max(pos.x - sx * 0.02, pos.x + sx * 0.06), pos.y - 0.1, pos.y - 0.02, pos.z - 0.05, pos.z - 0.0, "trim", 0.01)
        if rocker:
            ax = p.get("axle", 0.32) * L
            conform("rocker", [(-ax + p["wr"] + 0.12, p["sill"] - 0.02), (ax - p["wr"] - 0.12, p["sill"] - 0.02),
                               (ax - p["wr"] - 0.12, p["sill"] + 0.06), (-ax + p["wr"] + 0.12, p["sill"] + 0.06)], side, "trim", 0.004, 0.01, 0.06)


def plates(p, zf, zr, front=True):
    if front: conform("plate_f", rrect(-0.155, zf - 0.06, 0.155, zf + 0.06, 0.01), "front", "chrome", 0.01, 0.02, 0.04)
    conform("plate_r", rrect(-0.155, zr - 0.06, 0.155, zr + 0.06, 0.01), "rear", "chrome", 0.01, 0.02, 0.04)


def hexbadge(side, u, v, size=0.06, kind="chrome"):
    pts = [(u + size * 1.6 * math.cos(math.radians(a)), v + size * math.sin(math.radians(a))) for a in range(0, 360, 60)]
    conform("badge", pts, side, kind, 0.016, 0.02, 0.02)


# ------------------------------------------------------------------------------------------------------------------
PICKUP = dict(L=5.84, W=2.03, H=1.88, axle=0.32, wr=0.40, sill=0.50, belt=1.30, cowl=1.22, cab_r=-0.80, nose_in=0.20,
              hood_drop=0.05, dome=0.06, rake=0.66, flare_sq=1.0, flare_w=0.07, b_y=0.22, steps="tube", tail=(0.17, 0.80),
              tail_kind="box", mirror="tow")


def pickup(P, front_fn, rear_fn=None):
    """Full-size pickup family (crew cab, short box). P: PICKUP-style dimensions; front(c) / rear(c) draw the
    model's own grille, lamps and bumpers from the context c (the body's key dimensions)."""
    P = dict(PICKUP, **P)
    L, W, H = P["L"], P["W"], P["H"]
    hw = W / 2
    yf, yr = L / 2, -L / 2
    REF[:] = [0.0, 0.2, 1.45]
    ax = (L * P["axle"], -L * P["axle"])
    wr, wz = P["wr"], P["wr"]            # tyre radius / axle height
    sill, belt = P["sill"], P["belt"]
    cowl, cab_r = P["cowl"], P["cab_r"]  # cowl (back of the bonnet) / back of the cab
    bed_f = cab_r - 0.05
    nose = yf - P["nose_in"]             # bonnet/fender front face (bumper and grille stand in front of it)

    # --- front clip: fenders + bonnet as one block; bonnet top falls 6 cm to the nose, shoulders square
    hd = P["hood_drop"]
    fc = [(hw, cowl, sill), (hw, nose, sill + 0.06), (hw, cowl, belt), (hw - 0.02, nose, belt - hd),
          (hw * 0.86, cowl, belt + 0.03), (hw * 0.86, nose, belt - hd + 0.02)]
    fc += [(0.0, cowl, belt + P["dome"]), (0.0, nose, belt - hd + P["dome"] - 0.01)]       # centre power dome
    front = hull("front", fc + mirror_x(fc), "paint", 0.045)
    # --- cab lower (doors)
    cl = [(hw, cab_r, sill), (hw, cowl + 0.02, sill), (hw, cab_r, belt), (hw, cowl + 0.02, belt),
          (hw * 0.9, cab_r, belt + 0.02), (hw * 0.9, cowl + 0.02, belt + 0.02)]
    cabl = hull("cab_lower", cl + mirror_x(cl), "paint", 0.04)
    # --- greenhouse: raked windscreen, near-vertical back light, tumblehome
    gh_t = 0.86 * hw
    roof_f, roof_r, ws_base, roof_z = cowl - P["rake"], cab_r + 0.06, cowl - 0.04, H
    gh = [(hw * 0.95, ws_base, belt), (hw * 0.95, cab_r, belt), (gh_t, roof_f, roof_z), (gh_t, roof_r, roof_z),
          (gh_t * 0.92, roof_f - 0.02, roof_z + 0.015), (gh_t * 0.92, roof_r + 0.02, roof_z + 0.015)]
    green = hull("greenhouse", gh + mirror_x(gh), "paint", 0.07, 4)
    # --- bed: box with the tub hollowed out, separate from the cab by a 5 cm gap
    bed = box("bed", -hw, hw, yr + 0.06, bed_f, sill, belt, "paint", 0.035)
    tub = box("tub", -hw + 0.07, hw - 0.07, yr + 0.13, bed_f - 0.07, 0.86, belt + 0.3, "trim", 0.0, keep=False)
    cut(bed, tub); bpy.data.objects.remove(tub)
    # --- wheel arches
    r_arch, z_arch = wr + 0.075, wz + 0.02
    for o in (front, bed):
        for c in arch_cutters(ax, r_arch, z_arch, W):
            cut(o, c); bpy.data.objects.remove(c)
        liner_faces(o, ax, r_arch, z_arch, W)
    for y in ax:
        for sx in (-1, 1):
            fl = arch_flare("flare", y, z_arch, r_arch - 0.005, r_arch + P["flare_w"], sx * (hw - 0.02), sx * (hw + 0.035),
                            -14 if y > 0 else -12, 194, square=P["flare_sq"])
    # inner well boxes so you can't see through the arch
    for y in ax:
        box("well", -hw + 0.08, hw - 0.08, y - r_arch, y + r_arch, z_arch - 0.05, z_arch + r_arch - 0.02, "trim")

    # --- glass (thin plates proud of the greenhouse faces)
    zb, zt = belt + 0.05, roof_z - 0.07
    def on_side(y, z, sx):
        # x on the greenhouse side surface at height z (linear tumblehome)
        t = (z - belt) / (roof_z - belt)
        return sx * (lerp(hw * 0.95, gh_t, t) + 0.004)
    def ws_y(z): return lerp(ws_base, roof_f, (z - belt) / (roof_z - belt))
    # windscreen
    t0, t1 = 0.06, 0.93
    wq = []
    for sx, tz in ((-1, t0), (1, t0), (1, t1), (-1, t1)):
        z = lerp(belt, roof_z, tz); x = lerp(hw * 0.95, gh_t, tz) - 0.09
        wq.append((sx * x, ws_y(z) + 0.012, z))
    panel("windscreen", [wq[1], wq[0], wq[3], wq[2]], "glass", 0.008)
    # back light
    bq = [(sx * (lerp(hw * 0.95, gh_t, tz) - 0.12), cab_r - 0.006, lerp(belt, roof_z, tz)) for sx, tz in
          ((1, 0.12), (-1, 0.12), (-1, 0.86), (1, 0.86))]
    panel("backlight", bq, "glass", 0.006)
    # side glass: front door (with the A pillar's slope) and rear door; B pillar blacked out
    b_y = P["b_y"]
    for sx in (-1, 1):
        def sp(y, z): return (on_side(y, z, sx), y, z)
        zA = zb; zB = zt
        fq = [sp(b_y + 0.06, zA), sp(ws_y(zA) - 0.1, zA), sp(ws_y(zB) - 0.06, zB), sp(b_y + 0.06, zB)]
        rq = [sp(cab_r + 0.12, zA), sp(b_y - 0.06, zA), sp(b_y - 0.06, zB), sp(cab_r + 0.16, zB)]
        panel("glass_f", fq, "glass", 0.006); panel("glass_r", rq, "glass", 0.006)
        bp = [sp(b_y - 0.06, zA - 0.03), sp(b_y + 0.06, zA - 0.03), sp(b_y + 0.06, zB + 0.02), sp(b_y - 0.06, zB + 0.02)]
        panel("bpillar", bp, "trim", 0.007)
        # belt moulding along the bottom of the side glass
        box("beltline", sx * (hw * 0.95 - 0.01), sx * (hw * 0.95 + 0.012), cab_r + 0.08, ws_y(zA) - 0.04, belt + 0.01,
            belt + 0.035, "trim")
    front_fn(dict(hw=hw, yf=yf, yr=yr, nose=nose, belt=belt, sill=sill, W=W, H=H, L=L))
    if rear_fn: rear_fn(dict(hw=hw, yr=yr, belt=belt, sill=sill))
    # --- rear: tailgate face detail, vertical taillights, chrome bumper with step, plate
    ry = yr + 0.06
    box("tailgate_handle_bezel", -0.16, 0.16, ry - 0.012, ry + 0.01, 1.11, 1.19, "trim", 0.01)
    box("tailgate_handle", -0.1, 0.1, ry - 0.018, ry, 1.13, 1.17, "chrome", 0.008)
    box("tailgate_seam", -hw + 0.05, hw - 0.05, ry - 0.006, ry + 0.01, 0.80, 0.81, "trim")
    for sx in (-1, 1):
        x_out = sx * (hw + 0.004); x_in = sx * (hw - P["tail"][0])
        lo, hi = min(x_out, x_in), max(x_out, x_in)
        box("taillamp", lo, hi, ry - 0.03, ry + 0.06, P["tail"][1], belt - 0.03, "tail", 0.02)
        box("reverse", lo + 0.02, hi - 0.02, ry - 0.034, ry - 0.01, 0.95, 1.03, "head", 0.006)
        box("bedcap", sx * hw - 0.075, sx * hw + 0.005, ry + 0.02, bed_f - 0.01, belt - 0.005, belt + 0.03, "trim", 0.01)
    box("bedcap_front", -hw, hw, bed_f - 0.08, bed_f - 0.005, belt - 0.005, belt + 0.03, "trim", 0.01)
    rb = [(hw - 0.01, yr + 0.12, 0.48), (hw - 0.01, yr + 0.12, 0.72), (hw - 0.08, yr - 0.07, 0.49), (hw - 0.08, yr - 0.07, 0.71)]
    hull("bumper_r", rb + mirror_x(rb), "chrome", 0.035)
    box("step_pad", -0.38, 0.38, yr - 0.082, yr + 0.0, 0.70, 0.725, "trim", 0.008)
    box("plate_r", -0.15, 0.15, yr - 0.08, yr - 0.068, 0.53, 0.62, "chrome")
    box("hitch", -0.04, 0.04, yr - 0.17, yr, 0.44, 0.49, "trim", 0.01)
    # --- sides: door seams, handles, mirrors, tube steps, fuel door, rockers
    seams = [cowl + 0.0, b_y, cab_r + 0.01]
    for sx in (-1, 1):
        x = sx * (hw + 0.003)
        for y in seams:
            box("seam", min(x, x - sx * 0.006), max(x, x - sx * 0.006), y - 0.005, y + 0.005, sill + 0.05, belt + 0.0, "trim")
        box("seam_low", min(x, x - sx * 0.006), max(x, x - sx * 0.006), cab_r + 0.01, cowl, sill + 0.045, sill + 0.055, "trim")
        for y in (b_y + 0.08, cab_r + 0.14):
            box("handle_pocket", min(x, x + sx * 0.006), max(x, x + sx * 0.006), y - 0.12, y + 0.0, belt - 0.12, belt - 0.06, "trim", 0.006)
            box("handle", min(x + sx * 0.004, x + sx * 0.022), max(x + sx * 0.004, x + sx * 0.022), y - 0.11, y - 0.01,
                belt - 0.11, belt - 0.07, "chrome", 0.008)
        # big towing-style mirror on a stalk
        mx0 = x; mx1 = x + sx * 0.24
        box("mirror_arm", min(mx0, mx1 - sx * 0.08), max(mx0, mx1 - sx * 0.08), cowl - 0.14, cowl - 0.06, belt + 0.04, belt + 0.09, "trim", 0.015)
        box("mirror", min(mx1 - sx * 0.12, mx1), max(mx1 - sx * 0.12, mx1), cowl - 0.16, cowl - 0.06, belt + 0.02, belt + 0.27, "paint", 0.03)
        box("mirror_glass", min(mx1 - sx * 0.11, mx1 - sx * 0.01), max(mx1 - sx * 0.11, mx1 - sx * 0.01), cowl - 0.165, cowl - 0.155,
            belt + 0.035, belt + 0.255, "chrome")
        # step between the arches: chrome tube, or a flat black running board
        y0, y1 = ax[1] + r_arch + 0.1, ax[0] - r_arch - 0.12
        if P["steps"] == "tube":
            cyl("step", 0.038, y1 - y0, (sx * (hw + 0.05), (y0 + y1) / 2, sill - 0.04), (math.pi / 2, 0, 0), "chrome", 16)
        elif P["steps"] == "board":
            box("board", min(sx * (hw - 0.02), sx * (hw + 0.1)), max(sx * (hw - 0.02), sx * (hw + 0.1)), y0, y1, sill - 0.08, sill - 0.03, "trim", 0.015)
        for y in ((y0 + 0.12, (y0 + y1) / 2, y1 - 0.12) if P["steps"] else ()):
            box("step_bracket", min(sx * (hw - 0.06), sx * (hw + 0.05)), max(sx * (hw - 0.06), sx * (hw + 0.05)), y - 0.025,
                y + 0.025, sill - 0.06, sill - 0.01, "trim")
        box("rocker", min(sx * (hw - 0.03), sx * (hw + 0.005)), max(sx * (hw - 0.03), sx * (hw + 0.005)), cab_r, cowl, sill - 0.04, sill + 0.03, "trim", 0.01)
    box("fuel_door", -hw - 0.004, -hw + 0.001, ax[1] + r_arch + 0.14, ax[1] + r_arch + 0.32, 1.0, 1.15, "trim")
    box("fuel_door_lid", -hw - 0.007, -hw - 0.003, ax[1] + r_arch + 0.15, ax[1] + r_arch + 0.31, 1.01, 1.14, "paint", 0.005)
    # wiper arms + cowl vent
    box("cowl_vent", -hw * 0.86, hw * 0.86, cowl - 0.07, cowl + 0.0, belt + 0.035, belt + 0.06, "trim", 0.01)
    for x in (-0.25, 0.35):
        hull("wiper", [(x, cowl - 0.02, belt + 0.06), (x + 0.02, cowl - 0.02, belt + 0.07), (x - 0.5, cowl - 0.2, belt + 0.14),
                       (x - 0.48, cowl - 0.2, belt + 0.15)], "trim")
    # antenna
    cyl("antenna", 0.004, 0.75, (hw - 0.12, cowl - 0.15, belt + 0.4), (0.12, 0, 0), "trim", 6)
    # underbody: frame rails, fuel tank, exhaust, spare under the bed (dark)
    box("under", -hw + 0.1, hw - 0.1, yr + 0.3, yf - 0.4, sill - 0.12, sill, "trim")
    for sx in (-1, 1):
        box("frame", sx * 0.42 - 0.04, sx * 0.42 + 0.04, yr + 0.15, yf - 0.25, 0.32, 0.48, "trim")
    cyl("exhaust", 0.045, 0.14, (hw - 0.45, yr + 0.05, 0.38), (math.pi / 2, 0, 0), "chrome", 14)
    return dict(L=L, W=W, H=H, axles=ax, wr=wr, wz=wz, tyre_w=0.27)


def stockman_front(c):
    """Corvane Stockman (2007-13): grille split by a thick chrome bar with the badge, stacked twin-chamber lamps,
    chrome bumper with fog lamps."""
    hw, yf, nose, belt = c["hw"], c["yf"], c["nose"], c["belt"]
    # --- grille: chrome surround, dark mesh with slats, body-wide chrome bar + oval badge
    gy = nose + 0.035
    gx = 0.56
    box("grille_back", -gx, gx, nose - 0.05, gy - 0.01, 0.74, belt - 0.07, "trim")
    for i in range(5):                                   # horizontal slats
        z = 0.80 + i * 0.075
        if 0.95 < z < 1.13: continue
        box("slat", -gx + 0.05, gx - 0.05, gy - 0.02, gy + 0.005, z, z + 0.028, "chrome", 0.006, 2)
    for sx in (-1, 1):                                   # surround: thick chrome sides
        box("surround", sx * gx - 0.04, sx * gx + 0.04, nose - 0.02, gy + 0.02, 0.72, belt - 0.05, "chrome", 0.02)
    box("surround_top", -gx - 0.04, gx + 0.04, nose - 0.02, gy + 0.02, belt - 0.11, belt - 0.05, "chrome", 0.02)
    box("surround_bot", -gx - 0.04, gx + 0.04, nose - 0.02, gy + 0.02, 0.72, 0.77, "chrome", 0.02)
    box("bar", -gx - 0.04, gx + 0.04, nose - 0.02, gy + 0.04, 0.965, 1.115, "chrome", 0.03)
    badge = cyl("badge", 0.085, 0.03, (0, gy + 0.045, 1.04), (math.pi / 2, 0, 0), "chrome", 6, 0.008)
    badge.scale = (1.9, 1.0, 0.8); bpy.ops.object.transform_apply(scale=True)
    inset = cyl("badge_in", 0.062, 0.02, (0, gy + 0.054, 1.04), (math.pi / 2, 0, 0), "trim", 6)
    inset.scale = (1.9, 1.0, 0.75); bpy.ops.object.transform_apply(scale=True)
    # --- headlamps: stacked twin chambers, top edge flush with the bonnet
    for sx in (-1, 1):
        x0, x1 = sx * (gx + 0.06), sx * (hw - 0.03)
        lo, hi = min(x0, x1), max(x0, x1)
        box("lamp_house", lo, hi, nose - 0.04, nose + 0.035, 0.84, belt - 0.06, "chrome", 0.02)
        box("lamp_lens", lo + 0.015, hi - 0.015, nose + 0.02, nose + 0.045, 0.855, belt - 0.075, "head", 0.012)
        cx = (lo + hi) / 2
        for z0, z1 in ((0.875, 1.03), (1.06, belt - 0.09)):   # two stacked chambers
            box("chamber", cx - 0.13, cx + 0.13, nose + 0.044, nose + 0.05, z0, z1, "chrome", 0.012)
            cyl("bulb", 0.05, 0.02, (cx + sx * 0.03, nose + 0.055, (z0 + z1) / 2), (math.pi / 2, 0, 0), "head", 20)
        box("amber", cx - sx * 0.13 - 0.03, cx - sx * 0.13 + 0.03, nose + 0.05, nose + 0.056, 0.875, 0.94, "tail")
    # --- front bumper: chrome, wraps round the corners; black air dam with fog lamps below
    fb = [(hw - 0.02, yf - 0.16, 0.48), (hw - 0.02, yf - 0.16, 0.76), (hw - 0.12, yf, 0.50), (hw - 0.12, yf - 0.01, 0.74)]
    hull("bumper_f", fb + mirror_x(fb), "chrome", 0.04)
    box("bumper_f_pad", -0.42, 0.42, yf - 0.02, yf + 0.012, 0.58, 0.66, "trim", 0.01)
    ad = [(hw - 0.1, yf - 0.22, 0.40), (hw - 0.16, yf - 0.1, 0.41), (hw - 0.1, yf - 0.22, 0.5), (hw - 0.16, yf - 0.08, 0.5)]
    hull("airdam", ad + mirror_x(ad), "trim", 0.02)
    for sx in (-1, 1):
        box("fog_bezel", sx * 0.68 - 0.1, sx * 0.68 + 0.1, yf - 0.03, yf - 0.0, 0.52, 0.6, "trim", 0.01)
        cyl("fog", 0.035, 0.02, (sx * 0.68, yf + 0.002, 0.56), (math.pi / 2, 0, 0), "head", 20)
    box("plate_f", -0.15, 0.15, yf - 0.005, yf + 0.008, 0.535, 0.62, "chrome")


def corvane_stockman():
    """Corvane Stockman 1500, crew cab short box, 2007-13 style (fleet rank 1). Square-shouldered body with a
    continuous belt line, tall flat bonnet, big chrome grille split by a body-wide chrome bar carrying the badge,
    stacked rectangular headlamps, chrome bumpers, tall vertical taillights, boxy painted arch flares, tube steps."""
    return pickup({}, stockman_front)


def workhorse_front(c):
    """Halden Workhorse 150 (2009-14 style): tall square nose, big grille of three thick chrome bars with the badge in
    the middle one, tall lamps with an inner vertical edge and an outer edge that sweeps back, chrome bumper,
    black lower valance with fog lamps and tow hooks."""
    hw, yf, nose, belt = c["hw"], c["yf"], c["nose"], c["belt"]
    gy = nose + 0.04
    gx = 0.54
    box("grille_back", -gx, gx, nose - 0.05, gy - 0.01, 0.74, belt - 0.05, "trim")
    for zc in (0.83, 0.985, 1.14):                       # the three thick bars
        box("bar", -gx + 0.02, gx - 0.02, nose - 0.02, gy + 0.03, zc - 0.045, zc + 0.045, "chrome", 0.025, 3)
    for sx in (-1, 1):
        box("surround", sx * gx - 0.045, sx * gx + 0.045, nose - 0.02, gy + 0.035, 0.73, belt - 0.03, "chrome", 0.025)
        box("mesh_bar", -gx + 0.04, gx - 0.04, gy - 0.008, gy, 0.0, 0.0, "trim") if False else None
    box("surround_top", -gx - 0.045, gx + 0.045, nose - 0.02, gy + 0.035, belt - 0.085, belt - 0.025, "chrome", 0.025)
    badge = cyl("badge", 0.1, 0.03, (0, gy + 0.05, 0.985), (math.pi / 2, 0, 0), "chrome", 6, 0.008)
    badge.scale = (1.7, 1.0, 0.65); bpy.ops.object.transform_apply(scale=True)
    inset = cyl("badge_in", 0.078, 0.02, (0, gy + 0.058, 0.985), (math.pi / 2, 0, 0), "trim", 6)
    inset.scale = (1.7, 1.0, 0.6); bpy.ops.object.transform_apply(scale=True)
    for sx in (-1, 1):
        xi, xo = sx * (gx + 0.07), sx * (hw - 0.02)
        lp = [(xi, nose + 0.035, 0.80), (xi, nose + 0.035, belt - 0.04), (xo, nose - 0.08, belt - 0.06), (xo, nose - 0.10, 0.92),
              (xi + sx * 0.12, nose + 0.02, 0.80)]
        lp += [(x, y - 0.06, z) for x, y, z in lp]
        hull("lamp_house", lp, "chrome", 0.012)
        lens = [(xi + sx * 0.02, nose + 0.045, 0.82), (xi + sx * 0.02, nose + 0.045, belt - 0.06), (xo - sx * 0.02, nose - 0.068, belt - 0.075),
                (xo - sx * 0.02, nose - 0.088, 0.935), (xi + sx * 0.13, nose + 0.03, 0.82)]
        lens += [(x, y - 0.02, z) for x, y, z in lens]
        hull("lamp_lens", lens, "head", 0.008)
        for zc, r in ((1.1, 0.06), (0.92, 0.05)):
            cyl("reflector", r, 0.02, (xi + sx * 0.12, nose + 0.04, zc), (math.pi / 2, 0, 0), "chrome", 20)
        box("amber", min(xo - sx * 0.1, xo - sx * 0.02), max(xo - sx * 0.1, xo - sx * 0.02), nose - 0.09, nose - 0.05, 0.94, 0.98, "tail")
    fb = [(hw - 0.02, yf - 0.17, 0.50), (hw - 0.02, yf - 0.17, 0.77), (hw - 0.14, yf, 0.52), (hw - 0.14, yf - 0.01, 0.75)]
    hull("bumper_f", fb + mirror_x(fb), "chrome", 0.04)
    box("bumper_slot", -0.5, 0.5, yf - 0.02, yf + 0.012, 0.6, 0.66, "trim", 0.01)
    ad = [(hw - 0.06, yf - 0.22, 0.36), (hw - 0.16, yf - 0.07, 0.38), (hw - 0.06, yf - 0.22, 0.52), (hw - 0.16, yf - 0.05, 0.52)]
    hull("valance", ad + mirror_x(ad), "trim", 0.02)
    for sx in (-1, 1):
        box("fog_bezel", sx * 0.66 - 0.09, sx * 0.66 + 0.09, yf - 0.065, yf - 0.03, 0.40, 0.49, "trim", 0.012)
        cyl("fog", 0.035, 0.02, (sx * 0.66, yf - 0.028, 0.445), (math.pi / 2, 0, 0), "head", 20)
        box("tow_hook", sx * 0.42 - 0.03, sx * 0.42 + 0.03, yf - 0.1, yf + 0.03, 0.38, 0.43, "chrome", 0.01)
    box("plate_f", -0.15, 0.15, yf - 0.005, yf + 0.008, 0.53, 0.59, "chrome") if False else None


def workhorse_rear(c):
    """tailgate lip spoiler moulded across the top"""
    box("gate_lip", -c["hw"] + 0.05, c["hw"] - 0.05, c["yr"] + 0.03, c["yr"] + 0.08, c["belt"] - 0.02, c["belt"] + 0.02, "paint", 0.015)


def halden_workhorse():
    """Halden Workhorse 150, crew cab short box, 2009-14 style (fleet rank 3). Taller, squarer nose and a higher
    bonnet than the Stockman, three-bar chrome grille, swept tall lamps, rounder arches, black running boards."""
    return pickup(dict(L=5.89, W=2.01, H=1.93, axle=0.3124, belt=1.33, cowl=1.25, cab_r=-0.82, nose_in=0.19,
                       hood_drop=0.02, dome=0.03, rake=0.62, flare_sq=0.3, flare_w=0.05, b_y=0.24, steps="board",
                       tail=(0.15, 0.76)), workhorse_front, workhorse_rear)


def workhorse04_front(c):
    """Halden Workhorse 150 (2004-08 style): tall chrome egg-crate grille in a thick surround, big upright lamps with
    a notch cut from the lower inner corner, bonnet set down between raised fender tops, grey bumper."""
    hw, yf, nose, belt = c["hw"], c["yf"], c["nose"], c["belt"]
    gy = nose + 0.04
    gx = 0.50
    box("grille_back", -gx, gx, nose - 0.05, gy - 0.01, 0.76, belt - 0.06, "trim")
    for zc in np.arange(0.81, belt - 0.08, 0.075):
        box("crate_h", -gx + 0.03, gx - 0.03, gy - 0.02, gy + 0.008, zc, zc + 0.018, "chrome", 0.004, 1)
    for xc in np.arange(-gx + 0.1, gx - 0.05, 0.1):
        box("crate_v", xc, xc + 0.018, gy - 0.02, gy + 0.008, 0.78, belt - 0.08, "chrome", 0.004, 1)
    for sx in (-1, 1):
        box("surround", sx * gx - 0.06, sx * gx + 0.06, nose - 0.02, gy + 0.03, 0.74, belt - 0.03, "chrome", 0.03)
    box("surround_top", -gx - 0.06, gx + 0.06, nose - 0.02, gy + 0.03, belt - 0.1, belt - 0.02, "chrome", 0.03)
    box("surround_bot", -gx - 0.06, gx + 0.06, nose - 0.02, gy + 0.03, 0.74, 0.80, "chrome", 0.03)
    badge = cyl("badge", 0.1, 0.03, (0, gy + 0.045, 0.99), (math.pi / 2, 0, 0), "chrome", 6, 0.008)
    badge.scale = (1.7, 1.0, 0.65); bpy.ops.object.transform_apply(scale=True)
    inset = cyl("badge_in", 0.078, 0.02, (0, gy + 0.053, 0.99), (math.pi / 2, 0, 0), "trim", 6)
    inset.scale = (1.7, 1.0, 0.6); bpy.ops.object.transform_apply(scale=True)
    for sx in (-1, 1):
        xi, xo = sx * (gx + 0.075), sx * (hw - 0.025)
        lo, hi = min(xi, xo), max(xi, xo)
        box("lamp_house", lo, hi, nose - 0.04, nose + 0.03, 0.82, belt - 0.05, "chrome", 0.02)
        # the notch: a lower inner corner given to the bumper/grille, as on the real lamps
        ni = xi + sx * 0.11
        box("lamp_lens", min(ni, xo - sx * 0.015), max(ni, xo - sx * 0.015), nose + 0.02, nose + 0.042, 0.84, 0.96, "head", 0.01)
        box("lamp_lens", min(xi + sx * 0.015, xo - sx * 0.015), max(xi + sx * 0.015, xo - sx * 0.015), nose + 0.02, nose + 0.042, 0.96, belt - 0.065, "head", 0.01)
        cyl("reflector", 0.07, 0.02, ((xi + xo) / 2, nose + 0.047, 1.08), (math.pi / 2, 0, 0), "chrome", 20)
        box("amber", min(ni, xo - sx * 0.02), max(ni, xo - sx * 0.02), nose + 0.043, nose + 0.048, 0.85, 0.9, "tail")
    fb = [(hw - 0.02, yf - 0.17, 0.48), (hw - 0.02, yf - 0.17, 0.76), (hw - 0.13, yf, 0.50), (hw - 0.13, yf - 0.01, 0.74)]
    hull("bumper_f", fb + mirror_x(fb), "trim", 0.04)
    box("bumper_face", -hw + 0.18, hw - 0.18, yf - 0.02, yf + 0.006, 0.56, 0.70, "chrome", 0.02)
    ad = [(hw - 0.1, yf - 0.22, 0.38), (hw - 0.16, yf - 0.08, 0.39), (hw - 0.1, yf - 0.22, 0.5), (hw - 0.16, yf - 0.06, 0.5)]
    hull("valance", ad + mirror_x(ad), "trim", 0.02)
    for sx in (-1, 1):
        cyl("fog", 0.04, 0.02, (sx * 0.7, yf - 0.012, 0.62), (math.pi / 2, 0, 0), "head", 20)


def halden_workhorse_04():
    """Halden Workhorse 150, crew cab, 2004-08 style (fleet rank 4): bonnet sunk between the fender tops, egg-crate
    grille, notched lamps, chrome tube steps, rounder arches."""
    return pickup(dict(L=5.65, W=2.0, H=1.92, axle=0.312, belt=1.30, cowl=1.18, cab_r=-0.80, nose_in=0.2,
                       hood_drop=0.04, dome=-0.035, rake=0.62, flare_sq=0.2, flare_w=0.045, b_y=0.22, steps="tube",
                       tail=(0.16, 0.78)), workhorse04_front)


def stockman99_front(c):
    """Corvane Stockman 1500 (1999-2006 style): softer nose, split lamps (big upper lamp over a slim lower turn lamp)
    flanking a grille with one body-colour bar across it carrying the badge, grey/chrome bumper."""
    hw, yf, nose, belt = c["hw"], c["yf"], c["nose"], c["belt"]
    gy = nose + 0.035
    gx = 0.52
    box("grille_back", -gx, gx, nose - 0.05, gy - 0.01, 0.76, belt - 0.07, "trim")
    for zc in (0.80, 0.85, 1.11, 1.16):
        box("slat", -gx + 0.03, gx - 0.03, gy - 0.02, gy + 0.004, zc, zc + 0.022, "chrome", 0.005, 1)
    for sx in (-1, 1):
        box("surround", sx * gx - 0.035, sx * gx + 0.035, nose - 0.02, gy + 0.02, 0.75, belt - 0.05, "chrome", 0.018)
    box("surround_top", -gx - 0.035, gx + 0.035, nose - 0.02, gy + 0.02, belt - 0.1, belt - 0.05, "chrome", 0.018)
    box("bar", -gx - 0.035, gx + 0.035, nose - 0.02, gy + 0.035, 0.92, 1.06, "paint", 0.03)
    hexbadge_box(gy + 0.04, 0.99)
    for sx in (-1, 1):
        xi, xo = sx * (gx + 0.06), sx * (hw - 0.03)
        lo, hi = min(xi, xo), max(xi, xo)
        box("lamp_house", lo, hi, nose - 0.05, nose + 0.02, 0.94, belt - 0.07, "chrome", 0.02)
        box("lamp_lens", lo + 0.012, hi - 0.012, nose + 0.0, nose + 0.03, 0.955, belt - 0.085, "head", 0.015)
        cyl("reflector", 0.06, 0.02, ((xi + xo) / 2 - sx * 0.07, nose + 0.034, 1.04), (math.pi / 2, 0, 0), "chrome", 20)
        cyl("reflector", 0.05, 0.02, ((xi + xo) / 2 + sx * 0.09, nose + 0.034, 1.04), (math.pi / 2, 0, 0), "chrome", 20)
        box("turn", lo + 0.02, hi - 0.02, nose - 0.02, nose + 0.025, 0.81, 0.9, "head", 0.012)
        box("turn_amber", min(xo, xo - sx * 0.12), max(xo, xo - sx * 0.12), nose - 0.03, nose + 0.027, 0.82, 0.89, "tail", 0.01)
    fb = [(hw - 0.03, yf - 0.17, 0.47), (hw - 0.03, yf - 0.17, 0.74), (hw - 0.13, yf, 0.49), (hw - 0.13, yf - 0.01, 0.72)]
    hull("bumper_f", fb + mirror_x(fb), "chrome", 0.04)
    box("bumper_pad", -0.6, 0.6, yf - 0.02, yf + 0.012, 0.56, 0.62, "trim", 0.01)
    ad = [(hw - 0.1, yf - 0.22, 0.38), (hw - 0.15, yf - 0.08, 0.4), (hw - 0.1, yf - 0.22, 0.48), (hw - 0.15, yf - 0.06, 0.48)]
    hull("airdam", ad + mirror_x(ad), "trim", 0.02)


def hexbadge_box(y, z, s=1.0):
    b = cyl("badge", 0.085 * s, 0.03, (0, y, z), (math.pi / 2, 0, 0), "chrome", 6, 0.008)
    b.scale = (1.9, 1.0, 0.8); bpy.ops.object.transform_apply(scale=True)
    i = cyl("badge_in", 0.062 * s, 0.02, (0, y + 0.009, z), (math.pi / 2, 0, 0), "trim", 6)
    i.scale = (1.9, 1.0, 0.75); bpy.ops.object.transform_apply(scale=True)


def corvane_stockman_99():
    """Corvane Stockman 1500, extended/crew cab, 1999-2006 style (fleet rank 5): a softer, lower truck than the
    2007 one: sloping bonnet, small smooth arches (no flares), split lamps, body-colour grille bar, no steps."""
    return pickup(dict(L=5.65, W=1.99, H=1.86, axle=0.31, belt=1.24, cowl=1.12, cab_r=-0.78, nose_in=0.2,
                       hood_drop=0.1, dome=0.02, rake=0.7, flare_sq=0.0, flare_w=0.02, b_y=0.2, steps=None,
                       tail=(0.14, 0.78)), stockman99_front)


def overmark_trailhand(two_door=False, years="07"):
    """Overmark Trailhand, 4-door 2007-18 style (fleet rank 6): upright box on big tyres, flat near-vertical
    windscreen, narrow bonnet between flat-topped flared fenders, round lamps in a body-colour grille panel (an
    original slotted panel, not the real seven-slot grille), black plastic arch flares, black steel bumpers, exposed
    door hinges, removable hardtop, spare wheel on the tailgate."""
    L, W, H = (4.68, 1.87, 1.84) if not two_door else (4.22, 1.87, 1.82)
    hw = W / 2
    REF[:] = [0.0, -0.4, 1.5]
    wr = 0.39
    wb = 2.95 if not two_door else 2.42
    yf = L / 2 - 0.25                               # body front (the bumper and spare stick out past this)
    yr = -L / 2 + 0.33                              # body rear (spare wheel behind)
    axf, axr = yf - 0.72, yf - 0.72 - wb
    ax = ((axf - axr) / 2, -(axf - axr) / 2)        # symmetric about the wheelbase centre for the game
    shift = -(axf + axr) / 2
    yf += shift; yr += shift
    tub_w = 0.80
    cowl = yf - 1.02
    body_z0, belt = 0.62, 1.20
    # tub (doors and rear quarters)
    box("tub", -tub_w, tub_w, yr, cowl + 0.02, body_z0, belt, "paint", 0.035)
    # bonnet + grille panel: narrow, slightly falling to the nose
    hd = [(0.74, cowl, belt + 0.02), (0.74, yf, belt - 0.02), (0.74, cowl, 0.75), (0.74, yf, 0.72)]
    hood = hull("hood", hd + mirror_x(hd), "paint", 0.03)
    # flat-topped front fenders sweeping out over the tyres
    for sx in (-1, 1):
        f = [(sx * 0.73, yf - 0.02, 1.0), (sx * 0.73, yf - 0.06, 0.9), (sx * (hw + 0.02), yf - 0.28, 0.98),
             (sx * (hw + 0.02), cowl + 0.02, 1.02), (sx * 0.74, cowl + 0.02, 1.04), (sx * (hw + 0.02), yf - 0.30, 0.93),
             (sx * (hw + 0.02), cowl + 0.02, 0.97)]
        hull("fender", f, "paint", 0.02)
        box("fender_flare", min(sx * (hw - 0.03), sx * (hw + 0.06)), max(sx * (hw - 0.03), sx * (hw + 0.06)),
            ax[0] - wr - 0.12, ax[0] + wr + 0.10, 0.92, 0.97, "trim", 0.015)
        box("turn", min(sx * (hw - 0.05), sx * (hw + 0.03)), max(sx * (hw - 0.05), sx * (hw + 0.03)), yf - 0.33, yf - 0.25,
            1.0, 1.025, "tail", 0.008)
        # rear arch flare: a squared black plastic hoop
        for y0, y1, z0, z1 in ((ax[1] - wr - 0.12, ax[1] + wr + 0.12, 0.93, 0.99),):
            box("rflare_top", min(sx * (tub_w - 0.02), sx * (tub_w + 0.10)), max(sx * (tub_w - 0.02), sx * (tub_w + 0.10)), y0, y1, z0, z1, "trim", 0.015)
            for yy in (y0, y1 - 0.08):
                box("rflare_leg", min(sx * (tub_w - 0.02), sx * (tub_w + 0.10)), max(sx * (tub_w - 0.02), sx * (tub_w + 0.10)), yy, yy + 0.08, 0.55, z1, "trim", 0.015)
    # cut the wheel wells out of the tub
    r_arch = wr + 0.06
    tub = [o for o in PARTS if o.name.startswith("tub")][0]
    for c in arch_cutters((ax[1],), r_arch, wr + 0.04, tub_w * 2):
        cut(tub, c); bpy.data.objects.remove(c)
    liner_faces(tub, (ax[1],), r_arch, wr + 0.04, tub_w * 2)
    for y in ax:
        box("well", -tub_w + 0.05, tub_w - 0.05, y - r_arch, y + r_arch, 0.5, 0.95, "trim")
    # grille panel: body colour, round lamps, original horizontal slots
    gy = yf + 0.012
    for sx in (-1, 1):
        cyl("lamp_ring", 0.105, 0.03, (sx * 0.5, gy, 0.98), (math.pi / 2, 0, 0), "chrome", 28, 0.008)
        cyl("lamp", 0.088, 0.03, (sx * 0.5, gy + 0.01, 0.98), (math.pi / 2, 0, 0), "head", 28)
        cyl("lamp_dot", 0.03, 0.03, (sx * 0.5, gy + 0.018, 0.98), (math.pi / 2, 0, 0), "chrome", 16)
        cyl("park", 0.035, 0.02, (sx * 0.5, gy + 0.004, 0.82), (math.pi / 2, 0, 0), "tail", 16)
    for i in range(5):
        z = 0.83 + i * 0.065
        box("slot", -0.32, 0.32, gy - 0.02, gy + 0.004, z, z + 0.035, "trim", 0.012)
    hexbadge_box(gy + 0.02, 1.16, 0.7)
    # windscreen frame + hardtop (black), flat glass
    ws_b, ws_t = cowl + 0.0, cowl - 0.16
    wf = [(0.74, ws_b, belt + 0.03), (0.74, ws_t, 1.76), (0.74, ws_b + 0.05, belt + 0.03), (0.74, ws_t + 0.05, 1.76)]
    hull("ws_frame", wf + mirror_x(wf), "paint", 0.02)
    top = [(0.77, ws_t - 0.04, 1.2), (0.77, yr + 0.01, 1.2), (0.76, ws_t - 0.04, H), (0.76, yr + 0.02, H - 0.02)]
    hull("hardtop", top + mirror_x(top), "trim", 0.04)
    panel("windscreen", [(-0.66, ws_b + 0.055, belt + 0.07), (0.66, ws_b + 0.055, belt + 0.07), (0.66, ws_t + 0.055, 1.72),
                         (-0.66, ws_t + 0.055, 1.72)], "glass", 0.006)
    b_y = (cowl + yr) / 2 + 0.25
    for sx in (-1, 1):
        x = sx * 0.774
        def sq(y0, y1): return [(x, y0, 1.26), (x, y1, 1.26), (x, y1, H - 0.1), (x, y0, H - 0.1)]
        panel("glass_f", sq(b_y + 0.08, ws_t - 0.1), "glass", 0.006)
        if not two_door: panel("glass_r", sq(b_y - 0.72, b_y - 0.08), "glass", 0.006)
        panel("glass_q", sq(yr + 0.12, b_y - 0.8 if not two_door else b_y - 0.1), "glass", 0.006)
        # doors: seams, hinges, handles
        for y in ([cowl - 0.02, b_y, b_y - 0.78] if not two_door else [cowl - 0.02, b_y - 0.15]):
            box("seam", min(sx * tub_w, sx * (tub_w + 0.004)), max(sx * tub_w, sx * (tub_w + 0.004)), y - 0.005, y + 0.005, 0.66, belt, "trim")
        for y in ([cowl - 0.05, b_y - 0.03] if not two_door else [cowl - 0.05]):
            for z in (0.8, 1.08):
                box("hinge", min(sx * tub_w, sx * (tub_w + 0.025)), max(sx * tub_w, sx * (tub_w + 0.025)), y - 0.07, y, z, z + 0.06, "trim", 0.006)
        for y in ([b_y + 0.12, b_y - 0.66] if not two_door else [b_y - 0.05]):
            box("handle", min(sx * tub_w, sx * (tub_w + 0.03)), max(sx * tub_w, sx * (tub_w + 0.03)), y - 0.14, y, 1.05, 1.1, "trim", 0.01)
        box("rock_rail", min(sx * (tub_w - 0.05), sx * (tub_w + 0.07)), max(sx * (tub_w - 0.05), sx * (tub_w + 0.07)),
            ax[1] + wr + 0.14, ax[0] - wr - 0.14, 0.52, 0.62, "trim", 0.015)
        box("mirror_arm", min(sx * tub_w, sx * (tub_w + 0.12)), max(sx * tub_w, sx * (tub_w + 0.12)), cowl - 0.1, cowl - 0.06, 1.13, 1.16, "trim")
        box("mirror", min(sx * (tub_w + 0.08), sx * (tub_w + 0.22)), max(sx * (tub_w + 0.08), sx * (tub_w + 0.22)), cowl - 0.12, cowl - 0.05, 1.08, 1.24, "trim", 0.02)
        # taillamps: small vertical blocks on the rear corners
        box("taillamp", min(sx * (tub_w - 0.16), sx * (tub_w - 0.02)), max(sx * (tub_w - 0.16), sx * (tub_w - 0.02)), yr - 0.03, yr + 0.01, 0.82, 1.08, "tail", 0.01)
    # bumpers: black steel bars
    box("bumper_f", -hw + 0.05, hw - 0.05, yf + 0.04, yf + 0.22, 0.52, 0.72, "trim", 0.025)
    for sx in (-1, 1):
        box("tow_hook", sx * 0.42 - 0.03, sx * 0.42 + 0.03, yf + 0.2, yf + 0.27, 0.6, 0.66, "chrome", 0.01)
        cyl("fog", 0.04, 0.02, (sx * 0.62, yf + 0.225, 0.62), (math.pi / 2, 0, 0), "head", 16)
    box("bumper_r", -hw + 0.08, hw - 0.08, yr - 0.16, yr, 0.52, 0.72, "trim", 0.025)
    box("plate_r", -0.155, 0.155, yr - 0.02, yr - 0.005, 0.74, 0.86, "chrome")
    box("hitch", -0.04, 0.04, yr - 0.26, yr - 0.1, 0.46, 0.51, "trim", 0.01)
    # spare wheel on the tailgate
    cyl("spare", wr * 0.98, 0.25, (0, yr - 0.16, 1.02), (math.pi / 2, 0, 0), "trim", 32, 0.04)
    cyl("spare_rim", wr * 0.62, 0.04, (0, yr - 0.29, 1.02), (math.pi / 2, 0, 0), "chrome", 24, 0.01)
    cyl("spare_hub", wr * 0.2, 0.05, (0, yr - 0.31, 1.02), (math.pi / 2, 0, 0), "trim", 12)
    # underside, skid plate, frame
    box("under", -tub_w + 0.05, tub_w - 0.05, yr, yf, 0.42, 0.62, "trim")
    box("skid", -0.45, 0.45, yf - 0.6, yf + 0.04, 0.38, 0.46, "trim", 0.01)
    return dict(L=L, W=W, H=H, axles=ax, wr=wr, wz=wr, tyre_w=0.3)


def swerve_grand_convoy():
    """Swerve Grand Convoy, 2008-20 minivan style (fleet rank 7): boxy, long flat roof, short sloping nose, steep
    rear hatch, sliding rear door with its track along the quarter, chrome-framed mesh grille, swept lamps, tall
    vertical taillamps either side of the hatch."""
    L, W, H = 5.15, 1.95, 1.75
    p = dict(size=(L, W, H), belt=0.56, sill=0.30, tum=0.10, wr=0.35, axle=0.299, pillars=[-0.02, -0.27],
             top=[(0.5, 0.45), (0.47, 0.52), (0.38, 0.565), (0.31, 0.585), (0.14, 0.96), (0.09, 1.0), (-0.45, 0.99),
                  (-0.485, 0.9), (-0.5, 0.6)])
    REF[:] = [0.0, -0.2, 1.1]
    lofted("car_body", p)
    glasshouse(p, [-0.02, -0.27], ws_w=(0.76, 0.66), rw_w=(0.62, 0.6), rw=(0.05, 0.08), rw_z0=1.06)
    # front
    head = poly_round([(0.44, 0.78), (0.74, 0.72), (0.9, 0.78), (0.88, 0.88), (0.45, 0.9)], 0.035)
    both(lambda q: conform("lamp_bezel", q, "front", "chrome", 0.004, 0.02), poly_round([(0.43, 0.77), (0.75, 0.71), (0.915, 0.775), (0.895, 0.895), (0.44, 0.91)], 0.04))
    both(lambda q: conform("headlamp", q, "front", "head", 0.008, 0.02), head)
    both(lambda q: conform("lamp_inner", q, "front", "chrome", 0.012, 0.01), rrect(0.5, 0.79, 0.64, 0.87, 0.035))
    conform("grille_frame", poly_round([(-0.42, 0.66), (0.42, 0.66), (0.44, 0.9), (-0.44, 0.9)], 0.04), "front", "chrome", 0.008, 0.02)
    conform("grille_mesh", poly_round([(-0.37, 0.69), (0.37, 0.69), (0.39, 0.87), (-0.39, 0.87)], 0.03), "front", "trim", 0.011, 0.01)
    for z in np.arange(0.71, 0.86, 0.035):
        conform("mesh_bar", [(-0.37, z), (0.37, z), (0.37, z + 0.01), (-0.37, z + 0.01)], "front", "chrome", 0.012, 0.004, 0.05)
    hexbadge("front", 0.0, 0.78, 0.05)
    conform("intake", poly_round([(-0.55, 0.40), (0.55, 0.40), (0.5, 0.56), (-0.5, 0.56)], 0.05), "front", "trim", 0.006, 0.03)
    both(lambda q: conform("fog", q, "front", "head", 0.008, 0.02), rrect(0.66, 0.44, 0.78, 0.5, 0.03))
    conform("chin", rrect(-0.8, 0.30, 0.8, 0.36, 0.02), "front", "trim", 0.006, 0.02)
    # rear
    both(lambda q: conform("taillamp", q, "rear", "tail", 0.008, 0.02), poly_round([(0.64, 0.78), (0.86, 0.78), (0.84, 1.3), (0.67, 1.3)], 0.04))
    both(lambda q: conform("reverse", q, "rear", "head", 0.012, 0.01), rrect(0.69, 0.95, 0.82, 1.03, 0.02))
    conform("hatch_strip", rrect(-0.5, 0.92, 0.5, 0.95, 0.01), "rear", "chrome", 0.008, 0.015)
    hexbadge("rear", 0.0, 0.99, 0.04)
    conform("bumper_r", rrect(-0.85, 0.32, 0.85, 0.42, 0.02), "rear", "trim", 0.006, 0.02)
    plates(p, 0.0, 0.8, front=False)
    conform("wiper_r", [(-0.05, 1.22), (0.42, 1.36), (0.42, 1.375), (-0.05, 1.237)], "rear", "trim", 0.02, 0.01, 0.05)
    cyl("exhaust", 0.035, 0.16, (-0.6, -L / 2 + 0.12, 0.32), (math.pi / 2, 0, 0), "chrome", 14)
    side_basics(p, door_seams=[0.98, -0.02, -1.42], handles=[-0.0, -0.08], mirror_y=1.02, mirror_z=1.1)
    for sx, side in ((1, "right"), (-1, "left")):
        conform("slide_track", rrect(-2.2, 0.96, -1.42, 0.99, 0.01), side, "trim", 0.006, 0.01, 0.05)
        conform("cladding", rrect(-1.9, 0.36, 1.7, 0.47, 0.02), side, "trim", 0.006, 0.01, 0.05)
        conform("fuel", rrect(-1.98, 0.8, -1.8, 0.92, 0.02), side, "paint", 0.006, 0.01, 0.03) if sx < 0 else None
    for x in (-0.6, 0.6):
        box("roof_rail", x - 0.025, x + 0.025, -1.9, 0.6, H - 0.005, H + 0.04, "trim", 0.012)
    return dict(L=L, W=W, H=H, axles=(L * p["axle"], -L * p["axle"]), wr=p["wr"], wz=p["wr"], tyre_w=0.23)


def corvane_dutchess():
    """Corvane Dutchess, 2006-13 full-size front-drive sedan style (fleet rank 2): long, upright three-box with a
    tall rounded nose, wide swept headlamps, a narrow chrome upper grille over a chrome bar with the badge, a big
    lower intake, short high deck with wide corner taillamps and a chrome deck strip."""
    L, W, H = 5.09, 1.85, 1.48
    p = dict(size=(L, W, H), belt=0.62, sill=0.30, tum=0.17, wr=0.34, axle=0.276, pillars=[-0.07],
             top=[(0.5, 0.52), (0.48, 0.58), (0.33, 0.645), (0.22, 0.665), (0.05, 1.0), (-0.19, 1.0), (-0.32, 0.73),
                  (-0.46, 0.715), (-0.5, 0.63)])
    REF[:] = [0.0, 0.0, 1.0]
    lofted("car_body", p)
    glasshouse(p, [-0.07], ws_w=(0.72, 0.6), rw_w=(0.66, 0.56))
    # front: headlamps, grille, bar + badge, lower intake, fog lamps
    head = poly_round([(0.40, 0.745), (0.78, 0.715), (0.885, 0.76), (0.875, 0.84), (0.41, 0.855)], 0.03)
    both(lambda q: conform("headlamp", q, "front", "head", 0.008, 0.02), head)
    both(lambda q: conform("lamp_bezel", q, "front", "chrome", 0.004, 0.02), poly_round([(0.385, 0.735), (0.79, 0.703), (0.9, 0.755),
                                                                                       (0.89, 0.85), (0.395, 0.866)], 0.035))
    both(lambda q: conform("lamp_inner", q, "front", "chrome", 0.012, 0.01), rrect(0.47, 0.765, 0.63, 0.835, 0.03))
    conform("grille_surround", rrect(-0.36, 0.745, 0.36, 0.86, 0.03), "front", "chrome", 0.008, 0.02)
    conform("grille_mesh", rrect(-0.33, 0.765, 0.33, 0.84, 0.02), "front", "trim", 0.011, 0.01)
    for z in (0.785, 0.81):
        conform("grille_bar", [(-0.32, z), (0.32, z), (0.32, z + 0.008), (-0.32, z + 0.008)], "front", "chrome", 0.013, 0.004, 0.04)
    conform("bar", rrect(-0.42, 0.70, 0.42, 0.735, 0.012), "front", "chrome", 0.01, 0.02)
    hexbadge("front", 0.0, 0.80, 0.045)
    conform("intake", poly_round([(-0.5, 0.42), (0.5, 0.42), (0.44, 0.59), (-0.44, 0.59)], 0.04), "front", "trim", 0.006, 0.03)
    for z in (0.47, 0.53):
        conform("intake_bar", [(-0.46, z), (0.46, z), (0.46, z + 0.012), (-0.46, z + 0.012)], "front", "chrome", 0.01, 0.004, 0.04)
    both(lambda q: conform("fog", q, "front", "head", 0.008, 0.02), rrect(0.6, 0.44, 0.72, 0.51, 0.03))
    conform("chin", rrect(-0.75, 0.30, 0.75, 0.36, 0.02), "front", "trim", 0.006, 0.02)
    # rear: corner taillamps with round inners, reverse lamps, deck chrome, badge, plate, lower valance
    both(lambda q: conform("taillamp", q, "rear", "tail", 0.008, 0.02), rrect(0.40, 0.83, 0.875, 0.975, 0.045))
    for cx in (0.55, 0.74):
        both(lambda q: conform("tail_ring", q, "rear", "chrome", 0.012, 0.006, 0.02),
             [(cx + 0.05 * math.cos(math.radians(a)), 0.902 + 0.05 * math.sin(math.radians(a))) for a in range(0, 360, 30)])
    both(lambda q: conform("reverse", q, "rear", "head", 0.012, 0.01), rrect(0.42, 0.845, 0.49, 0.895, 0.012))
    conform("deck_strip", rrect(-0.38, 0.91, 0.38, 0.935, 0.01), "rear", "chrome", 0.008, 0.015)
    hexbadge("rear", 0.0, 0.98, 0.04)
    conform("valance", rrect(-0.8, 0.30, 0.8, 0.38, 0.02), "rear", "trim", 0.006, 0.02)
    plates(p, 0.0, 0.56, front=False)
    cyl("exhaust", 0.035, 0.16, (0.55, -L / 2 + 0.1, 0.31), (math.pi / 2, 0, 0), "chrome", 14)
    side_basics(p, door_seams=[0.86, -0.12, -0.98], handles=[-0.02, -0.85], mirror_y=0.92, mirror_z=1.0)
    # side marker reflectors + body-colour rub strip
    for sx, side in ((1, "right"), (-1, "left")):
        conform("rub", rrect(-1.5, 0.52, 1.6, 0.56, 0.02), side, "trim", 0.006, 0.01, 0.05)
        conform("marker_f", rrect(2.2, 0.62, 2.32, 0.65, 0.01), side, "tail", 0.006, 0.01)
        conform("marker_r", rrect(-2.38, 0.66, -2.26, 0.69, 0.01), side, "tail", 0.006, 0.01)
    return dict(L=L, W=W, H=H, axles=(L * p["axle"], -L * p["axle"]), wr=p["wr"], wz=p["wr"], tyre_w=0.23)


def halden_fairway():
    """Halden Fairway, 2006-12 mid-size front-drive sedan style (fleet rank 9): a crisp, wedgy three-box with a
    short overhang, the Halden three-bar chrome grille in a body-colour frame, swept angular headlamps that run back
    into the fenders, a black lower intake with round fogs, a short high deck and tall wraparound taillamps."""
    L, W, H = 4.83, 1.83, 1.45
    p = dict(size=(L, W, H), belt=0.64, sill=0.31, tum=0.15, wr=0.33, axle=0.282, pillars=[-0.06],
             top=[(0.5, 0.55), (0.47, 0.61), (0.32, 0.665), (0.2, 0.685), (0.04, 1.0), (-0.2, 0.99), (-0.33, 0.745),
                  (-0.46, 0.735), (-0.5, 0.65)])
    REF[:] = [0.0, 0.0, 1.0]
    lofted("car_body", p)
    glasshouse(p, [-0.06], ws_w=(0.72, 0.6), rw_w=(0.66, 0.56))
    head = poly_round([(0.42, 0.76), (0.78, 0.725), (0.84, 0.77), (0.82, 0.83), (0.44, 0.86)], 0.025)
    both(lambda q: conform("headlamp", q, "front", "head", 0.008, 0.02), head)
    both(lambda q: conform("lamp_bezel", q, "front", "trim", 0.004, 0.02), poly_round([(0.405, 0.75), (0.79, 0.713), (0.855, 0.765),
                                                                                    (0.835, 0.84), (0.425, 0.872)], 0.03))
    both(lambda q: conform("lamp_inner", q, "front", "chrome", 0.012, 0.01), rrect(0.5, 0.775, 0.64, 0.83, 0.025))
    conform("grille_frame", rrect(-0.38, 0.7, 0.38, 0.87, 0.03), "front", "trim", 0.008, 0.02)
    for z in (0.725, 0.78, 0.835):                         # the three Halden bars
        conform("grille_bar", rrect(-0.36, z - 0.016, 0.36, z + 0.016, 0.012), "front", "chrome", 0.014, 0.01, 0.03)
    conform("badge", [(0.055 * math.cos(math.radians(a)) * 1.7, 0.78 + 0.055 * math.sin(math.radians(a)) * 0.6) for a in range(0, 360, 30)],
            "front", "chrome", 0.02, 0.006, 0.02)
    conform("intake", poly_round([(-0.55, 0.40), (0.55, 0.40), (0.48, 0.6), (-0.48, 0.6)], 0.04), "front", "trim", 0.006, 0.03)
    for z in (0.46, 0.53):
        conform("intake_bar", [(-0.5, z), (0.5, z), (0.5, z + 0.012), (-0.5, z + 0.012)], "front", "trim", 0.011, 0.004, 0.04)
    both(lambda q: conform("fog", q, "front", "head", 0.008, 0.02),
         [(0.7 + 0.045 * math.cos(math.radians(a)), 0.48 + 0.045 * math.sin(math.radians(a))) for a in range(0, 360, 30)])
    conform("chin", rrect(-0.75, 0.31, 0.75, 0.37, 0.02), "front", "trim", 0.006, 0.02)
    both(lambda q: conform("taillamp", q, "rear", "tail", 0.008, 0.02), poly_round([(0.55, 0.79), (0.83, 0.8), (0.84, 0.97), (0.6, 0.975)], 0.03))
    both(lambda q: conform("tail_inner", q, "rear", "chrome", 0.012, 0.006), rrect(0.62, 0.84, 0.76, 0.86, 0.008))
    both(lambda q: conform("reverse", q, "rear", "head", 0.012, 0.01), rrect(0.62, 0.89, 0.7, 0.94, 0.01))
    conform("deck_strip", rrect(-0.5, 0.93, 0.5, 0.95, 0.008), "rear", "chrome", 0.008, 0.015)
    conform("badge_r", [(0.045 * math.cos(math.radians(a)) * 1.7, 0.985 + 0.045 * math.sin(math.radians(a)) * 0.6) for a in range(0, 360, 30)],
            "rear", "chrome", 0.012, 0.006, 0.02)
    conform("valance", rrect(-0.8, 0.31, 0.8, 0.39, 0.02), "rear", "trim", 0.006, 0.02)
    plates(p, 0.0, 0.6, front=False)
    cyl("exhaust", 0.03, 0.14, (0.5, -L / 2 + 0.09, 0.32), (math.pi / 2, 0, 0), "chrome", 14)
    side_basics(p, door_seams=[0.8, -0.14, -0.92], handles=[-0.03, -0.8], mirror_y=0.86, mirror_z=0.98)
    for sx, side in ((1, "right"), (-1, "left")):
        conform("rub", rrect(-1.4, 0.5, 1.5, 0.535, 0.015), side, "trim", 0.006, 0.01, 0.05)
    return dict(L=L, W=W, H=H, axles=(L * p["axle"], -L * p["axle"]), wr=p["wr"], wz=p["wr"], tyre_w=0.22)


def overmark_freedom():
    """Overmark Freedom, 2002-12 compact SUV style (fleet rank 10): a short, tall, upright box: short bonnet, steep
    windscreen, long flat roof with rails, near-vertical tail with a swing-out gate carrying the spare. Overmark family
    face: round lamps in the original slotted body-colour panel (no seven-slot grille). Black lower cladding."""
    L, W, H = 4.5, 1.82, 1.82
    p = dict(size=(L, W, H), belt=0.66, sill=0.36, tum=0.1, wr=0.36, axle=0.296, pillars=[-0.02, -0.3],
             top=[(0.5, 0.5), (0.47, 0.6), (0.3, 0.645), (0.2, 0.67), (0.07, 0.985), (-0.44, 1.0), (-0.485, 0.96), (-0.5, 0.6)])
    REF[:] = [0.0, 0.0, 1.2]
    lofted("car_body", p)
    glasshouse(p, [-0.02, -0.3], ws_w=(0.74, 0.66), rw_w=(0.66, 0.6))
    for sx in (-1, 1):                                       # round lamps in chrome rings
        conform("lamp_ring", [(sx * 0.5 + 0.105 * math.cos(math.radians(a)), 0.78 + 0.105 * math.sin(math.radians(a))) for a in range(0, 360, 20)],
                "front", "chrome", 0.008, 0.02)
        conform("lamp", [(sx * 0.5 + 0.085 * math.cos(math.radians(a)), 0.78 + 0.085 * math.sin(math.radians(a))) for a in range(0, 360, 20)],
                "front", "head", 0.014, 0.012)
        conform("park", rrect(sx * 0.5 - 0.06, 0.62, sx * 0.5 + 0.06, 0.66, 0.015), "front", "tail", 0.01, 0.01)
    for i in range(5):                                       # the original Overmark slots
        z = 0.64 + i * 0.05
        conform("slot", rrect(-0.3, z, 0.3, z + 0.028, 0.012), "front", "trim", 0.008, 0.01, 0.03)
    conform("badge", rrect(-0.06, 0.92, 0.06, 0.95, 0.01), "front", "chrome", 0.01, 0.01)
    conform("bumper_f", rrect(-0.88, 0.34, 0.88, 0.56, 0.04), "front", "trim", 0.01, 0.03)
    both(lambda q: conform("fog", q, "front", "head", 0.012, 0.01), [(0.68 + 0.04 * math.cos(math.radians(a)), 0.44 + 0.04 * math.sin(math.radians(a))) for a in range(0, 360, 30)])
    both(lambda q: conform("taillamp", q, "rear", "tail", 0.008, 0.02), rrect(0.68, 0.7, 0.84, 1.05, 0.03))
    conform("bumper_r", rrect(-0.88, 0.34, 0.88, 0.55, 0.04), "rear", "trim", 0.01, 0.03)
    conform("gate_handle", rrect(-0.12, 0.93, 0.12, 0.96, 0.01), "rear", "chrome", 0.01, 0.01)
    plates(p, 0.0, 0.6, front=False)
    yr = -L / 2
    cyl("spare", 0.34, 0.24, (0.0, yr - 0.1, 1.08), (math.pi / 2, 0, 0), "trim", 32, 0.04)      # spare on the swing gate
    cyl("spare_cover", 0.3, 0.03, (0.0, yr - 0.225, 1.08), (math.pi / 2, 0, 0), "trim", 32, 0.01)
    side_basics(p, door_seams=[0.62, -0.05, -0.82], handles=[0.0, -0.78], mirror_y=0.62, mirror_z=1.12)
    for sx, side in ((1, "right"), (-1, "left")):
        conform("cladding", rrect(-2.0, 0.36, 2.0, 0.5, 0.02), side, "trim", 0.008, 0.02, 0.05)
        box("roof_rail", min(sx * 0.66, sx * 0.72), max(sx * 0.66, sx * 0.72), -L / 2 + 0.35, 0.55, H - 0.01, H + 0.05, "trim", 0.015)
    return dict(L=L, W=W, H=H, axles=(L * p["axle"], -L * p["axle"]), wr=p["wr"], wz=p["wr"], tyre_w=0.24)


def overmark_ridgeback(years="11"):
    """Overmark Grand Ridgeback, mid-size SUV style (fleet ranks 11: 2011-21 and 12: 2005-10). 2011-21: smooth and
    wide, a raked tail and gently falling roof, slim squared lamps flanking the Overmark slotted panel in chrome,
    chrome window line. 2005-10: boxier, a near-vertical tail, upright squared lamps with round projectors, a taller
    body-colour slotted panel, black lower cladding. Both: the Overmark panel of horizontal slots (no vertical-slot grille)."""
    new = years == "11"
    L, W, H = (4.83, 1.94, 1.78) if new else (4.75, 1.86, 1.74)
    top = ([(0.5, 0.52), (0.47, 0.62), (0.3, 0.665), (0.18, 0.7), (0.05, 0.98), (-0.3, 0.985), (-0.44, 0.93), (-0.49, 0.8), (-0.5, 0.6)] if new else
           [(0.5, 0.52), (0.47, 0.62), (0.3, 0.66), (0.2, 0.69), (0.08, 0.985), (-0.42, 1.0), (-0.48, 0.95), (-0.5, 0.6)])
    p = dict(size=(L, W, H), belt=0.66, sill=0.34, tum=0.14 if new else 0.1, wr=0.37, axle=0.302, pillars=[-0.03, -0.3], top=top)
    REF[:] = [0.0, 0.0, 1.2]
    lofted("car_body", p)
    glasshouse(p, [-0.03, -0.3], ws_w=(0.74, 0.64), rw_w=(0.64 if new else 0.68, 0.58))
    if new:
        both(lambda q: conform("headlamp", q, "front", "head", 0.008, 0.02), poly_round([(0.42, 0.76), (0.82, 0.75), (0.84, 0.83), (0.43, 0.84)], 0.02))
        both(lambda q: conform("lamp_bezel", q, "front", "chrome", 0.004, 0.02), poly_round([(0.40, 0.745), (0.835, 0.737), (0.855, 0.843), (0.41, 0.852)], 0.025))
        conform("panel_frame", rrect(-0.36, 0.66, 0.36, 0.86, 0.03), "front", "chrome", 0.008, 0.02)
        for i in range(4):                                   # horizontal slots: the Overmark family panel (never vertical slots)
            z = 0.685 + i * 0.042
            conform("slot", rrect(-0.32, z, 0.32, z + 0.026, 0.012), "front", "trim", 0.012, 0.01)
        conform("intake", poly_round([(-0.6, 0.4), (0.6, 0.4), (0.55, 0.58), (-0.55, 0.58)], 0.04), "front", "trim", 0.006, 0.03)
        both(lambda q: conform("taillamp", q, "rear", "tail", 0.008, 0.02), poly_round([(0.5, 0.84), (0.84, 0.82), (0.85, 0.93), (0.52, 0.95)], 0.025))
        for sx, side in ((1, "right"), (-1, "left")):
            conform("dlo_chrome", rrect(-1.6, 0.995, 1.2, 1.01, 0.005), side, "chrome", 0.008, 0.01, 0.05)
    else:
        for sx in (-1, 1):
            conform("lamp_bezel", rrect(sx * 0.62 - 0.17, 0.7, sx * 0.62 + 0.17, 0.88, 0.03), "front", "chrome", 0.006, 0.02)
            conform("lamp", rrect(sx * 0.62 - 0.15, 0.715, sx * 0.62 + 0.15, 0.865, 0.025), "front", "head", 0.01, 0.015)
            for k in (-0.07, 0.07):
                conform("proj", [(sx * 0.62 + k + 0.04 * math.cos(math.radians(a)), 0.79 + 0.04 * math.sin(math.radians(a))) for a in range(0, 360, 30)],
                        "front", "chrome", 0.016, 0.008)
        for i in range(5):
            z = 0.67 + i * 0.042
            conform("slot", rrect(-0.3, z, 0.3, z + 0.026, 0.012), "front", "trim", 0.01, 0.01)
        conform("bumper_f", rrect(-0.9, 0.34, 0.9, 0.56, 0.04), "front", "trim", 0.008, 0.03)
        both(lambda q: conform("taillamp", q, "rear", "tail", 0.008, 0.02), rrect(0.66, 0.72, 0.84, 1.0, 0.03))
        conform("bumper_r", rrect(-0.9, 0.34, 0.9, 0.55, 0.04), "rear", "trim", 0.008, 0.03)
        for sx, side in ((1, "right"), (-1, "left")):
            conform("cladding", rrect(-2.0, 0.34, 2.0, 0.48, 0.02), side, "trim", 0.008, 0.02, 0.05)
    both(lambda q: conform("fog", q, "front", "head", 0.012, 0.01), [(0.7 + 0.04 * math.cos(math.radians(a)), 0.46 + 0.04 * math.sin(math.radians(a))) for a in range(0, 360, 30)])
    conform("badge", rrect(-0.06, 0.9, 0.06, 0.925, 0.01), "front", "chrome", 0.01, 0.01)
    conform("gate_chrome", rrect(-0.35, 0.86, 0.35, 0.88, 0.008), "rear", "chrome", 0.008, 0.015)
    plates(p, 0.0, 0.62, front=False)
    cyl("exhaust", 0.035, 0.14, (0.55, -L / 2 + 0.08, 0.34), (math.pi / 2, 0, 0), "chrome", 14)
    side_basics(p, door_seams=[0.68, -0.08, -0.86], handles=[-0.02, -0.82], mirror_y=0.66, mirror_z=1.12)
    for sx in (-1, 1):
        box("roof_rail", min(sx * 0.7, sx * 0.76), max(sx * 0.7, sx * 0.76), -L / 2 + 0.55, 0.45, H - 0.02, H + 0.04, "trim" if not new else "chrome", 0.015)
    return dict(L=L, W=W, H=H, axles=(L * p["axle"], -L * p["axle"]), wr=p["wr"], wz=p["wr"], tyre_w=0.25)


def bulward_haul_02():
    """Bulward Haul 1500, quad cab, 2002-08 style (fleet rank 13): the raised-bonnet big-rig nose, trapezoid mesh
    grille in a heavy chrome surround, big upright lamps, painted bumper caps, tube steps."""
    return pickup(dict(L=5.79, W=2.01, H=1.92, axle=0.3, belt=1.32, cowl=1.24, cab_r=-0.79, nose_in=0.2,
                       hood_drop=-0.02, dome=0.06, rake=0.62, flare_sq=0.5, flare_w=0.04, b_y=0.23, steps="tube",
                       tail=(0.16, 0.8)), haul02_front, haul_rear)


def corvane_drifter():
    """Corvane Drifter, 2011-16 compact sedan style (fleet rank 14): small, smooth and tall-tailed: a coupe-like
    roof falling to a short high deck, a split grille (slim upper bar with the Corvane badge over a wide lower
    intake), long swept lamps, wraparound taillamps."""
    L, W, H = 4.6, 1.8, 1.48
    p = dict(size=(L, W, H), belt=0.66, sill=0.31, tum=0.16, wr=0.32, axle=0.288, pillars=[-0.07],
             top=[(0.5, 0.56), (0.47, 0.62), (0.33, 0.67), (0.22, 0.69), (0.07, 1.0), (-0.21, 0.98), (-0.36, 0.77),
                  (-0.47, 0.75), (-0.5, 0.66)])
    REF[:] = [0.0, 0.0, 1.0]
    lofted("car_body", p)
    glasshouse(p, [-0.07], ws_w=(0.72, 0.6), rw_w=(0.64, 0.54))
    both(lambda q: conform("headlamp", q, "front", "head", 0.008, 0.02), poly_round([(0.36, 0.78), (0.8, 0.74), (0.84, 0.79), (0.78, 0.84), (0.38, 0.86)], 0.025))
    both(lambda q: conform("lamp_bezel", q, "front", "trim", 0.004, 0.02), poly_round([(0.345, 0.77), (0.81, 0.73), (0.855, 0.79), (0.79, 0.852), (0.365, 0.872)], 0.03))
    conform("upper_grille", rrect(-0.3, 0.77, 0.3, 0.85, 0.02), "front", "trim", 0.008, 0.02)
    conform("upper_bar", rrect(-0.3, 0.8, 0.3, 0.82, 0.008), "front", "chrome", 0.012, 0.01)
    conform("badge_bar", rrect(-0.09, 0.79, 0.09, 0.83, 0.01), "front", "chrome", 0.016, 0.008)
    conform("intake", poly_round([(-0.5, 0.42), (0.5, 0.42), (0.44, 0.7), (-0.44, 0.7)], 0.05), "front", "trim", 0.006, 0.03)
    conform("intake_bar", rrect(-0.44, 0.58, 0.44, 0.595, 0.006), "front", "chrome", 0.011, 0.006, 0.04)
    both(lambda q: conform("fog", q, "front", "head", 0.012, 0.01), rrect(0.62, 0.45, 0.74, 0.5, 0.02))
    conform("chin", rrect(-0.75, 0.31, 0.75, 0.37, 0.02), "front", "trim", 0.006, 0.02)
    both(lambda q: conform("taillamp", q, "rear", "tail", 0.008, 0.02), poly_round([(0.46, 0.86), (0.84, 0.82), (0.85, 0.93), (0.48, 0.97)], 0.025))
    both(lambda q: conform("tail_ring", q, "rear", "chrome", 0.012, 0.006),
         [(0.7 + 0.035 * math.cos(math.radians(a)), 0.89 + 0.035 * math.sin(math.radians(a))) for a in range(0, 360, 30)])
    conform("deck_badge", rrect(-0.07, 0.9, 0.07, 0.94, 0.01), "rear", "chrome", 0.01, 0.01)
    conform("valance", rrect(-0.8, 0.31, 0.8, 0.4, 0.02), "rear", "trim", 0.006, 0.02)
    plates(p, 0.0, 0.62, front=False)
    side_basics(p, door_seams=[0.74, -0.14, -0.86], handles=[-0.04, -0.76], mirror_y=0.8, mirror_z=0.98)
    return dict(L=L, W=W, H=H, axles=(L * p["axle"], -L * p["axle"]), wr=p["wr"], wz=p["wr"], tyre_w=0.21)


def haul_front(c):
    """Bulward Haul 1500 (2009-18 style): the 'big-rig' look: a tall, wide chrome grille stepped forward of the nose,
    split by four slim horizontal bars and one centre bar carrying a chevron badge (an original design: no crosshair),
    big squared lamp pods with two round projectors each, a two-tier chrome bumper with a black lower lip."""
    hw, yf, nose, belt = c["hw"], c["yf"], c["nose"], c["belt"]
    gy = nose + 0.06
    gx = 0.56
    box("grille_back", -gx, gx, nose - 0.05, gy - 0.01, 0.72, belt - 0.02, "trim")
    for zc in (0.80, 0.90, 1.10, 1.20):                    # slim bars
        box("bar", -gx + 0.03, gx - 0.03, gy - 0.025, gy + 0.005, zc - 0.012, zc + 0.012, "chrome", 0.006, 2)
    box("centre_bar", -gx + 0.02, gx - 0.02, nose - 0.02, gy + 0.03, 0.965, 1.035, "chrome", 0.02, 3)
    for sx in (-1, 1):
        box("surround", sx * gx - 0.06, sx * gx + 0.06, nose - 0.03, gy + 0.04, 0.70, belt + 0.01, "chrome", 0.035)
    box("surround_top", -gx - 0.06, gx + 0.06, nose - 0.03, gy + 0.04, belt - 0.06, belt + 0.02, "chrome", 0.035)
    box("surround_bot", -gx - 0.06, gx + 0.06, nose - 0.03, gy + 0.04, 0.70, 0.76, "chrome", 0.035)
    for sx in (-1, 1):                                       # chevron badge: two angled chrome slabs meeting at the centre
        ch = [(0, gy + 0.035, 1.03), (0, gy + 0.035, 0.98), (sx * 0.12, gy + 0.035, 1.05), (sx * 0.12, gy + 0.035, 1.0)]
        ch += [(x, y + 0.03, z) for x, y, z in ch]
        hull("badge_chev", ch, "chrome", 0.006)
    for sx in (-1, 1):
        xi, xo = sx * (gx + 0.08), sx * (hw - 0.02)
        lo, hi = min(xi, xo), max(xi, xo)
        box("lamp_house", lo, hi, nose - 0.06, nose + 0.025, 0.90, belt - 0.03, "trim", 0.02)
        box("lamp_lens", lo + 0.015, hi - 0.015, nose + 0.02, nose + 0.035, 0.92, belt - 0.05, "head", 0.012)
        for k in (0.33, 0.7):
            xc = xi + (xo - xi) * k
            cyl("projector", 0.065, 0.03, (xc, nose + 0.04, 1.05), (math.pi / 2, 0, 0), "chrome", 24)
            cyl("projector_lens", 0.045, 0.02, (xc, nose + 0.058, 1.05), (math.pi / 2, 0, 0), "head", 24)
        box("amber", min(xo - sx * 0.12, xo - sx * 0.02), max(xo - sx * 0.12, xo - sx * 0.02), nose + 0.03, nose + 0.04, 0.93, 0.97, "tail")
    fb = [(hw - 0.02, yf - 0.16, 0.56), (hw - 0.02, yf - 0.16, 0.80), (hw - 0.12, yf + 0.01, 0.58), (hw - 0.12, yf, 0.78)]
    hull("bumper_f", fb + mirror_x(fb), "chrome", 0.04)
    box("bumper_step", -hw + 0.22, hw - 0.22, yf - 0.03, yf + 0.03, 0.66, 0.69, "chrome", 0.01)
    ad = [(hw - 0.08, yf - 0.2, 0.37), (hw - 0.15, yf - 0.06, 0.39), (hw - 0.08, yf - 0.2, 0.57), (hw - 0.15, yf - 0.03, 0.57)]
    hull("valance", ad + mirror_x(ad), "trim", 0.02)
    for sx in (-1, 1):
        box("fog_bezel", sx * 0.68 - 0.08, sx * 0.68 + 0.08, yf - 0.06, yf - 0.02, 0.44, 0.52, "trim", 0.012)
        cyl("fog", 0.035, 0.02, (sx * 0.68, yf - 0.018, 0.48), (math.pi / 2, 0, 0), "head", 20)
        box("tow_hook", sx * 0.4 - 0.03, sx * 0.4 + 0.03, yf - 0.1, yf + 0.02, 0.4, 0.45, "trim", 0.01)


def haul02_front(c):
    """Bulward Haul 1500 (2002-08 style): the first 'big-rig' nose: a tall trapezoid grille (wide at the top,
    narrower at the bottom) in a heavy chrome surround filled with dark mesh and one chrome centre bar carrying the
    chevron, big upright lamps with rounded outer corners, painted bumper caps."""
    hw, yf, nose, belt = c["hw"], c["yf"], c["nose"], c["belt"]
    gy = nose + 0.05
    tr = [(-0.56, belt - 0.02), (0.56, belt - 0.02), (0.46, 0.74), (-0.46, 0.74)]
    g = [(x, nose - 0.04, z) for x, z in tr] + [(x * 0.96, gy, z) for x, z in tr]
    hull("grille_mesh", g, "trim", 0.01)
    for sx in (-1, 1):                                       # heavy surround: two slanted side bars and top/bottom
        sb = [(sx * 0.56, nose - 0.03, belt + 0.01), (sx * 0.64, nose - 0.03, belt + 0.01), (sx * 0.46, nose - 0.03, 0.71), (sx * 0.54, nose - 0.03, 0.71)]
        sb += [(x, gy + 0.035, z) for x, y, z in sb]
        hull("surround", sb, "chrome", 0.02)
    box("surround_top", -0.64, 0.64, nose - 0.03, gy + 0.035, belt - 0.05, belt + 0.02, "chrome", 0.03)
    box("surround_bot", -0.54, 0.54, nose - 0.03, gy + 0.035, 0.71, 0.77, "chrome", 0.03)
    box("centre_bar", -0.55, 0.55, nose - 0.02, gy + 0.03, 0.98, 1.04, "chrome", 0.02, 3)
    for sx in (-1, 1):
        ch = [(0, gy + 0.035, 1.03), (0, gy + 0.035, 0.985), (sx * 0.11, gy + 0.035, 1.05), (sx * 0.11, gy + 0.035, 1.005)]
        ch += [(x, y + 0.03, z) for x, y, z in ch]
        hull("badge_chev", ch, "chrome", 0.006)
        xi, xo = sx * 0.67, sx * (hw - 0.03)
        lo, hi = min(xi, xo), max(xi, xo)
        box("lamp_house", lo, hi, nose - 0.06, nose + 0.025, 0.84, belt - 0.02, "chrome", 0.04)
        box("lamp_lens", lo + 0.02, hi - 0.02, nose + 0.02, nose + 0.035, 0.86, belt - 0.04, "head", 0.035)
        box("amber", lo + 0.03, hi - 0.03, nose + 0.035, nose + 0.04, 0.86, 0.9, "tail", 0.01)
    fb = [(hw - 0.02, yf - 0.16, 0.52), (hw - 0.02, yf - 0.16, 0.78), (hw - 0.12, yf + 0.01, 0.54), (hw - 0.12, yf, 0.76)]
    hull("bumper_f", fb + mirror_x(fb), "chrome", 0.04)
    for sx in (-1, 1):
        box("bumper_cap", min(sx * (hw - 0.3), sx * (hw - 0.02)), max(sx * (hw - 0.3), sx * (hw - 0.02)), yf - 0.2, yf - 0.04, 0.52, 0.78, "paint", 0.03)
        cyl("fog", 0.04, 0.02, (sx * 0.6, yf + 0.012, 0.6), (math.pi / 2, 0, 0), "head", 20)
    ad = [(hw - 0.1, yf - 0.2, 0.38), (hw - 0.16, yf - 0.06, 0.4), (hw - 0.1, yf - 0.2, 0.53), (hw - 0.16, yf - 0.04, 0.53)]
    hull("valance", ad + mirror_x(ad), "trim", 0.02)


def haul_rear(c):
    """tall tailgate with a chrome handle pod and a recessed name panel"""
    box("gate_handle", -0.14, 0.14, c["yr"] - 0.025, c["yr"] + 0.01, c["belt"] - 0.16, c["belt"] - 0.08, "chrome", 0.01)


def bulward_haul():
    """Bulward Haul 1500, crew cab, 2009-18 style (fleet rank 8): the tallest bonnet of the full-size trucks, a raised
    centre power dome with the fender tops dropped below it, big chrome grille stepped forward, square lamp pods,
    squared arches with slim flares, side steps."""
    return pickup(dict(L=5.82, W=2.02, H=1.96, axle=0.3076, belt=1.34, cowl=1.27, cab_r=-0.79, nose_in=0.2,
                       hood_drop=-0.03, dome=0.075, rake=0.6, flare_sq=0.8, flare_w=0.05, b_y=0.24, steps="board",
                       tail=(0.16, 0.80)), haul_front, haul_rear)


MODELS = {"corvane_stockman": corvane_stockman, "corvane_dutchess": corvane_dutchess, "halden_workhorse": halden_workhorse, "halden_workhorse_04": halden_workhorse_04, "corvane_stockman_99": corvane_stockman_99, "overmark_trailhand": overmark_trailhand, "swerve_grand_convoy": swerve_grand_convoy, "bulward_haul": bulward_haul, "halden_fairway": halden_fairway, "overmark_freedom": overmark_freedom, "overmark_ridgeback": overmark_ridgeback, "overmark_ridgeback_05": lambda: overmark_ridgeback("05"), "bulward_haul_02": bulward_haul_02, "corvane_drifter": corvane_drifter}
# which toledo_fleet.json ranks each model stands in for (same make/model/generation)
RANKS = {"corvane_stockman": [1], "corvane_dutchess": [2], "halden_workhorse": [3], "halden_workhorse_04": [4], "corvane_stockman_99": [5], "overmark_trailhand": [6], "swerve_grand_convoy": [7], "bulward_haul": [8], "halden_fairway": [9], "overmark_freedom": [10], "overmark_ridgeback": [11], "overmark_ridgeback_05": [12], "bulward_haul_02": [13], "corvane_drifter": [14]}


def write_manifest(info):
    """assets/models/fleet/fleet_models.json: what traffic.gd needs to spawn each built model at its real share."""
    import json, os
    root = os.path.dirname(os.path.abspath(OUT.rstrip("/")))
    fleet = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "source_data", "toledo_fleet.json")))["vehicles"]
    first = [v for v in fleet if v["rank"] == RANKS[MODEL][0]][0]
    path = os.path.join(OUT, "fleet_models.json")
    man = json.load(open(path)) if os.path.exists(path) else {"_doc": "Built Toledo fleet models (tools/blender/fleet_cars.py). "
          "size = [L, W, H] m; axle = axle distance from centre / L; wr = wheel radius m; ranks = toledo_fleet.json ranks covered.",
          "models": []}
    man["models"] = [m for m in man["models"] if m["id"] != MODEL]
    man["models"].append({"id": MODEL, "glb": "fleet/car_" + MODEL, "make": first["parody_make"], "model": first["parody_model"],
                          "family": first["body"], "years": first["years"], "ranks": RANKS[MODEL],
                          "size": [round(info["L"], 3), round(info["W"], 3), round(info["H"], 3)],
                          "axle": round(info["axles"][0] / info["L"], 4), "wr": info["wr"]})
    man["models"].sort(key=lambda m: m["ranks"][0])
    json.dump(man, open(path, "w"), indent=1)


def make_wheel(c, r, w, sx):
    """Preview wheel: tyre + chrome-clad steel/alloy face (the game uses its own WheelMesh)."""
    t = cyl("tyre", r, w, c, (0, math.pi / 2, 0), "trim", 40, 0.04, keep=False); PREVIEW_ONLY.append(t)
    face = Vector(c) + Vector((sx * (w / 2 - 0.02), 0, 0))
    rim = cyl("rim", r * 0.66, 0.04, tuple(face), (0, math.pi / 2, 0), "rim", 32, 0.01, keep=False); PREVIEW_ONLY.append(rim)
    hub = cyl("hub", r * 0.2, 0.06, tuple(face + Vector((sx * 0.02, 0, 0))), (0, math.pi / 2, 0), "chrome", 16, keep=False)
    PREVIEW_ONLY.append(hub)
    dish = cyl("dish", r * 0.5, 0.045, tuple(face - Vector((sx * 0.004, 0, 0))), (0, math.pi / 2, 0), "trim", 24, keep=False)
    PREVIEW_ONLY.append(dish)


def render_preview(path, info):
    from PIL import Image
    sc = bpy.context.scene; sc.render.engine = "BLENDER_EEVEE"
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.62, 0.68, 0.76, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    for nm, rot, e in (("key", (50, 0, 40), 3.4), ("fill", (70, 0, -70), 1.0), ("rim", (60, 0, 180), 1.6)):
        ld = bpy.data.lights.new(nm, "SUN"); ld.energy = e; ld.angle = math.radians(6)
        lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo)
        lo.rotation_euler = [math.radians(x) for x in rot]
    g = box("ground", -12, 12, -12, 12, -0.02, 0.0, None, keep=False)
    g.data.materials.append(mat("asphalt", (0.16, 0.16, 0.17), 0, 0.9))
    shots = []
    for i, (ang, el) in enumerate(((35, 12), (150, 12), (90, 4), (0, 6))):
        cd = bpy.data.cameras.new("c"); cd.lens = 50; c = bpy.data.objects.new("c", cd); sc.collection.objects.link(c)
        r = 9.5; a = math.radians(ang); e = math.radians(el)
        tgt = Vector((0, 0, 0.95))
        c.location = tgt + Vector((r * math.sin(a) * math.cos(e), r * math.cos(a) * math.cos(e), r * math.sin(e)))
        c.rotation_euler = (tgt - c.location).to_track_quat("-Z", "Y").to_euler()
        sc.camera = c; sc.render.resolution_x, sc.render.resolution_y = 900, 600
        fp = path.replace(".png", "_%d.png" % i); sc.render.filepath = fp
        bpy.ops.render.render(write_still=True); shots.append(fp)
    ims = [Image.open(f) for f in shots]
    out = Image.new("RGB", (ims[0].width * 2, ims[0].height * 2))
    for k, im in enumerate(ims): out.paste(im, ((k % 2) * im.width, (k // 2) * im.height))
    out.save(path); print("preview", path)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    paint = hexc(OPT.get("paint", "#8a1414"))
    M.update({"paint": mat("paint", paint, 0.35, 0.28), "glass": mat("glass", (0.02, 0.025, 0.03), 0.4, 0.05),
              "trim": mat("trim", (0.035, 0.035, 0.04), 0.0, 0.75), "chrome": mat("chrome", (0.75, 0.76, 0.78), 1.0, 0.12),
              "head": mat("head", (0.9, 0.9, 0.88), 0.0, 0.08, emit=(1, 0.96, 0.88), es=0.3),
              "rim": mat("rim", (0.55, 0.56, 0.58), 0.6, 0.35),
              "tail": mat("tail", (0.55, 0.02, 0.02), 0.0, 0.15, emit=(1, 0.05, 0.02), es=0.4)})
    info = MODELS[MODEL]()
    for o in PARTS:
        o.select_set(False)
    # join exported parts
    bpy.ops.object.select_all(action="DESELECT")
    for o in PARTS: o.select_set(True)
    body = PARTS[0]; bpy.context.view_layer.objects.active = body
    bpy.ops.object.join(); body.name = "car_" + MODEL
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35))
    tris = sum(len(f.vertices) - 2 for f in body.data.polygons)
    bpy.ops.object.select_all(action="DESELECT"); body.select_set(True)
    out = "%s/car_%s.glb" % (OUT, MODEL)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True)
    print("built %s %d tris -> %s" % (MODEL, tris, out))
    if "assets/models/fleet" in OUT: write_manifest(info)
    if OPT.get("preview"):
        for y in info["axles"]:
            for sx in (-1, 1):
                make_wheel((sx * (info["W"] / 2 - 0.12), y, info["wz"]), info["wr"], info["tyre_w"], sx)
        render_preview(OPT["preview"], info)


main()
