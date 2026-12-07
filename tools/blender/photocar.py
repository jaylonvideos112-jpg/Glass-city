"""Photoreal car builder (owner, 2026-12-06: "Let's do the cars now"; the earlier fleet_cars.py models were paused on
2026-12-01 as not good enough). Parody makes and models only (tools/pipeline/fleet_names.py), never real badges.

A car is a parameter set (SPECS): side silhouette (top / belt / bottom lines along the length), plan width, wheelbase,
tyre size, greenhouse and lamp shapes. The body is one smooth surface lofted through ~220 cross-sections (each a
resampled spline from the rocker over the shoulder and greenhouse to the roof centre), mirrored, with wheel arches cut
by booleans and black wheel-house liners behind them. Detail parts are 2D outlines (side or front / rear view)
projected onto that surface: side glass (with the body cut away behind it and a black rubber / trim ring), shut-line
grooves, lamps (clear lens over a chrome reflector), grille, badges-free trim; plus mirrors, handles, plates, wheels
(tyre with sidewall bulge and tread, alloy rim, brake disc) and a simple interior seen through the glass.
Car paint: base colour + metallic flake normal + clear coat; grime by model year.

usage: bpyenv/bin/python tools/blender/photocar.py -- MODEL OUT.glb [preview=PNG] [paint=#rrggbb] [year=2010]"""
import bpy, bmesh, math, sys, os, random
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree


# ------------------------------------------------------------------ small helpers
def lerp(a, b, t): return a + (b - a) * t
def sstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t)


def interp(pts, s):
    """piecewise-smooth interpolation through (s, v) key points (monotone cubic, no overshoot)"""
    if s <= pts[0][0]: return pts[0][1]
    if s >= pts[-1][0]: return pts[-1][1]
    for i in range(len(pts) - 1):
        (s0, v0), (s1, v1) = pts[i], pts[i + 1]
        if s0 <= s <= s1:
            t = (s - s0) / (s1 - s0)
            # tangents (finite differences, clamped for monotone pieces)
            def tan(k):
                if k <= 0: return (pts[1][1] - pts[0][1]) / (pts[1][0] - pts[0][0])
                if k >= len(pts) - 1: return (pts[-1][1] - pts[-2][1]) / (pts[-1][0] - pts[-2][0])
                d0 = (pts[k][1] - pts[k - 1][1]) / (pts[k][0] - pts[k - 1][0]); d1 = (pts[k + 1][1] - pts[k][1]) / (pts[k + 1][0] - pts[k][0])
                return 0.0 if d0 * d1 <= 0 else 2 / (1 / d0 + 1 / d1)
            m0, m1 = tan(i) * (s1 - s0), tan(i + 1) * (s1 - s0)
            h00, h10, h01, h11 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
            return h00 * v0 + h10 * m0 + h01 * v1 + h11 * m1
    return pts[-1][1]


def catmull(points, sub=6):
    """open Catmull-Rom through 2D points -> dense polyline"""
    out = []; P = [points[0]] + points + [points[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(sub):
            t = k / sub; t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in range(2)))
    out.append(points[-1]); return out


def resample(poly, n):
    d = [0.0]
    for i in range(1, len(poly)): d.append(d[-1] + math.dist(poly[i - 1], poly[i]))
    if d[-1] < 1e-6: return [poly[0]] * n
    out = []; j = 0
    for k in range(n):
        t = d[-1] * k / (n - 1)
        while j < len(d) - 2 and d[j + 1] < t: j += 1
        f = (t - d[j]) / max(d[j + 1] - d[j], 1e-9)
        out.append((lerp(poly[j][0], poly[j + 1][0], f), lerp(poly[j][1], poly[j + 1][1], f)))
    return out


# ------------------------------------------------------------------ the models (parody makes, real-world segment proportions)
SPECS = {
    # Halden Fairway: 2006-12 mid-size front-drive sedan style (fleet rank 9). 4.83 x 1.83 x 1.45 m, wheelbase 2.73 m,
    # 225/50R17 (tyre 0.67 m). Wedgy three-box: long hood, fast windscreen, short high deck.
    "halden_fairway": dict(
        L=4.83, W=1.83, front_oh=0.96, wb=2.73, tyre_r=0.338, rim_r=0.229, tyre_w=0.225, track_in=0.13,
        top=[(0, 0.57), (0.035, 0.67), (0.16, 0.76), (0.6, 0.84), (1.15, 0.92), (1.50, 0.975), (1.75, 1.10), (2.05, 1.32),
             (2.35, 1.435), (2.75, 1.45), (3.15, 1.43), (3.55, 1.30), (3.92, 1.10), (4.05, 1.075), (4.55, 1.07), (4.76, 1.06), (4.805, 1.035), (4.825, 0.98), (4.83, 0.93)],
        belt=[(0, 0.58), (0.3, 0.76), (1.5, 0.94), (2.4, 0.985), (3.9, 1.04), (4.6, 1.035), (4.83, 0.92)],
        bot=[(0, 0.28), (0.12, 0.20), (0.5, 0.165), (4.35, 0.165), (4.7, 0.25), (4.83, 0.34)],
        plan_p=(6.5, 11.0),            # plan superellipse exponents (front, rear): rounder nose, squarer tail
        roof_w=0.735,                 # roof edge half width as a share of the body
        cowl=1.50, deck=3.92,         # where the windscreen and the rear screen meet the body
        dlo=[(1.78, 1.00), (2.10, 1.31), (2.40, 1.395), (3.25, 1.375), (3.62, 1.17), (3.72, 1.03)],   # side glass outline (s, z), top run
        b_pillar=2.78, c_pillar_w=0.10,
    ),
    # Corvane Stockman 1500: 2007-13 full-size crew-cab pickup style, short bed (fleet rank 1). 5.84 x 2.03 x 1.88 m,
    # wheelbase 3.65 m, 265/70R17 (tyre 0.79 m). Tall flat nose, upright two-tier chrome grille with a body-height bar,
    # stacked square lamps, crew cab with a near-vertical back, separate bed with vertical tail lamps on the corners.
    "corvane_stockman": dict(
        type="pickup", L=5.84, W=2.03, front_oh=0.93, wb=3.65, tyre_r=0.392, rim_r=0.216, tyre_w=0.265, track_in=0.13,
        cab_len=3.80, bed_gap=0.05,
        top=[(0, 0.98), (0.03, 1.17), (0.10, 1.265), (0.5, 1.30), (1.1, 1.315), (1.50, 1.335), (1.72, 1.50), (2.0, 1.76), (2.25, 1.865),
             (2.6, 1.885), (3.50, 1.88), (3.70, 1.865), (3.77, 1.80), (3.80, 1.45)],
        belt=[(0, 0.97), (0.15, 1.24), (1.5, 1.30), (2.0, 1.33), (3.8, 1.345)],
        bot=[(0, 0.44), (0.12, 0.42), (0.45, 0.50), (3.8, 0.52)],
        plan_p=(9.0, 16.0), roof_w=0.82, cowl=1.50, deck=3.78, flare=0.028, crease_dz=0.16,
        dlo=[(1.80, 1.37), (2.10, 1.74), (2.32, 1.81), (3.52, 1.81), (3.66, 1.76), (3.67, 1.37)], b_pillar=2.79,
        bed=dict(top=[(0, 1.34), (1.99, 1.34)], belt=[(0, 1.30), (1.99, 1.30)], bot=[(0, 0.56), (1.99, 0.60)], plan_p=(16.0, 14.0), roof_w=0.9),
        ws_half=0.80, mirror_s=1.95, mirror_scale=1.45, mirror_tall=1.5, floor=0.66, dash_z=1.22, dash_s=1.86, seat_f=2.55, seat_r=3.35, wheel_y=0.42,
        plate_f=0.60, plate_r=0.52, details="pickup", plate="GLC 2290",
    ),
}


