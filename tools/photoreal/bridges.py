"""Photoreal bridges, exec'd by build_downtown.py just before its flat bridge decks (shares its globals: MB, plain_mat,
glass, TZ, area, bridges ...). Each bridge is a JSON in tools/photoreal/landmarks/*_bridge.json; OSM bridge ways that a
hand-built bridge covers are taken out of the `bridges` list so they don't get a flat deck too.

Skyway (skyway_bridge.json): twin trapezoidal box girders swept along the OSM carriageway centrelines with the LiDAR deck
profile, single-slope barriers with galvanized rails, lane paint, octagonal-rectilinear approach piers with flared caps,
the median pylon (octagonal lower shaft, cruciform upper shaft with recessed glass strips up the top 60 m of all four
faces, glass pyramid top), 20 stays in one median plane running through the pylon cradles, delta frames joining the
girders at every deck anchorage."""
import json as _bj, glob as _bglob

MAT_BCON = plain_mat("bridge_concrete", "concrete_wall_008", (0.8, 0.79, 0.76), 0.85, 0.0, 4.0)
MAT_BPIER = plain_mat("pier_concrete", "concrete_wall_008", (0.68, 0.67, 0.64), 0.9, 0.0, 3.0)
MAT_STAY = plain_mat("stay_steel", "", (0.78, 0.79, 0.8), 0.18, 1.0, 1.0)
MAT_BRAIL = plain_mat("bridge_rail", "", (0.52, 0.54, 0.55), 0.45, 0.9, 1.0)
MAT_BPAINT_W = plain_mat("bridge_paint_w", "", (0.62, 0.62, 0.6), 0.7, 0.0, 1.0)
MAT_BPAINT_Y = plain_mat("bridge_paint_y", "", (0.75, 0.55, 0.08), 0.7, 0.0, 1.0)
MAT_BLED = plain_mat("bridge_led", "", (0.92, 0.92, 0.88), 0.3, 0.0, 1.0)
MAT_PYGLASS = glass("pylon_glass", (0.12, 0.26, 0.32), 0.05)
_gb = MAT_PYGLASS.node_tree.nodes["Principled BSDF"]
_gb.inputs["Emission Color"].default_value = (0.3, 0.72, 1.0, 1.0); _gb.inputs["Emission Strength"].default_value = 0.35
MAT_BEACON = bpy.data.materials.new("aviation_red"); MAT_BEACON.use_nodes = True
_bb = MAT_BEACON.node_tree.nodes["Principled BSDF"]
_bb.inputs["Base Color"].default_value = (0.6, 0.02, 0.01, 1); _bb.inputs["Emission Color"].default_value = (1, 0.05, 0.02, 1)
_bb.inputs["Emission Strength"].default_value = 6.0


def _b_loft(B, m, secs, cap0=True, cap1=True):
    """rings of equal vertex count (3D points), one after another -> closed tube"""
    n = len(secs[0]); V = [p for s in secs for p in s]; F = []
    for k in range(len(secs) - 1):
        a, b = k * n, (k + 1) * n
        F += [[a + i, a + (i + 1) % n, b + (i + 1) % n, b + i] for i in range(n)]
    if cap0: F.append(list(range(n))[::-1])
    if cap1: F.append([(len(secs) - 1) * n + i for i in range(n)])
    B.add(m, V, F)


def _b_cyl(B, m, a, b, r, n=10):
    ax, ay, az = a; d = (b[0] - ax, b[1] - ay, b[2] - az); L = math.sqrt(sum(q * q for q in d)) or 1
    w = (d[0] / L, d[1] / L, d[2] / L)
    t = (0, 0, 1) if abs(w[2]) < 0.9 else (1, 0, 0)
    u = (w[1] * t[2] - w[2] * t[1], w[2] * t[0] - w[0] * t[2], w[0] * t[1] - w[1] * t[0])
    ul = math.sqrt(sum(q * q for q in u)); u = tuple(q / ul for q in u)
    v = (w[1] * u[2] - w[2] * u[1], w[2] * u[0] - w[0] * u[2], w[0] * u[1] - w[1] * u[0])
    ring = lambda c: [tuple(c[j] + r * (math.cos(2 * math.pi * i / n) * u[j] + math.sin(2 * math.pi * i / n) * v[j])
                            for j in range(3)) for i in range(n)]
    _b_loft(B, m, [ring(a), ring(b)])