# ------------------------------------------------------------------ body
def body_surface(S, M=230, N=40):
    L, W = S["L"], S["W"]; pf, pr = S["plan_p"]
    stations = [L * (1 - math.cos(math.pi * k / (M - 1))) / 2 for k in range(M)]
    rows = []
    for s in stations:
        t = (s - L / 2) / (L / 2); p = pf if t < 0 else pr
        w = (W / 2) * max(0.0, 1 - abs(t) ** p) ** (1 / p)
        top, zb = interp(S["top"], s), interp(S["bot"], s)
        belt = min(interp(S["belt"], s), top - 0.035)
        u = top - belt; g = sstep(0.03, 0.16, u)                # 0 on hood / deck, 1 along the greenhouse
        wr = w * S["roof_w"]
        zm = zb + 0.45 * (belt - zb)
        # fender flares: the lower body swells a little round each wheel (sculpted wheel arches)
        sf, sr = S["front_oh"] - S.get("s0", 0.0), S["front_oh"] + S["wb"] - S.get("s0", 0.0)
        fl = 1 + S.get("flare", 0.02) * (math.exp(-((s - sf) / 0.55) ** 2) + math.exp(-((s - sr) / 0.55) ** 2))
        zc = belt - S.get("crease_dz", 0.11)            # a character line along the side, just above the door handles
        low = [(0.0, zb), (0.80 * w, zb), (0.965 * w * fl, zb + 0.045), (w * 0.992 * fl, zb + min(0.17, 0.33 * (belt - zb))), (w * fl, zm),
               (w * 1.002 * min(fl, 1.004), zc - 0.025), (w * 0.993, zc + 0.022), (0.976 * w, belt - 0.025), (0.962 * w, belt)]
        hood = [(0.915 * w, lerp(belt, top, 0.45)), (0.62 * w, lerp(belt, top, 0.86)), (0.32 * w, lerp(belt, top, 0.97)), (0.12 * w, top - 0.002), (0.0, top)]
        gh = [(0.905 * w, belt + 0.03), (lerp(0.90 * w, wr, 0.55), belt + 0.55 * u), (wr, top - 0.045), (wr * 0.62, top - 0.008), (0.0, top)]
        up = [(lerp(a[0], b[0], g), lerp(a[1], b[1], g)) for a, b in zip(hood, gh)]
        sec = catmull(low + up, 7)      # fixed points per key segment: row j means the same feature on every section
        rows.append([(s, y, z) for y, z in sec])
    return rows


def mesh_from_rows(name, rows, front_x):
    """rows of (s, y, z) -> mirrored quad mesh, car frame: x forward (front at +front_x), y left, z up"""
    bm = bmesh.new(); M, N = len(rows), len(rows[0])
    V = [[bm.verts.new((front_x - s, y, z)) for (s, y, z) in r] for r in rows]
    for i in range(M - 1):
        for j in range(N - 1):
            q = (V[i][j], V[i + 1][j], V[i + 1][j + 1], V[i][j + 1])
            if len({v.co.to_tuple(5) for v in q}) >= 3:
                try: bm.faces.new(q)
                except ValueError: pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    mm = ob.modifiers.new("mirror", "MIRROR"); mm.use_axis = (False, True, False); mm.use_clip = True; mm.merge_threshold = 1e-4
    apply_all(ob)
    return ob


def apply_all(ob):
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        with bpy.context.temp_override(object=ob, active_object=ob): bpy.ops.object.modifier_apply(modifier=m.name)


def outward(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free()
    # the shell is open underneath: make sure the roof points up
    top = max(ob.data.polygons, key=lambda p: p.center.z)
    if top.normal.z < 0:
        bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.reverse_faces(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free()


def smooth(ob, angle=35):
    for p in ob.data.polygons: p.use_smooth = True
    try:
        with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], selected_editable_objects=[ob]):
            bpy.ops.object.shade_auto_smooth(angle=math.radians(angle))
    except Exception:
        pass


def liners(S, xf, xr):
    """black wheel-house liners behind the arch openings, so the hollow shell never shows"""
    R = S["tyre_r"] + 0.06; obs = []
    for x in (xf, xr):
        for sgn in (-1, 1):
            bm = bmesh.new(); segs = 48; yo, yi = sgn * (S["W"] / 2 - 0.04), sgn * (S["W"] / 2 - 0.36)
            ring = []
            for k in range(segs + 1):
                a = math.pi * (0.02 + 0.96 * k / segs)        # the upper arc only (nothing hangs below the body)
                ring.append((x + R * math.cos(a), S["tyre_r"] + 0.03 + R * math.sin(a)))
            vo = [bm.verts.new((px, yo, pz)) for px, pz in ring]; vi = [bm.verts.new((px, yi, pz)) for px, pz in ring]
            for k in range(segs): bm.faces.new((vo[k], vo[k + 1], vi[k + 1], vi[k]))
            me = bpy.data.meshes.new("liner"); bm.to_mesh(me); bm.free()
            ob = bpy.data.objects.new("liner", me); bpy.context.scene.collection.objects.link(ob); obs.append(ob)
    return obs


def cut_arches(body, S, front_x):
    """wheel openings: a boolean cylinder per axle, slightly bigger than the tyre and raised (real arch gap)"""
    xf = front_x - S["front_oh"]; xr = xf - S["wb"]; R = S["tyre_r"] + 0.055
    real_half = max(abs(v.co.y) for v in body.data.vertices)        # flares make the body a touch wider than W
    cut = []
    for x in (xf, xr):
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=R, depth=S["W"] + 0.4, location=(x, 0, S["tyre_r"] + 0.03), rotation=(math.pi / 2, 0, 0))
        c = bpy.context.active_object; cut.append(c)
        bo = body.modifiers.new("arch", "BOOLEAN"); bo.operation = "DIFFERENCE"; bo.object = c; bo.solver = "EXACT"
        apply_all(body); bpy.data.objects.remove(c)
    # the exact boolean adds the cutter's walls: drop anything outside the body sides, mark the arch walls as liner
    bm = bmesh.new(); bm.from_mesh(body.data); half = real_half
    def wall(f):          # a face of the cutter's cylinder: on the radius, facing the axle, normal across the car
        c = f.calc_center_median()
        for x in (xf, xr):
            d = Vector((c.x - x, 0, c.z - (S["tyre_r"] + 0.03)))
            if abs(d.length - R) < 0.01 and abs(f.normal.y) < 0.2: return True
        return False
    out = [f for f in bm.faces if abs(f.calc_center_median().y) > half + 0.004 or (wall(f) and abs(f.calc_center_median().y) < half - 0.34)]
    bmesh.ops.delete(bm, geom=out, context="FACES")
    for f in bm.faces:
        if wall(f): f.material_index = 1
    bm.to_mesh(body.data); bm.free()
    return xf, xr


# ------------------------------------------------------------------ glass: holes in the body, glass panes, rubber trim
def inside(poly, x, y):
    c = False; n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1: c = not c
    return c


def ws_bottom(S, y):
    """the windscreen's lower edge: a gentle curve, further back at the sides"""
    return S["cowl"] + 0.10 + 0.08 * (y / S.get("ws_half", 0.72)) ** 2


def glass_regions(body, S, front_x):
    """classify body faces: side windows (inside the daylight opening, split by the B-pillar), windscreen, rear screen,
    blacked-out pillar. Returns {region: [face indices]}"""
    me = body.data; R = {"side": [], "pillar": [], "front": [], "rear": []}
    dlo_top = S["dlo"]; s0, s1 = dlo_top[0][0], dlo_top[-1][0]
    bottom = [(s, interp(S["belt"], s) + 0.035) for s in [s1 - (s1 - s0) * k / 20 for k in range(21)]]
    poly = dlo_top + bottom
    bp = S["b_pillar"]
    for f in me.polygons:
        c = f.center; s = front_x - c.x; n = f.normal
        top = interp(S["top"], s); belt = interp(S["belt"], s)
        if c.z < belt + 0.02: continue
        if abs(n.y) > 0.45 and inside(poly, s, c.z):
            R["pillar" if abs(s - bp) < 0.04 else "side"].append(f.index)
        elif n.x > 0.22 and ws_bottom(S, c.y) < s < dlo_top[2][0] - 0.02 and abs(n.y) < 0.5 and 0.3 < n.z < 0.93 and abs(c.y) < S.get("ws_half", 0.72):
            R["front"].append(f.index)
        elif n.x < -0.22 and dlo_top[-3][0] + 0.02 < s < S["deck"] - 0.03 and abs(n.y) < 0.55 and n.z < 0.93:
            R["rear"].append(f.index)
    return R


def split_region(body, idx, name, mat, inset=0.004, delete=True):
    """copy faces into their own object (pushed in along the normal), optionally cut them out of the body; returns the
    new object and its boundary loops (smoothed) for trim"""
    bm = bmesh.new(); bm.from_mesh(body.data); bm.faces.ensure_lookup_table()
    sel = set(idx)
    nb = bmesh.new(); vmap = {}
    for i in idx:
        f = bm.faces[i]; vs = []
        for v in f.verts:
            if v.index not in vmap: vmap[v.index] = nb.verts.new(v.co - v.normal * inset)
            vs.append(vmap[v.index])
        try: nb.faces.new(vs)
        except ValueError: pass
    loops = []
    nb.edges.ensure_lookup_table()
    bnd = [e for e in nb.edges if len(e.link_faces) == 1]
    # chain boundary edges into loops
    adj = {}
    for e in bnd:
        a, b = e.verts; adj.setdefault(a, []).append(b); adj.setdefault(b, []).append(a)
    seen = set()
    for v0 in list(adj):
        if v0 in seen: continue
        loop = [v0]; seen.add(v0); prev, cur = None, v0
        while True:
            nxt = [w for w in adj[cur] if w is not prev and w not in seen]
            if not nxt: break
            prev, cur = cur, nxt[0]; loop.append(cur); seen.add(cur)
        if len(loop) > 8: loops.append([v.co.copy() for v in loop])
    me = bpy.data.meshes.new(name); nb.to_mesh(me); nb.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    if delete:
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in idx], context="FACES")
        bm.to_mesh(body.data)
    bm.free()
    return ob, loops


def smooth_loop(pts, it=6):
    P = [p.copy() for p in pts]
    for _ in range(it):
        P = [(P[i - 1] + P[i] * 2 + P[(i + 1) % len(P)]) / 4 for i in range(len(P))]
    return P


def trim_tube(name, loops, mat, r=0.012):
    """a rubber seal / black trim around each opening: a flattened tube along the smoothed boundary"""
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 2
    for L in loops:
        P = smooth_loop(L); sp = cu.splines.new("POLY"); sp.points.add(len(P) - 1)
        for i, p in enumerate(P): sp.points[i].co = (p.x, p.y, p.z, 1)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(ob); cu.materials.append(mat)
    return ob


def mat_glass():
    m = bpy.data.materials.new("car_glass"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.025, 0.03, 1); b.inputs["Roughness"].default_value = 0.02
    b.inputs["Transmission Weight"].default_value = 0.85; b.inputs["IOR"].default_value = 1.52
    return m