def _b_box(B, m, c, u, a_, b_, z0, z1):
    """box centred on c (x,y), long axis u (unit), half sizes a_ (along) b_ (across)"""
    nx, ny = -u[1], u[0]
    q = [(c[0] + u[0] * sa * a_ + nx * sb * b_, c[1] + u[1] * sa * a_ + ny * sb * b_) for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    _b_loft(B, m, [[(x, y, z0) for x, y in q], [(x, y, z1) for x, y in q]])


def _b_chamf(a_, b_, c_):
    """chamfered rectangle (octagon) half sizes a_ along, b_ across, chamfer c_ -> 8 local (along, across) points"""
    return [(a_, -b_ + c_), (a_, b_ - c_), (a_ - c_, b_), (-a_ + c_, b_), (-a_, b_ - c_), (-a_, -b_ + c_), (-a_ + c_, -b_), (a_ - c_, -b_)]


def _b_place(c, u, pts, z):
    nx, ny = -u[1], u[0]
    return [(c[0] + u[0] * a_ + nx * b_, c[1] + u[1] * a_ + ny * b_, z) for a_, b_ in pts]


def _b_frame(L, s):
    s = min(max(s, 0.0), L.length)
    p = L.interpolate(s); p0 = L.interpolate(max(0, s - 1.0)); p1 = L.interpolate(min(L.length, s + 1.0))
    dx, dy = p1.x - p0.x, p1.y - p0.y; d = math.hypot(dx, dy) or 1
    return (p.x, p.y), (dx / d, dy / d)


def _b_prof(prof, step, s):
    k = s / step; i = int(min(max(math.floor(k), 0), len(prof) - 2)); f = min(max(k - i, 0.0), 1.0)
    return prof[i] * (1 - f) + prof[i + 1] * f


def build_skyway(S):
    keep = area.buffer(S.get("margin", 160))
    L = {k: LineString(S[k]["pts"]) for k in ("nb", "sb")}
    step = S["step"]; D = S["box_depth"]; HW = S["half_width"]
    Z = {k: (lambda s, k=k: _b_prof(S[k]["profile"], step, s)) for k in L}
    B = MB()
    # ---------------------------------------------------------------- girders, barriers, rails, paint
    for k, Lk in L.items():
        other = L["sb" if k == "nb" else "nb"]
        n = int(Lk.length // 4.0) + 1
        ss = [min(i * 4.0, Lk.length) for i in range(n + 1)]
        runs, cur = [], []
        for s in ss:
            if keep.contains(Lk.interpolate(s)): cur.append(s)
            elif cur: runs.append(cur); cur = []
        if cur: runs.append(cur)
        for run in runs:
            if len(run) < 2: continue
            fr = []
            for s in run:
                c, u = _b_frame(Lk, s); z = Z[k](s)
                q = other.interpolate(other.project(Point(c))); nx, ny = -u[1], u[0]
                side = 1.0 if (q.x - c[0]) * nx + (q.y - c[1]) * ny > 0 else -1.0
                sep = math.hypot(q.x - c[0], q.y - c[1])
                hi = min(HW, sep / 2 - 0.15); ho = HW
                fr.append((s, c, u, z, side, hi, ho))

            def P(f, t, dz):
                s, c, u, z, side, hi, ho = f
                return (c[0] - u[1] * t * side, c[1] + u[0] * t * side, z + dz)     # t > 0 toward the median
            secs = [[P(f, t, dz) for t, dz in ((-f[6], 0.0), (f[5], 0.0), (f[5], -0.45), (3.6, -1.1), (2.9, -D), (-2.9, -D),
                                               (-3.6, -1.1), (-f[6], -0.45))] for f in fr]
            _b_loft(B, MAT_BCON, secs)
            # road surface + barriers (single slope, 0.85 m) + galvanized two-tube rail on top
            V, F = [], []
            for f in fr:
                o = len(V); V += [P(f, -f[6] + 0.5, 0.02), P(f, f[5] - 0.5, 0.02)]
                if o: F.append([o - 2, o - 1, o + 1, o])
            B.add(MAT_ASPH, V, F)
            for sg in (-1, 1):
                e = (lambda f: -f[6]) if sg < 0 else (lambda f: f[5])
                secs = [[P(f, e(f), 0.0), P(f, e(f) - sg * 0.55, 0.0), P(f, e(f) - sg * 0.38, 0.12), P(f, e(f) - sg * 0.24, 0.86),
                         P(f, e(f), 0.86)] for f in fr]
                _b_loft(B, MAT_BCON, secs)
                for hz in (1.08, 1.36):
                    secs = [[P(f, e(f) - sg * 0.12 + dt, hz + dz) for dt, dz in ((-0.05, -0.05), (0.05, -0.05), (0.05, 0.05), (-0.05, 0.05))]
                            for f in fr]
                    _b_loft(B, MAT_BRAIL, secs)
                for f in fr[::1]:
                    c0 = P(f, e(f) - sg * 0.12, 0.86); _b_box(B, MAT_BRAIL, c0[:2], f[2], 0.05, 0.05, c0[2], c0[2] + 0.55)
            # brushed-aluminium LED light poles on the outer barrier, one arm out over the lanes
            for f in fr:
                if f[0] % 52.0 >= 4.0: continue
                b0 = P(f, -f[6] + 0.3, 0.86); b1 = P(f, -f[6] + 0.3, 12.0); a1 = P(f, -f[6] + 2.8, 12.35)
                _b_cyl(B, MAT_BRAIL, b0, b1, 0.11, 8); _b_cyl(B, MAT_BRAIL, (b1[0], b1[1], b1[2] - 0.2), a1, 0.06, 6)
                _b_box(B, MAT_BRAIL, P(f, -f[6] + 0.3, 0.86)[:2], f[2], 0.22, 0.22, b0[2], b0[2] + 0.35)
                acr = (-f[2][1] * f[4], f[2][0] * f[4])
                _b_box(B, MAT_BRAIL, a1[:2], acr, 0.45, 0.18, a1[2] - 0.12, a1[2] + 0.02)
                _b_box(B, MAT_BLED, P(f, -f[6] + 2.8, 0)[:2], acr, 0.36, 0.12, a1[2] - 0.13, a1[2] - 0.12)
            # paint: white edge line, two dashed lane lines, yellow inner edge line
            for t0, mt, dash in ((lambda f: -f[6] + 0.5 + 3.05, MAT_BPAINT_W, False), (lambda f: -f[6] + 0.5 + 3.05 + 3.66, MAT_BPAINT_W, True),
                                 (lambda f: -f[6] + 0.5 + 3.05 + 7.32, MAT_BPAINT_W, True), (lambda f: min(-f[6] + 0.5 + 3.05 + 10.98, f[5] - 0.9), MAT_BPAINT_Y, False)):
                V, F = [], []
                for a_, b_ in zip(fr, fr[1:]):
                    if dash and (a_[0] % 12.0) >= 3.0: continue
                    o = len(V)
                    V += [P(a_, t0(a_) - 0.075, 0.035), P(a_, t0(a_) + 0.075, 0.035), P(b_, t0(b_) + 0.075, 0.035), P(b_, t0(b_) - 0.075, 0.035)]
                    F.append([o, o + 1, o + 2, o + 3])
                if V: B.add(mt, V, F)
    # ---------------------------------------------------------------- pylon position (median, between the girders)
    PY = Point(*S["pylon_xy"])
    spn = L["nb"].project(PY); cn, un = _b_frame(L["nb"], spn)
    sps = L["sb"].project(Point(cn)); cs, us = _b_frame(L["sb"], sps)
    pc = ((cn[0] + cs[0]) / 2, (cn[1] + cs[1]) / 2); pu = (un[0] + us[0], un[1] + us[1]); _l = math.hypot(*pu); pu = (pu[0] / _l, pu[1] / _l)
    zdeck = (Z["nb"](spn) + Z["sb"](sps)) / 2
    show_pylon = area.buffer(S.get("pylon_margin", 700)).contains(Point(pc))
    # ---------------------------------------------------------------- approach piers (one column per girder)
    for k, Lk in L.items():
        sp = Lk.project(Point(pc)); ms, ap = S["main_span"], S["approach_span"]
        st = []
        for sg in (-1, 1):
            s = sp + sg * ms
            while 0 < s < Lk.length: st.append(s); s += sg * ap
        for s in st:
            c, u = _b_frame(Lk, s)
            if not keep.contains(Point(c)): continue
            ztop = Z[k](s) - D; g = TZ(*c)
            if ztop - g < 2.5: continue
            big = abs(abs(s - sp) - S["main_span"]) < 1
            a_, b_ = (2.2, 1.6) if big else (1.7, 1.25)
            col = _b_chamf(a_, b_, 0.45)
            cap = _b_chamf(a_ + 0.3, 3.1, 0.6)
            secs = [_b_place(c, u, col, g - 1.0), _b_place(c, u, col, ztop - 2.6), _b_place(c, u, cap, ztop - 0.25)]
            _b_loft(B, MAT_BPIER, secs)
            for sb_ in (-1.6, 1.6):          # bearings
                nx, ny = -u[1], u[0]
                _b_box(B, MAT_BRAIL, (c[0] + nx * sb_, c[1] + ny * sb_), u, 0.45, 0.45, ztop - 0.25, ztop)
    if show_pylon:
        _build_pylon(B, S, L, Z, pc, pu, zdeck)
    B.done("skyway", "bridge")


def _build_pylon(B, S, L, Z, pc, pu, zdeck):
    D = S["box_depth"]; zund = zdeck - D; zfoot = zund - S["lower_pylon"]; ztop = zdeck + S["pylon_above_deck"]
    zpyr = ztop - 6.0; zglass = ztop - S["glass_height"]
    # lower shaft: octagonal 15.8 x 8.53 for the first 9.14 m, tapering to 8.84 x 4.06 under the deck
    lo = lambda a_, b_: _b_chamf(a_, b_, min(a_, b_) * 0.35)
    _b_loft(B, MAT_BPIER, [_b_place(pc, pu, lo(7.9, 4.265), zfoot), _b_place(pc, pu, lo(7.9, 4.265), zfoot + 9.14),
                           _b_place(pc, pu, lo(5.6, 2.7), zund - 12), _b_place(pc, pu, lo(4.42, 2.03), zdeck)])
    # upper shaft: cruciform (recess 2.3 m wide, 0.5 m deep in the middle of each face), 8.84 -> 6.30 long, 4.06 wide
    def cruc(a_, b_=2.03, r=1.15, d=0.5):
        return [(a_, -b_), (a_, -r), (a_ - d, -r), (a_ - d, r), (a_, r), (a_, b_), (r, b_), (r, b_ - d), (-r, b_ - d), (-r, b_),
                (-a_, b_), (-a_, r), (-a_ + d, r), (-a_ + d, -r), (-a_, -r), (-a_, -b_), (-r, -b_), (-r, -b_ + d), (r, -b_ + d), (r, -b_)]
    A = lambda z: 4.42 + (3.15 - 4.42) * (z - zdeck) / (zpyr - zdeck)
    lv = [zdeck + i * (zpyr - zdeck) / 12 for i in range(13)]
    _b_loft(B, MAT_BCON, [_b_place(pc, pu, cruc(A(z)), z) for z in lv])
    # glass strips in the four recesses (top 60 m), mullions every 1.4 m, glass pyramid cap
    nrow = int((zpyr - zglass) / 1.4)
    for face in range(4):
        def gp(z, w, out=0.15):
            a_ = A(z)
            return {0: [(a_ - 0.5 + out, -w), (a_ - 0.5 + out, w)], 1: [(w, 2.03 - 0.5 + out), (-w, 2.03 - 0.5 + out)],
                    2: [(-a_ + 0.5 - out, w), (-a_ + 0.5 - out, -w)], 3: [(-w, -2.03 + 0.5 - out), (w, -2.03 + 0.5 - out)]}[face]
        V = []; F = []
        for z in (zglass, zpyr):
            V += _b_place(pc, pu, gp(z, 1.15), z)
        F.append([0, 1, 3, 2]); B.add(MAT_PYGLASS, V, F)
        for i in range(nrow + 1):
            z = zglass + i * 1.4
            p0, p1 = _b_place(pc, pu, gp(z, 1.15, 0.22), z)
            V = [p0, p1, (p1[0], p1[1], z + 0.08), (p0[0], p0[1], z + 0.08)]
            B.add(MAT_BRAIL, V, [[0, 1, 2, 3]])
    rect = [(A(zpyr), -2.03), (A(zpyr), 2.03), (-A(zpyr), 2.03), (-A(zpyr), -2.03)]
    _b_loft(B, MAT_BRAIL, [_b_place(pc, pu, rect, zpyr), _b_place(pc, pu, rect, zpyr + 0.6)])
    V = _b_place(pc, pu, [(A(zpyr) - 0.1, -1.93), (A(zpyr) - 0.1, 1.93), (-A(zpyr) + 0.1, 1.93), (-A(zpyr) + 0.1, -1.93)], zpyr + 0.6)
    V.append((pc[0], pc[1], ztop))
    B.add(MAT_PYGLASS, V, [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.35, location=(pc[0], pc[1], ztop + 0.3)); _o = bpy.context.active_object
    _o.data.materials.append(MAT_BEACON)
    for uc in list(_o.users_collection): uc.objects.unlink(_o)
    coll("bridge").objects.link(_o)
    # stays: 20, each from a deck anchorage on one side, through its cradle in the pylon, to the mirror anchorage
    zc0 = ztop - 9.0 - (S["n_stays"] - 1) * S["cradle_step"]
    for k in range(S["n_stays"]):
        d = S["anchor_first"] + k * S["anchor_step"]; zc = zc0 + k * S["cradle_step"]
        r = 0.23 if k < 6 else 0.255
        ends = []
        for sg in (-1, 1):
            ax, ay = pc[0] + pu[0] * sg * d, pc[1] + pu[1] * sg * d
            sn = L["nb"].project(Point(ax, ay)); ss_ = L["sb"].project(Point(ax, ay))
            cN, _u = _b_frame(L["nb"], sn); cS, _u2 = _b_frame(L["sb"], ss_)
            zd = (Z["nb"](sn) + Z["sb"](ss_)) / 2
            A3 = ((cN[0] + cS[0]) / 2, (cN[1] + cS[1]) / 2, zd - 0.2)
            ends.append(A3)
            _b_cyl(B, MAT_STAY, A3, (pc[0], pc[1], zc), r)
            _b_cyl(B, MAT_STAY, A3, (A3[0] + (pc[0] - A3[0]) * 0.03, A3[1] + (pc[1] - A3[1]) * 0.03, A3[2] + (zc - A3[2]) * 0.03), r * 1.6)  # anti-vandal pipe
            # delta frame: anchor block + struts down to the inner bottom corner of each girder + a top tie to each deck edge
            _b_box(B, MAT_BCON, A3[:2], pu, 0.9, 0.9, zd - 1.4, zd - 0.1)
            for cc, zz in ((cN, Z["nb"](sn)), (cS, Z["sb"](ss_))):
                vx, vy = A3[0] - cc[0], A3[1] - cc[1]; vl = math.hypot(vx, vy) or 1; vx, vy = vx / vl, vy / vl
                bot = (cc[0] + vx * 2.9, cc[1] + vy * 2.9, zz - D + 0.2)
                edge = (cc[0] + vx * min(S["half_width"], vl - 0.2), cc[1] + vy * min(S["half_width"], vl - 0.2), zz - 0.35)
                _b_cyl(B, MAT_BCON, (A3[0], A3[1], zd - 1.0), bot, 0.32, 6)
                _b_cyl(B, MAT_BCON, (A3[0], A3[1], zd - 0.5), edge, 0.25, 6)


_BR_DONE = []
for _f in sorted(_bglob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "*_bridge.json"))):
    _S = _bj.load(open(_f))
    _cov = unary_union([LineString(_S[k]["pts"]).buffer(5) for k in ("nb", "sb")])
    if not _cov.intersects(area.buffer(_S.get("pylon_margin", 700))): continue
    bridges[:] = [b_ for b_ in bridges if not _cov.contains(b_[0])]
    if _S["key"] == "skyway": build_skyway(_S)
    _BR_DONE.append(_S["key"])
print("photoreal bridges:", _BR_DONE)