def mat_plain(name, rgb, rough, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    return m


# ------------------------------------------------------------------ projected detail patches (lamps, grille, shut lines)
_BVH = {}
def bvh(body):
    if body.name not in _BVH:
        bm = bmesh.new(); bm.from_mesh(body.data); _BVH[body.name] = BVHTree.FromBMesh(bm); bm.free()
    _BVH["t"] = _BVH[body.name]
    return _BVH[body.name]


def rrect(u0, v0, u1, v1, r, n=6):
    """rounded rectangle in a 2D view"""
    pts = []
    for (cu, cv, a0) in ((u1 - r, v1 - r, 0), (u0 + r, v1 - r, 90), (u0 + r, v0 + r, 180), (u1 - r, v0 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n); pts.append((cu + r * math.cos(a), cv + r * math.sin(a)))
    return pts


def patch(body, name, poly, view, mat, off=0.002, res=0.008, bulge=0.0, mirror=False):
    """a 2D outline in a view ('front': (y, z) seen from +x; 'rear': (y, z) from -x; 'side': (x, z) from +y) laid onto
    the body surface. The outline itself (resampled) plus a grid of points inside it are triangulated (Delaunay), so
    the edge follows the outline exactly; every point is dropped onto the body along the view and lifted off it by
    off (+ bulge towards the middle, for lenses). mirror: also the copy on the other side (y -> -y)"""
    from scipy.spatial import Delaunay
    T = bvh(body)
    ring = resample(list(poly) + [poly[0]], max(12, int(sum(math.dist(poly[k - 1], poly[k]) for k in range(len(poly))) / (res * 0.7))))[:-1]
    us = [p[0] for p in ring]; vs = [p[1] for p in ring]
    cu, cv = (max(us) + min(us)) / 2, (max(vs) + min(vs)) / 2; ru, rv = (max(us) - min(us)) / 2, (max(vs) - min(vs)) / 2
    pts = list(ring)
    nu, nv = max(2, int(2 * ru / res)), max(2, int(2 * rv / res))
    for i in range(1, nu):
        for j in range(1, nv):
            u, v = min(us) + 2 * ru * i / nu, min(vs) + 2 * rv * j / nv
            if inside(ring, u, v) and min(math.dist((u, v), q) for q in ring[::3]) > res * 0.6: pts.append((u, v))
    tri = Delaunay(pts).simplices
    obs = []
    for side in ((1, -1) if mirror else (1,)):
        bm = bmesh.new(); V = []
        for (u, v) in pts:
            if view == "front": o, d = Vector((5, u * side, v)), Vector((-1, 0, 0))
            elif view == "rear": o, d = Vector((-5, u * side, v)), Vector((1, 0, 0))
            elif view == "top": o, d = Vector((u, v * side, 4)), Vector((0, 0, -1))
            else: o, d = Vector((u, 3 * side, v)), Vector((0, -side, 0))
            hit, nrm, _, _ = T.ray_cast(o, d)
            # only the near surface counts: a ray that slips past an edge must not land on the far side
            if hit is None or (view == "side" and hit.y * side < 0.1) or (view == "front" and hit.x < 0) or (view == "rear" and hit.x > 0):
                V.append(None); continue
            b = bulge * max(0.0, 1 - ((u - cu) / max(ru, 1e-3)) ** 2) * max(0.0, 1 - ((v - cv) / max(rv, 1e-3)) ** 2)
            V.append(bm.verts.new(hit + nrm * (off + b)))
        for a, b_, c in tri:
            ctr = ((pts[a][0] + pts[b_][0] + pts[c][0]) / 3, (pts[a][1] + pts[b_][1] + pts[c][1]) / 3)
            if V[a] and V[b_] and V[c] and inside(ring, *ctr):
                try: bm.faces.new((V[a], V[b_], V[c]))
                except ValueError: pass
        loose = [v for v in bm.verts if not v.link_faces]; bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); me.materials.append(mat)
        for pp in me.polygons: pp.use_smooth = True
        obs.append(ob)
    return obs


def line_patch(body, name, pts, view, mat, w=0.004, off=0.0015, mirror=False):
    """a thin groove / shut line along a 2D polyline in a view (a closed outline is drawn as open pieces, so it is
    never filled in)"""
    if len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-6:
        n = len(pts) - 1; k = max(2, n // 4); out = []
        for a in range(0, n, k): out += line_patch(body, name, pts[a:min(n, a + k) + 1], view, mat, w, off, mirror)
        return out
    poly = []
    L = len(pts)
    left, right = [], []
    for i in range(L):
        a, b = pts[max(0, i - 1)], pts[min(L - 1, i + 1)]
        du, dv = b[0] - a[0], b[1] - a[1]; n = math.hypot(du, dv) or 1
        left.append((pts[i][0] - dv / n * w / 2, pts[i][1] + du / n * w / 2)); right.append((pts[i][0] + dv / n * w / 2, pts[i][1] - du / n * w / 2))
    return patch(body, name, left + right[::-1], view, mat, off=off, res=w / 2.2, mirror=mirror)


def mat_lens(rgb=(0.95, 0.95, 0.95), tint=0.0):
    m = bpy.data.materials.new("lens"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = 0.02
    b.inputs["Transmission Weight"].default_value = 1.0 - tint; b.inputs["IOR"].default_value = 1.49
    return m


def cowl_wipers(body, S, front_x, TEX, BLK):
    sx = lambda sd: front_x - sd
    # cowl: black plastic grille strip along the base of the windscreen, two wiper arms parked on the glass
    cs = S["cowl"]
    T = bvh(body)
    bmc = bmesh.new(); ring = []
    for k in range(41):
        yy = (-1 + 2 * k / 40) * (S.get("ws_half", 0.72) - 0.06)
        for ds in (-0.13, -0.006):
            o = Vector((sx(ws_bottom(S, yy) + ds), yy, 3.0)); hit, nrm, _, _ = T.ray_cast(o, Vector((0, 0, -1)))
            ring.append(bmc.verts.new(hit + nrm * 0.004) if hit else None)
    for k in range(40):
        q = [ring[2 * k], ring[2 * k + 1], ring[2 * k + 3], ring[2 * k + 2]]
        if all(q): bmc.faces.new(q)
    mec = bpy.data.meshes.new("cowl"); bmc.to_mesh(mec); bmc.free(); oc = bpy.data.objects.new("cowl", mec); bpy.context.scene.collection.objects.link(oc); mec.materials.append(TEX)
    gfront = bpy.data.objects.get("glass_front")
    if gfront is not None:
        bmg = bmesh.new(); bmg.from_mesh(gfront.data); TG = BVHTree.FromBMesh(bmg); bmg.free()
    else:
        TG = T
    T_body = T; T = TG
    kw_ = S.get("ws_half", 0.72) / 0.72
    for yy0, yy1 in ((-0.62 * kw_, 0.02), (0.02, 0.66 * kw_)):     # wiper arms resting along the bottom of the glass
        pts = []
        for k in range(12):
            yy = lerp(yy0, yy1, k / 11); hit, nrm, _, _ = T.ray_cast(Vector((sx(ws_bottom(S, yy) + 0.05 + 0.10 * k / 11), yy, 3.0)), Vector((0, 0, -1)))
            if hit: pts.append(hit + nrm * 0.008)
        if len(pts) > 2:
            cu = bpy.data.curves.new("wiper", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.005; sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
            for i2, p2 in enumerate(pts): sp.points[i2].co = (p2.x, p2.y, p2.z, 1)
            wo = bpy.data.objects.new("wiper", cu); bpy.context.scene.collection.objects.link(wo); cu.materials.append(BLK)
    T = T_body


def front_rear(body, S, front_x):
    """Halden Fairway face: three-bar chrome grille in a black frame, swept headlamps (clear lens over a chrome bowl,
    twin projectors), black lower intake with round fogs, plate; tail: big wraparound lamps, plate recess, shut lines"""
    F = S.get("face", {}); sx = lambda sd: front_x - sd
    BLK = mat_plain("trim_black", (0.012, 0.012, 0.013), 0.35); TEX = mat_plain("plastic_textured", (0.02, 0.02, 0.022), 0.75)
    CHR = mat_plain("chrome_trim", (0.9, 0.9, 0.92), 0.05, metal=1.0); GAP = mat_plain("shut_line", (0.005, 0.005, 0.005), 0.9)
    LENS = mat_lens(); RED = mat_lens((0.75, 0.015, 0.01), tint=0.35); AMB = mat_lens((0.9, 0.5, 0.05), tint=0.4)
    BOWL = mat_plain("lamp_bowl", (0.8, 0.8, 0.82), 0.12, metal=1.0)
    # grille: black frame, mesh inside, three chrome bars
    patch(body, "grille_frame", rrect(-0.40, 0.555, 0.40, 0.745, 0.05), "front", BLK, off=0.004)
    HON = mat_plain("honeycomb", (0.015, 0.015, 0.016), 0.5)
    nt = HON.node_tree; vo = nt.nodes.new("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = 90
    tcn = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tcn.outputs["Object"], vo.inputs["Vector"])
    bpn = nt.nodes.new("ShaderNodeBump"); bpn.inputs["Strength"].default_value = 0.9; bpn.invert = True
    nt.links.new(vo.outputs["Distance"], bpn.inputs["Height"]); nt.links.new(bpn.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    patch(body, "grille_mesh", rrect(-0.37, 0.575, 0.37, 0.725, 0.035), "front", HON, off=0.005)
    for zc in (0.608, 0.65, 0.692):
        patch(body, "grille_bar", rrect(-0.355, zc - 0.0075, 0.355, zc + 0.0075, 0.006), "front", CHR, off=0.012, bulge=0.003)
    # headlamps: swept outline, chrome bowl under a clear lens, two projector lenses
    hl = [(0.43, 0.60), (0.56, 0.595), (0.70, 0.62), (0.80, 0.67), (0.855, 0.74), (0.84, 0.79), (0.70, 0.775), (0.55, 0.755), (0.44, 0.735), (0.42, 0.68)]
    HOUS = mat_plain("lamp_housing", (0.05, 0.05, 0.055), 0.35, metal=0.6)
    patch(body, "headlamp_housing", hl, "front", HOUS, off=0.002, mirror=True)
    circ = lambda yc, zc, r, n=28: [(yc + r * math.cos(a), zc + r * math.sin(a)) for a in [2 * math.pi * k / n for k in range(n)]]
    PROJ = mat_plain("projector_lens", (0.02, 0.022, 0.025), 0.03); PROJ.node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = 1.0
    for yc in (0.52, 0.655):
        patch(body, "reflector_ring", circ(yc, 0.69, 0.046), "front", BOWL, off=0.0035, bulge=0.002, mirror=True)
        patch(body, "projector", circ(yc, 0.69, 0.029), "front", PROJ, off=0.006, bulge=0.006, mirror=True)
    patch(body, "drl_strip", [(0.45, 0.735), (0.60, 0.752), (0.74, 0.765), (0.82, 0.772), (0.82, 0.760), (0.74, 0.752), (0.60, 0.74), (0.45, 0.724)], "front", BOWL, off=0.004, mirror=True)
    patch(body, "turn_amber", rrect(0.735, 0.655, 0.815, 0.69, 0.012), "front", AMB, off=0.0045, mirror=True)
    patch(body, "headlamp_lens", hl, "front", LENS, off=0.011, bulge=0.008, mirror=True)
    # lower intake with fogs
    patch(body, "lower_intake", rrect(-0.55, 0.27, 0.55, 0.42, 0.05), "front", HON, off=0.004)
    patch(body, "fog_bezel", [(0.66 + 0.065 * math.cos(a), 0.355 + 0.06 * math.sin(a)) for a in [2 * math.pi * k / 28 for k in range(28)]], "front", BLK, off=0.004, mirror=True)
    patch(body, "fog_bowl", [(0.66 + 0.045 * math.cos(a), 0.355 + 0.045 * math.sin(a)) for a in [2 * math.pi * k / 28 for k in range(28)]], "front", BOWL, off=0.005, mirror=True)
    patch(body, "fog_lens", [(0.66 + 0.045 * math.cos(a), 0.355 + 0.045 * math.sin(a)) for a in [2 * math.pi * k / 28 for k in range(28)]], "front", LENS, off=0.007, bulge=0.004, mirror=True)
    # tail lamps: wrap from the back onto the rear quarter
    tl = [(0.46, 0.82), (0.84, 0.83), (0.895, 0.88), (0.89, 0.97), (0.80, 0.99), (0.50, 0.985), (0.45, 0.94)]
    patch(body, "tail_bowl", tl, "rear", BOWL, off=0.002, mirror=True)
    patch(body, "tail_red", tl, "rear", RED, off=0.008, bulge=0.004, mirror=True)
    # bumper cover seams: across the tail below the lamps and round to the rear arch; across the nose under the lamps
    line_patch(body, "rear_bumper_line", [(-0.86, 0.80), (-0.4, 0.805), (0.0, 0.806), (0.4, 0.805), (0.86, 0.80)], "rear", GAP, w=0.0035)
    line_patch(body, "rear_bumper_side", [(-S["L"] / 2 + 0.01, 0.80), (-S["L"] / 2 + 0.30, 0.79), (-S["L"] / 2 + 0.55, 0.70)], "side", GAP, w=0.0035, mirror=True)
    patch(body, "tail_white", rrect(0.58, 0.85, 0.70, 0.90, 0.012), "rear", LENS, off=0.0075, mirror=True)
    Lb = S["L"]
    patch(body, "tail_side", [(-Lb / 2 + 0.005, 0.83), (-Lb / 2 + 0.14, 0.86), (-Lb / 2 + 0.17, 0.95), (-Lb / 2 + 0.03, 0.985), (-Lb / 2, 0.97)], "side", RED, off=0.005, mirror=True)
    cowl_wipers(body, S, front_x, TEX, BLK)
    # rear: plate recess and black lower valance
    patch(body, "rear_valance", rrect(-0.78, 0.25, 0.78, 0.42, 0.05), "rear", TEX, off=0.003)
    for yc in (0.70,):     # amber-red reflectors in the bumper corners and a chrome exhaust tip
        patch(body, "reflector", rrect(yc - 0.06, 0.45, yc + 0.06, 0.475, 0.01), "rear", RED, off=0.004, mirror=True)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.038, depth=0.12, location=(-S["L"] / 2 + 0.03, -0.55, 0.27), rotation=(0, math.pi / 2, 0))
    ex = bpy.context.active_object; ex.name = "exhaust"; ex.data.materials.append(CHR)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.03, depth=0.125, location=(-S["L"] / 2 + 0.03, -0.55, 0.27), rotation=(0, math.pi / 2, 0))
    ei = bpy.context.active_object; ei.name = "exhaust_in"; ei.data.materials.append(BLK)
    # shut lines: hood, trunk, doors, fuel door
    sx = lambda sd: front_x - sd
    line_patch(body, "hood_line", [(-0.70, 0.79), (-0.35, 0.80), (0.0, 0.805), (0.35, 0.80), (0.70, 0.79)], "front", GAP)
    line_patch(body, "trunk_line", [(-0.66, 1.005), (0.0, 1.01), (0.66, 1.005)], "rear", GAP)
    for d0, d1 in ((1.73, 2.78), (2.80, 3.70)):
        doors = [(sx(d0), interp(S["belt"], d0) + 0.01), (sx(d0) - 0.01, 0.62), (sx(d0) + 0.03, 0.30), (sx(d1) - 0.02, 0.29), (sx(d1), 0.62), (sx(d1) + 0.01, interp(S["belt"], d1) + 0.01)]
        line_patch(body, "door_line", doors, "side", GAP, mirror=True)
    # hood and trunk lid outlines seen from above (the lid edges run a hand's width in from the sides)
    W2 = S["W"] / 2
    hood = [(sx(0.30), W2 - 0.10)] + [(sx(d), W2 - 0.085) for d in (0.6, 1.0, 1.3, S["cowl"] - 0.04)]
    line_patch(body, "hood_side_line", hood, "top", GAP, w=0.0035, mirror=True)
    deck0 = S["deck"] + 0.06
    lid = [(sx(deck0), W2 - 0.11), (sx(4.3), W2 - 0.10), (sx(4.62), W2 - 0.10), (sx(S["L"] - 0.012), W2 - 0.16)]
    line_patch(body, "trunk_side_line", lid, "top", GAP, w=0.0035, mirror=True)
    line_patch(body, "trunk_front_line", [(sx(deck0), -(W2 - 0.11)), (sx(deck0 - 0.004), 0.0), (sx(deck0), W2 - 0.11)], "top", GAP, w=0.0035)
    fc = (sx(4.05), 0.86)
    line_patch(body, "fuel_door", [(fc[0] + 0.08 * math.cos(a), fc[1] + 0.08 * math.sin(a)) for a in [2 * math.pi * k / 24 for k in range(25)]], "side", GAP, w=0.003)
    # door handles (body-colour scoops with a chrome strip) and a body-side moulding
    for d in (2.60, 3.52):
        patch(body, "handle", rrect(sx(d) - 0.075, 0.885, sx(d) + 0.075, 0.915, 0.012), "side", CHR, off=0.008, bulge=0.006, mirror=True)
    patch(body, "rocker", [(sx(1.85), 0.255), (sx(3.75), 0.255), (sx(3.75), 0.29), (sx(1.85), 0.29)], "side", TEX, off=0.003, mirror=True)


def pickup_details(cab, bed, S, front_x):
    """Corvane Stockman face and pickup hardware: chrome-framed two-tier grille with a full-width bar, stacked square
    lamps, chrome bumpers (front and rear, with a step pad), running boards, tailgate with handle, vertical tail lamps"""
    sx = lambda sd: front_x - sd; W2 = S["W"] / 2; L = S["L"]
    BLK = mat_plain("trim_black", (0.012, 0.012, 0.013), 0.35); TEX = mat_plain("plastic_textured", (0.02, 0.02, 0.022), 0.75)
    CHR = mat_plain("chrome_trim", (0.9, 0.9, 0.92), 0.05, metal=1.0); GAP = mat_plain("shut_line", (0.005, 0.005, 0.005), 0.9)
    LENS = mat_lens(); RED = mat_lens((0.75, 0.015, 0.01), tint=0.35); AMB = mat_lens((0.9, 0.5, 0.05), tint=0.4)
    BOWL = mat_plain("lamp_bowl", (0.8, 0.8, 0.82), 0.12, metal=1.0); HOUS = mat_plain("lamp_housing", (0.05, 0.05, 0.055), 0.35, metal=0.6)
    HON = mat_plain("honeycomb", (0.015, 0.015, 0.016), 0.5)
    nt = HON.node_tree; vo = nt.nodes.new("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = 60
    tcn = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tcn.outputs["Object"], vo.inputs["Vector"])
    bpn = nt.nodes.new("ShaderNodeBump"); bpn.inputs["Strength"].default_value = 0.9; bpn.invert = True
    nt.links.new(vo.outputs["Distance"], bpn.inputs["Height"]); nt.links.new(bpn.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    # grille: chrome surround, honeycomb, a full-width bar across the middle with a plain badge plate (no real badge)
    patch(cab, "grille_surround", rrect(-0.58, 0.74, 0.58, 1.19, 0.05), "front", CHR, off=0.005)
    patch(cab, "grille_mesh", rrect(-0.535, 0.78, 0.535, 1.15, 0.03), "front", HON, off=0.010)
    patch(cab, "grille_bar", rrect(-0.60, 0.925, 0.60, 1.005, 0.02), "front", CHR, off=0.016)
    # an original Corvane badge: a small dark-chrome shield (no real maker's emblem)
    shield = [(-0.055, 1.005), (0.055, 1.005), (0.06, 0.975), (0.0, 0.935), (-0.06, 0.975)]
    patch(cab, "badge", shield, "front", mat_plain("badge", (0.22, 0.23, 0.25), 0.15, metal=1.0), off=0.026, bulge=0.003)
    # stacked lamps in a chrome-lined housing, amber turn signal on the outside
    hl = rrect(0.60, 0.83, 0.96, 1.18, 0.035)
    patch(cab, "headlamp_housing", hl, "front", HOUS, off=0.003, mirror=True)
    for z0, z1 in ((0.995, 1.15), (0.855, 0.98)):
        patch(cab, "lamp_cell", rrect(0.63, z0, 0.82, z1, 0.02), "front", BOWL, off=0.005, bulge=0.004, mirror=True)
        circ = [(0.725 + 0.042 * math.cos(a), (z0 + z1) / 2 + 0.042 * math.sin(a)) for a in [2 * math.pi * k / 24 for k in range(24)]]
        patch(cab, "lamp_bulb", circ, "front", mat_plain("bulb_glass", (0.02, 0.022, 0.025), 0.03, coat=1.0), off=0.008, bulge=0.006, mirror=True)
    patch(cab, "turn_amber", rrect(0.845, 0.86, 0.94, 1.15, 0.02), "front", AMB, off=0.006, mirror=True)
    patch(cab, "headlamp_lens", hl, "front", LENS, off=0.012, bulge=0.008, mirror=True)
    # chrome bumpers as their own parts
    fb = box("front_bumper", (front_x - 0.03, 0, 0.60), (0.32, S["W"] - 0.05, 0.30), CHR, bevel=0.07, sub=2)
    box("air_dam", (front_x - 0.10, 0, 0.43), (0.26, S["W"] - 0.34, 0.09), TEX, bevel=0.02, sub=1)
    for sgn in (1, -1):
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.055, depth=0.03, location=(front_x + 0.13, sgn * 0.74, 0.57), rotation=(0, math.pi / 2, 0))
        fg = bpy.context.active_object; fg.name = "fog"; fg.data.materials.append(LENS)
    rb = box("rear_bumper", (-L / 2 + 0.03, 0, 0.56), (0.30, S["W"] - 0.05, 0.27), CHR, bevel=0.07, sub=2)
    box("step_pad", (-L / 2 - 0.005, 0, 0.705), (0.20, 0.70, 0.02), TEX, bevel=0.005, sub=0)
    # running boards
    for sgn in (1, -1):
        box("running_board", (front_x - 2.55, sgn * (W2 - 0.03), 0.45), (2.3, 0.20, 0.055), TEX, bevel=0.015, sub=1)
    # shut lines: hood, doors, tailgate
    line_patch(cab, "hood_line", [(-0.85, 1.255), (0.0, 1.262), (0.85, 1.255)], "front", GAP)
    hood = [(sx(0.20), W2 - 0.09)] + [(sx(d), W2 - 0.07) for d in (0.6, 1.0, 1.3, S["cowl"] - 0.04)]
    line_patch(cab, "hood_side_line", hood, "top", GAP, w=0.0035, mirror=True)
    for d0, d1 in ((1.76, 2.78), (2.80, 3.68)):
        doors = [(sx(d0), interp(S["belt"], d0) + 0.01), (sx(d0) - 0.01, 0.9), (sx(d0) + 0.02, 0.58), (sx(d1) - 0.02, 0.57), (sx(d1), 0.9), (sx(d1) + 0.01, interp(S["belt"], d1) + 0.01)]
        line_patch(cab, "door_line", doors, "side", GAP, mirror=True)
    for d in (2.62, 3.52):
        patch(cab, "handle", rrect(sx(d) - 0.09, 1.17, sx(d) + 0.09, 1.21, 0.015), "side", CHR, off=0.009, bulge=0.006, mirror=True)
    line_patch(bed, "tailgate_line", [(-0.78, 0.66), (-0.785, 1.31), (0.785, 1.31), (0.78, 0.66), (-0.78, 0.66)], "rear", GAP)
    patch(bed, "tailgate_handle", rrect(-0.13, 1.17, 0.13, 1.235, 0.015), "rear", CHR, off=0.008, bulge=0.005)
    fc = (sx(4.25), 1.05)
    line_patch(bed, "fuel_door", [(fc[0] + 0.085 * math.cos(a), fc[1] + 0.085 * math.sin(a)) for a in [2 * math.pi * k / 24 for k in range(25)]], "side", GAP, w=0.003)
    # vertical tail lamps on the bed corners, wrapping onto the sides
    tl = rrect(0.80, 0.80, 0.985, 1.30, 0.025)
    patch(bed, "tail_bowl", tl, "rear", BOWL, off=0.002, mirror=True)
    patch(bed, "tail_red", tl, "rear", RED, off=0.008, bulge=0.004, mirror=True)
    patch(bed, "tail_white", rrect(0.83, 0.96, 0.95, 1.05, 0.012), "rear", LENS, off=0.0095, mirror=True)
    # third brake light on the cab roof edge
    patch(cab, "chmsl", rrect(-0.22, 1.835, 0.22, 1.865, 0.01), "rear", RED, off=0.006)
    cowl_wipers(cab, S, front_x, TEX, BLK)


# ------------------------------------------------------------------ mirrors, plates, interior
def box(name, loc, size, mat, bevel=0.02, sub=2, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.active_object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True)
    if bevel:
        b = o.modifiers.new("bev", "BEVEL"); b.width = bevel; b.segments = 3
    if sub:
        ss = o.modifiers.new("sub", "SUBSURF"); ss.levels = sub; ss.render_levels = sub
    apply_all(o)
    for pp in o.data.polygons: pp.use_smooth = True
    o.data.materials.append(mat); return o


def plate_texture(path, text):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (600, 300), (236, 236, 228)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 599, 299], outline=(40, 40, 60), width=8)
    d.rectangle([8, 8, 591, 52], fill=(30, 60, 120))
    try:
        f1 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34); f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf", 118)
    except Exception:
        f1 = f2 = ImageFont.load_default()
    d.text((300, 30), "GLASS CITY", fill=(240, 240, 240), font=f1, anchor="mm")
    d.text((300, 175), text, fill=(25, 35, 70), font=f2, anchor="mm")
    im.save(path)


def plates(S, front_x, M, front_obj=None, rear_obj=None):
    path = "/tmp/photocar_plate.png"; plate_texture(path, S.get("plate", "GLC 4417"))
    m = bpy.data.materials.new("plate"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(path); nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.35; b.inputs["Metallic"].default_value = 0.3
    out = []
    for sgn, zc in ((1, S.get("plate_f", 0.40)), (-1, S.get("plate_r", 0.66))):
        T = bvh(front_obj if sgn > 0 else rear_obj) if (front_obj and rear_obj) else _BVH["t"]
        hit, nrm, _, _ = T.ray_cast(Vector((5 * sgn, 0, zc)), Vector((-sgn, 0, 0)))
        if hit is None: continue
        bpy.ops.mesh.primitive_plane_add(size=1, location=hit + Vector((0.017 * sgn, 0, 0)), rotation=(math.pi / 2, 0, math.pi / 2 if sgn > 0 else -math.pi / 2))
        pl = bpy.context.active_object; pl.scale = (0.305, 0.152, 1); bpy.ops.object.transform_apply(scale=True)
        pl.data.materials.append(m); out.append(pl)
        box("plate_frame", hit + Vector((0.007 * sgn, 0, 0)), (0.014, 0.33, 0.175), M["black"], bevel=0.004, sub=0)
    return out


def mirrors(S, front_x, M, paint):
    s0 = S.get("mirror_s", 1.86); x = front_x - s0; z = interp(S["belt"], s0) + 0.05
    for sgn in (1, -1):
        y = sgn * (S["W"] / 2 + 0.07)
        k = S.get("mirror_scale", 1.0); y = sgn * (S["W"] / 2 + 0.07 * k)
        box("mirror_cap", (x, y, z), (0.10 * k, 0.17 * k, 0.11 * k * S.get("mirror_tall", 1.0)), S.get("mirror_mat") or paint, bevel=0.035, sub=2)
        box("mirror_base", (x + 0.02, sgn * (S["W"] / 2 - 0.03), z - 0.03), (0.13, 0.09, 0.06), M["black"], bevel=0.01, sub=1)
        g = box("mirror_glass", (x - 0.051 * k, y, z), (0.004, 0.15 * k, 0.09 * k * S.get("mirror_tall", 1.0)), M["mirror"], bevel=0.02, sub=1)


def interior(S, front_x, M):
    """seats, dash, wheel and console: what you see through the glass"""
    fx = front_x; T = M["fabric"]; P = M["dash"]
    xs_f = fx - S.get("seat_f", 2.42); xs_r = fx - S.get("seat_r", 3.30); fl = S.get("floor", 0.36); dz = S.get("dash_z", 0.93)
    for yc in (0.36, -0.36):
        box("seat_cushion", (xs_f, yc, fl + 0.18), (0.50, 0.50, 0.13), T, bevel=0.04)
        box("seat_back", (xs_f - 0.24, yc, fl + 0.52), (0.13, 0.50, 0.62), T, bevel=0.05, rot=(0, math.radians(-14), 0))
        box("headrest", (xs_f - 0.32, yc, fl + 0.90), (0.09, 0.26, 0.17), T, bevel=0.04)
    box("rear_cushion", (xs_r, 0, fl + 0.17), (0.48, 1.30, 0.13), T, bevel=0.04)
    box("rear_back", (xs_r - 0.27, 0, fl + 0.50), (0.13, 1.30, 0.56), T, bevel=0.05, rot=(0, math.radians(-20), 0))
    box("console", ((xs_f + fx - S.get("dash_s", 1.86)) / 2, 0, fl + 0.18), (0.7, 0.20, 0.20), P, bevel=0.03)
    box("dash", (fx - S.get("dash_s", 1.86), 0, dz), (0.42, S["W"] - 0.16, 0.20), P, bevel=0.05, rot=(0, math.radians(-8), 0))
    box("floor", ((xs_f + xs_r) / 2, 0, fl), (2.2, S["W"] - 0.2, 0.04), M["carpet"], bevel=0, sub=0)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.19, minor_radius=0.016, location=(fx - S.get("dash_s", 1.86) - 0.16, S.get("wheel_y", 0.37), dz + 0.05), rotation=(0, math.radians(68), 0))
    w = bpy.context.active_object; w.name = "steering_wheel"; w.data.materials.append(M["black"])
    for pp in w.data.polygons: pp.use_smooth = True


def car_paint(m, rgb, year=2010):
    """metallic base with fine flake bumps, a glossy clear coat, and road grime that builds up low on the body"""
    nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    for x in list(N):
        if x.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"): N.remove(x)
    b.inputs["Metallic"].default_value = 0.55; b.inputs["Roughness"].default_value = 0.32
    b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat Roughness"].default_value = 0.025
    tc = N.new("ShaderNodeTexCoord")
    fl = N.new("ShaderNodeTexNoise"); fl.inputs["Scale"].default_value = 2200; fl.inputs["Detail"].default_value = 1
    L.new(tc.outputs["Object"], fl.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.08; bp.inputs["Distance"].default_value = 0.0005
    L.new(fl.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
    age = max(0.0, min(1.0, (2026 - year) / 20.0))
    low = N.new("ShaderNodeMapRange"); low.inputs["From Min"].default_value = 0.75; low.inputs["From Max"].default_value = 0.2
    low.inputs["To Min"].default_value = 0.0; low.inputs["To Max"].default_value = 0.10 + 0.35 * age
    L.new(sep.outputs["Z"], low.inputs["Value"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3; nz.inputs["Detail"].default_value = 8; L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; L.new(low.outputs["Result"], mul.inputs[0]); L.new(nz.outputs["Fac"], mul.inputs[1])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*rgb, 1); mx.inputs["B"].default_value = (0.18, 0.15, 0.11, 1)
    L.new(mul.outputs["Value"], mx.inputs["Factor"]); L.new(mx.outputs["Result"], b.inputs["Base Color"])
    rg = N.new("ShaderNodeMapRange"); rg.inputs["To Min"].default_value = 0.30; rg.inputs["To Max"].default_value = 0.85
    L.new(mul.outputs["Value"], rg.inputs["Value"]); L.new(rg.outputs["Result"], b.inputs["Roughness"])
    cw = N.new("ShaderNodeMapRange"); cw.inputs["To Min"].default_value = 1.0; cw.inputs["To Max"].default_value = 0.2
    L.new(mul.outputs["Value"], cw.inputs["Value"]); L.new(cw.outputs["Result"], b.inputs["Coat Weight"])


# ------------------------------------------------------------------ wheels
def lathe(name, prof, segs, mat):
    """revolve a profile [(r, y)] about the car's y axis (the axle) -> mesh object centred on the origin"""
    bm = bmesh.new(); rings = []
    for k in range(segs):
        a = 2 * math.pi * k / segs; ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((r * ca, y, r * sa)) for r, y in prof])
    for k in range(segs):
        A, B = rings[k], rings[(k + 1) % segs]
        for j in range(len(prof) - 1): bm.faces.new((A[j], B[j], B[j + 1], A[j + 1]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    return ob


def wheel(S, M):
    """one wheel at the origin, outer face toward +y: tyre (sidewall bulge, tread grooves), five-spoke alloy, disc"""
    R, rr, tw = S["tyre_r"], S["rim_r"], S["tyre_w"]; h = tw / 2
    # tyre profile from the inner bead round the tread to the outer bead (r, y)
    tp = [(rr + 0.012, -h * 0.80), (rr + 0.05, -h * 0.98), (R - 0.045, -h * 1.02), (R - 0.012, -h * 0.93), (R, -h * 0.80)]
    for g in (-0.45, 0.0, 0.45):                       # three circumferential grooves
        tp += [(R, h * g - 0.012), (R - 0.008, h * g - 0.008), (R - 0.008, h * g + 0.008), (R, h * g + 0.012)]
    tp += [(R, h * 0.80), (R - 0.012, h * 0.93), (R - 0.045, h * 1.02), (rr + 0.05, h * 0.98), (rr + 0.012, h * 0.80)]
    tyre = lathe("tyre", tp, 96, M["tyre"])
    # rim barrel and lip
    rim = lathe("rim_barrel", [(rr - 0.01, -h * 0.75), (rr, -h * 0.72), (rr, h * 0.70), (rr + 0.012, h * 0.74), (rr + 0.012, h * 0.80), (rr - 0.008, h * 0.82)], 96, M["rim"])
    # the face: a disc in polar cells, five spokes kept, windows between them cut away, then given depth
    bm = bmesh.new(); NR, NA = 14, 240; r0 = 0.05; yf = h * 0.90
    # concave face: the hub sits ~4 cm deeper than the rim edge
    V = [[bm.verts.new((lerp(r0, rr - 0.004, i / (NR - 1)) * math.cos(2 * math.pi * k / NA), yf - 0.042 * (1 - i / (NR - 1)) ** 1.4,
                        lerp(r0, rr - 0.004, i / (NR - 1)) * math.sin(2 * math.pi * k / NA))) for k in range(NA)] for i in range(NR)]
    for i in range(NR - 1):
        for k in range(NA):
            a = 2 * math.pi * (k + 0.5) / NA; rad = lerp(r0, rr, (i + 0.5) / (NR - 1)); q = rad / rr
            ph = (a * 5 / (2 * math.pi)) % 1.0
            # five twin spokes: two arms per fifth that split as they reach the rim
            split = 0.11 * max(0.0, (q - 0.30) / 0.70) ** 1.1; arm = 0.26 - 0.10 * q        # arms join near the hub, split toward the rim
            d1, d2 = abs(ph - (0.5 - split)), abs(ph - (0.5 + split))
            spoke = min(d1, d2) < arm / 2 or rad < 0.085 or rad > rr - 0.024
            if spoke: bm.faces.new((V[i][k], V[i][(k + 1) % NA], V[i + 1][(k + 1) % NA], V[i + 1][k]))
    # hub disc in the middle
    c = bm.verts.new((0, yf + 0.004, 0))
    for k in range(NA): bm.faces.new((c, V[0][k], V[0][(k + 1) % NA]))
    loose = [v for v in bm.verts if not v.link_faces]; bmesh.ops.delete(bm, geom=loose, context="VERTS")
    me = bpy.data.meshes.new("rim_face"); bm.to_mesh(me); bm.free()
    face = bpy.data.objects.new("rim_face", me); bpy.context.scene.collection.objects.link(face); me.materials.append(M["rim"])
    so = face.modifiers.new("thick", "SOLIDIFY"); so.thickness = 0.03; so.offset = -1
    bv = face.modifiers.new("bev", "BEVEL"); bv.width = 0.004; bv.segments = 2; bv.limit_method = "ANGLE"
    apply_all(face)
    for p in face.data.polygons: p.use_smooth = True
    parts = [tyre, rim, face]
    # five lug nuts and a centre cap
    for k in range(5):
        a = 2 * math.pi * k / 5 + math.pi / 5
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.011, depth=0.02, location=(0.055 * math.cos(a), yf + 0.012, 0.055 * math.sin(a)), rotation=(math.pi / 2, 0, 0))
        n = bpy.context.active_object; n.data.materials.append(M["chrome"]); parts.append(n)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.032, depth=0.012, location=(0, yf + 0.012, 0), rotation=(math.pi / 2, 0, 0))
    cap = bpy.context.active_object; cap.data.materials.append(M["rim"]); parts.append(cap)
    # brake disc and caliper behind the spokes
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.152, depth=0.028, location=(0, -0.03, 0), rotation=(math.pi / 2, 0, 0))
    dsc = bpy.context.active_object; dsc.data.materials.append(M["disc"]); parts.append(dsc)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.105, -0.005, 0.105), rotation=(0, math.radians(45), 0))
    cal = bpy.context.active_object; cal.scale = (0.045, 0.06, 0.10); cal.data.materials.append(M["caliper"]); parts.append(cal)
    with bpy.context.temp_override(active_object=tyre, selected_editable_objects=parts, object=tyre, selected_objects=parts):
        bpy.ops.object.join()
    tyre.name = "wheel"
    return tyre


def wheel_mats():
    M = {}
    t = mat_plain("tyre_rubber", (0.022, 0.022, 0.023), 0.78)
    nt = t.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); wv = N.new("ShaderNodeTexWave"); wv.wave_type = "RINGS"; wv.inputs["Scale"].default_value = 40
    L.new(tc.outputs["Object"], wv.inputs["Vector"]); bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.25; bp.inputs["Distance"].default_value = 0.002
    L.new(wv.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    M["tyre"] = t
    M["rim"] = mat_plain("alloy", (0.72, 0.73, 0.74), 0.16, metal=1.0)
    M["chrome"] = mat_plain("chrome", (0.9, 0.9, 0.9), 0.06, metal=1.0)
    M["disc"] = mat_plain("brake_disc", (0.22, 0.21, 0.2), 0.55, metal=1.0)
    M["caliper"] = mat_plain("caliper", (0.08, 0.08, 0.085), 0.5, metal=0.3)
    return M


def place_wheels(S, xf, xr):
    M = wheel_mats(); proto = wheel(S, M); out = []
    yw = S["W"] / 2 - 0.05 - S["tyre_w"] / 2
    for x in (xf, xr):
        for sgn in (1, -1):
            w = proto.copy(); w.data = proto.data; bpy.context.scene.collection.objects.link(w)
            w.location = (x, sgn * yw, S["tyre_r"]); w.rotation_euler = (0, 0, 0 if sgn > 0 else math.pi); out.append(w)
    bpy.data.objects.remove(proto)
    return out


# ------------------------------------------------------------------ preview scene
def preview(path, cam=(5.2, 4.0, 1.25), look=(0.2, 0, 0.6), lens=38, samples=64):
    SC = bpy.context.scene
    hdri = "/home/claude/photoreal/assets/hdri/kloofendal_48d_partly_cloudy_puresky/kloofendal_48d_partly_cloudy_puresky.hdr"
    w = bpy.data.worlds.new("w"); SC.world = w; w.use_nodes = True; nt = w.node_tree
    if os.path.exists(hdri):
        env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(hdri)
        nt.links.new(env.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0)); gp = bpy.context.active_object
    gm = bpy.data.materials.new("ground"); gm.use_nodes = True; gb = gm.node_tree.nodes["Principled BSDF"]
    gb.inputs["Base Color"].default_value = (0.16, 0.16, 0.155, 1); gb.inputs["Roughness"].default_value = 0.8; gp.data.materials.append(gm)
    asp = "/home/claude/Glass-city/textures/pbr/asphalt_02_diff.jpg"
    if os.path.exists(asp):
        nt2 = gm.node_tree; ti = nt2.nodes.new("ShaderNodeTexImage"); ti.image = bpy.data.images.load(asp)
        tc2 = nt2.nodes.new("ShaderNodeTexCoord"); mp2 = nt2.nodes.new("ShaderNodeMapping"); mp2.inputs["Scale"].default_value = (0.33, 0.33, 0.33)
        nt2.links.new(tc2.outputs["Object"], mp2.inputs["Vector"]); nt2.links.new(mp2.outputs["Vector"], ti.inputs["Vector"]); nt2.links.new(ti.outputs["Color"], gb.inputs["Base Color"])
    cd = bpy.data.cameras.new("cam"); cd.lens = lens; co = bpy.data.objects.new("cam", cd); SC.collection.objects.link(co)
    co.location = cam; co.rotation_euler = (Vector(look) - Vector(cam)).to_track_quat("-Z", "Y").to_euler(); SC.camera = co
    sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 4.5; sun.angle = math.radians(1.5); so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(140)); SC.collection.objects.link(so)
    SC.render.engine = "CYCLES"; SC.cycles.samples = samples; SC.cycles.use_denoising = True
    SC.render.resolution_x, SC.render.resolution_y = 1280, 720; SC.view_settings.view_transform = "AgX"
    SC.render.filepath = path; bpy.ops.render.render(write_still=True)


def make_bed(S, front_x, paint, liner):
    """pickup bed: its own loft behind the cab, hollowed by a boolean box; the inside becomes bed liner"""
    s0 = S["cab_len"] + S["bed_gap"]; B = dict(S); B.update(S["bed"]); B["L"] = S["L"] - s0; B["s0"] = s0
    bed = mesh_from_rows("bed", body_surface(B, M=120), front_x - s0)
    bed.data.materials.append(paint); bed.data.materials.append(liner)
    bedl = mat_plain("bed_liner", (0.03, 0.03, 0.032), 0.85); bed.data.materials.append(bedl)
    x0, x1 = front_x - s0 - 0.06, front_x - S["L"] + 0.05; hw = S["W"] / 2 - 0.085
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, 0, 0.82 + 1.0)); c = bpy.context.active_object
    c.scale = (x0 - x1, 2 * hw, 2.0)
    bo = bed.modifiers.new("hollow", "BOOLEAN"); bo.operation = "DIFFERENCE"; bo.object = c; bo.solver = "EXACT"
    apply_all(bed); bpy.data.objects.remove(c)
    bm = bmesh.new(); bm.from_mesh(bed.data)
    for f in bm.faces:
        q = f.calc_center_median()
        if x1 - 0.002 < q.x < x0 + 0.002 and abs(q.y) < hw + 0.002 and q.z > 0.80: f.material_index = 2
    bm.to_mesh(bed.data); bm.free()
    return bed


def build(model, opts):
    S = SPECS[model]; front_x = S["L"] / 2
    pickup = S.get("type") == "pickup"
    if pickup:
        C = dict(S); C["L"] = S["cab_len"]
        rows = body_surface(C)
    else:
        rows = body_surface(S)
    body = mesh_from_rows("body", rows, front_x)
    smooth(body)
    body.data.materials.append(bpy.data.materials.new("paint")); body.data.materials.append(bpy.data.materials.new("liner_black"))
    xf, xr = cut_arches(body, S, front_x)
    outward(body); smooth(body)
    bed = None
    if pickup:
        bed = make_bed(S, front_x, body.data.materials[0], body.data.materials[1])
        cut_arches(bed, S, front_x); outward(bed); smooth(bed)
    black = body.data.materials[1]; black.use_nodes = True
    black.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.012, 0.012, 0.012, 1); black.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    for o in liners(S, xf, xr): o.data.materials.append(black)
    R = glass_regions(body, S, front_x); print("regions", {k: len(v) for k, v in R.items()})
    GL, RUB = mat_glass(), mat_plain("rubber", (0.015, 0.015, 0.016), 0.6)
    trims = []
    allidx = R["side"] + R["front"] + R["rear"]
    # body faces painted gloss black on the B-pillar (blacked-out pillar)
    PIL = mat_plain("pillar_black", (0.01, 0.01, 0.011), 0.12, coat=1.0)
    for name in ("side", "front", "rear"):
        if not R[name]: continue
        g, loops = split_region(body, R[name], "glass_" + name, GL, delete=False)
        trims += loops
    bm = bmesh.new(); bm.from_mesh(body.data); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in sorted(set(allidx))], context="FACES"); bm.to_mesh(body.data); bm.free()
    trim_tube("glass_seal", trims, RUB)
    place_wheels(S, xf, xr)
    if pickup: pickup_details(body, bed, S, front_x)
    else: front_rear(body, S, front_x)
    paint = body.data.materials[0]; paint.use_nodes = True
    hexc = opts.get("paint", "#5b6470").lstrip("#"); rgb = tuple((int(hexc[k:k + 2], 16) / 255.0) ** 2.2 for k in (0, 2, 4))
    car_paint(paint, rgb, int(opts.get("year", 2010)))
    M = {"black": mat_plain("trim_black2", (0.012, 0.012, 0.013), 0.4), "mirror": mat_plain("mirror", (0.9, 0.9, 0.9), 0.02, metal=1.0),
         "fabric": mat_plain("fabric", (0.045, 0.045, 0.05), 0.95), "dash": mat_plain("dash", (0.03, 0.03, 0.032), 0.6),
         "carpet": mat_plain("carpet", (0.03, 0.03, 0.03), 1.0)}
    mirrors(S, front_x, M, paint)
    if pickup: plates(S, front_x, M, bpy.data.objects["front_bumper"], bpy.data.objects["rear_bumper"])
    else: plates(S, front_x, M)
    interior(S, front_x, M)
    return body


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    model = a[0] if a else "halden_fairway"; out = a[1] if len(a) > 1 else "/tmp/car.glb"
    opts = dict(x.split("=", 1) for x in a[2:] if "=" in x)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build(model, opts)
    if out.endswith(".glb"):
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=False, export_apply=True)
        print("exported", out, round(os.path.getsize(out) / 1e6, 1), "MB")
    if opts.get("preview"):
        kw = {"samples": int(opts.get("samples", 48))}
        if opts.get("cam"): kw["cam"] = tuple(map(float, opts["cam"].split(",")))
        preview(opts["preview"], **kw)
