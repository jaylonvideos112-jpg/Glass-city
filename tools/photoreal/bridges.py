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


def _sus_cable_z(S, s, Z):
    """main cable height at chainage s (main span parabola, straight-ish side spans down to the anchorage houses)"""
    t1, t2 = S["towers"]; sm = (t1 + t2) / 2; h = (t2 - t1) / 2
    if t1 <= s <= t2:
        return S["cable_mid_z"] + (S["saddle_z"] - S["cable_mid_z"]) * ((s - sm) / h) ** 2
    if s < t1: a, f = t1 - S["side_span"], (s - (t1 - S["side_span"])) / S["side_span"]
    else: a, f = t2 + S["side_span"], ((t2 + S["side_span"]) - s) / S["side_span"]
    za = Z(a) + 6.0
    return za + (S["saddle_z"] - za) * f - 1.6 * 4 * f * (1 - f)


def build_suspension(S):
    keep = area.buffer(S.get("margin", 200))
    L = LineString(S["pts"]); step = S["step"]
    Z = lambda s: _b_prof(S["profile"], step, s)
    t1, t2 = S["towers"]; a1, a2 = t1 - S["side_span"], t2 + S["side_span"]
    RH, CH, WH = S["road_half"], S["cable_half"], S["walk_half"]
    B = MB()
    MAT_AWB = S.get("_mat")

    def P(s, t, dz):
        c, u = _b_frame(L, s); return (c[0] - u[1] * t, c[1] + u[0] * t, Z(s) + dz)
    ss = [i * 3.0 for i in range(int(L.length // 3.0) + 1)] + [L.length]
    ss = [s for s in ss if keep.contains(Point(P(s, 0, 0)[:2]))]
    if len(ss) < 2: return

    def runs(lo, hi, st=3.0):
        r = [s for s in ss if lo <= s <= hi]
        return r if len(r) > 1 else []

    def sweep(m, ring, r):
        if len(r) > 1: _b_loft(B, m, [[P(s, t, dz) for t, dz in ring] for s in r])
    # ---------------------------------------------------------------- deck, sidewalks, paint, railings
    sweep(MAT_BCON, [(-RH, 0), (RH, 0), (RH, -0.45), (-RH, -0.45)], ss)
    for sg in (-1, 1):
        sweep(MAT_SIDE, [(sg * (CH + 0.45), 0.2), (sg * WH, 0.2), (sg * WH, -0.3), (sg * (CH + 0.45), -0.3)], ss)
        sweep(MAT_BCON, [(sg * RH, 0.0), (sg * (RH + 0.25), 0.0), (sg * (RH + 0.25), 0.22), (sg * RH, 0.15)], ss)   # curb
        sweep(MAT_BCON, [(sg * (RH + 0.25), -0.45), (sg * (CH + 0.45), -0.45), (sg * (CH + 0.45), 0.0), (sg * (RH + 0.25), 0.0)], ss)
        # outer railing: top rail, bottom rail, pickets every 0.3 m, posts every 2.4 m
        for hz in (0.32, 1.12):
            sweep(MAT_AWB, [(sg * (WH - 0.1) + dt, hz + dz) for dt, dz in ((-0.04, -0.04), (0.04, -0.04), (0.04, 0.04), (-0.04, 0.04))], ss)
        s = ss[0]
        while s < ss[-1]:
            c = P(s, sg * (WH - 0.1), 0.2); _, u = _b_frame(L, s)
            if abs((s / 2.4) - round(s / 2.4)) < 0.07: _b_box(B, MAT_AWB, c[:2], u, 0.07, 0.07, c[2], c[2] + 1.0)
            else: _b_box(B, MAT_AWB, c[:2], u, 0.012, 0.012, c[2] + 0.12, c[2] + 0.92)
            s += 0.3
        # light poles every 40 m on the girder line (sidewalk side)
        s = math.ceil(ss[0] / 40.0) * 40.0
        while s < ss[-1]:
            b0 = P(s, sg * (CH + 0.7), 0.2); b1 = P(s, sg * (CH + 0.7), 9.0); a_ = P(s, sg * (CH - 1.6), 9.3)
            _b_cyl(B, MAT_AWB, b0, b1, 0.1, 8); _b_cyl(B, MAT_AWB, (b1[0], b1[1], b1[2] - 0.2), a_, 0.05, 6)
            _, u = _b_frame(L, s); acr = (-u[1], u[0])
            _b_box(B, MAT_POLEB, a_[:2], acr, 0.4, 0.16, a_[2] - 0.12, a_[2] + 0.02)
            _b_box(B, MAT_BLED, a_[:2], acr, 0.32, 0.1, a_[2] - 0.13, a_[2] - 0.12)
            s += 40.0
    V, F = [], []
    for s in ss:
        o = len(V); V += [P(s, -RH + 0.05, 0.02), P(s, RH - 0.05, 0.02)]
        if o: F.append([o - 2, o - 1, o + 1, o])
    B.add(MAT_ASPH, V, F)
    sweep(MAT_BCON, [(-0.3, 0.0), (0.3, 0.0), (0.12, 0.85), (-0.12, 0.85)], ss)          # concrete median barrier
    for t0, mt, dash in ((-0.55, MAT_BPAINT_Y, False), (0.55, MAT_BPAINT_Y, False), (-4.4, MAT_BPAINT_W, True), (4.4, MAT_BPAINT_W, True),
                         (-RH + 0.35, MAT_BPAINT_W, False), (RH - 0.35, MAT_BPAINT_W, False)):
        V, F = [], []
        for a_, b_ in zip(ss, ss[1:]):
            if dash and (a_ % 12.0) >= 3.0: continue
            o = len(V); V += [P(a_, t0 - 0.06, 0.035), P(a_, t0 + 0.06, 0.035), P(b_, t0 + 0.06, 0.035), P(b_, t0 - 0.06, 0.035)]
            F.append([o, o + 1, o + 2, o + 3])
        if V: B.add(mt, V, F)
    # ---------------------------------------------------------------- suspended spans: through plate girders, floor beams
    sus = runs(a1, a2)
    for sg in (-1, 1):
        sweep(MAT_AWB, [(sg * CH - 0.2, -1.7), (sg * CH + 0.2, -1.7), (sg * CH + 0.2, 2.1), (sg * CH - 0.2, 2.1)], sus)
        sweep(MAT_AWB, [(sg * CH - 0.45, 2.1), (sg * CH + 0.45, 2.1), (sg * CH + 0.45, 2.3), (sg * CH - 0.45, 2.3)], sus)
        sweep(MAT_AWB, [(sg * CH - 0.45, -1.9), (sg * CH + 0.45, -1.9), (sg * CH + 0.45, -1.7), (sg * CH - 0.45, -1.7)], sus)
    if sus:
        s = sus[0]
        while s < sus[-1]:
            _, u = _b_frame(L, s)
            for sg in (-1, 1):
                for side in (-1, 1):        # web stiffeners, both faces
                    c = P(s, sg * CH + side * 0.26, 0)
                    _b_box(B, MAT_AWB, c[:2], u, 0.1, 0.06, c[2] - 1.7, c[2] + 2.1)
            if abs((s - a1) / S["hanger_step"] - round((s - a1) / S["hanger_step"])) < 0.13:
                c = P(s, 0, 0); _b_box(B, MAT_AWB, c[:2], (-u[1], u[0]), WH - 0.3, 0.25, c[2] - 1.6, c[2] - 0.45)   # floor beam
            s += 1.5
    # ---------------------------------------------------------------- approaches: deck plate girders on bents; the old Warren deck-truss
    # spans next to the anchorages were replaced (2010s rehab) by two-span multi-girder units on steel bents atop Piers B and E
    tr = S["truss_spans"] * S["truss_len"]
    for sg in (-1, 1):                       # curb-top metal railing between road and walk outside the suspended spans
        for lo, hi in ((0, a1), (a2, L.length)):
            r = runs(lo, hi)
            for hz in (0.55, 1.05):
                sweep(MAT_AWB, [(sg * (RH + 0.15) + dt, hz + dz) for dt, dz in ((-0.04, -0.04), (0.04, -0.04), (0.04, 0.04), (-0.04, 0.04))], r)
            for s in r[::1]:
                q = P(s, sg * (RH + 0.15), 0.22); _, u = _b_frame(L, s)
                _b_box(B, MAT_AWB, q[:2], u, 0.05, 0.05, q[2], q[2] + 0.85)
    for lo, hi, nsp in ((0, a1 - tr, S["west_spans"]), (a2 + tr, L.length, S["east_spans"])):
        r = runs(lo, hi)
        for tg in (-7.5, -2.5, 2.5, 7.5):
            sweep(MAT_AWB, [(tg - 0.25, -0.45), (tg + 0.25, -0.45), (tg + 0.25, -2.7), (tg - 0.25, -2.7)], r)
            sweep(MAT_AWB, [(tg - 0.35, -2.9), (tg + 0.35, -2.9), (tg + 0.35, -2.7), (tg - 0.35, -2.7)], r)
        for i in range(1, nsp):
            s = lo + (hi - lo) * i / nsp
            if not keep.contains(Point(P(s, 0, 0)[:2])): continue
            c, u = _b_frame(L, s); g = TZ(*c); zc = Z(s) - 2.9
            if zc - g < 3.0: continue
            for tc in (-6.0, 6.0):
                q = P(s, tc, 0); _b_box(B, MAT_BPIER, q[:2], u, 0.8, 0.8, g - 0.5, zc - 1.5)
            _b_box(B, MAT_BPIER, c, (-u[1], u[0]), 10.0, 0.9, zc - 1.5, zc)
    for lo, hi in ((a1 - tr, a1), (a2, a2 + tr)):
        r = runs(lo, hi)
        for tg in (-9.0, -6.75, -4.5, -2.25, 0.0, 2.25, 4.5, 6.75, 9.0):           # multi-girder (rolled beams) unit
            sweep(MAT_AWB, [(tg - 0.12, -0.45), (tg + 0.12, -0.45), (tg + 0.12, -2.4), (tg - 0.12, -2.4)], r)
            sweep(MAT_AWB, [(tg - 0.25, -2.55), (tg + 0.25, -2.55), (tg + 0.25, -2.4), (tg - 0.25, -2.4)], r)
        for s in (lo, (lo + hi) / 2, hi):
            if not keep.contains(Point(P(s, 0, 0)[:2])): continue
            c, u = _b_frame(L, s); g = TZ(*c); zb = Z(s) - 2.55
            if zb - g < 1.5: continue
            zp = min(zb - 1.2, max(g + 2.0, zb - 9.0))                # concrete pier, steel bent on top
            _b_box(B, MAT_BPIER, c, u, 1.6, 9.5, g - 0.5, zp)
            for tc in (-7.5, 0.0, 7.5):
                q = P(s, tc, 0); _b_box(B, MAT_AWB, q[:2], u, 0.45, 0.45, zp, zb - 1.0)
            _b_box(B, MAT_AWB, c, (-u[1], u[0]), 10.5, 0.55, zb - 1.0, zb)
    # ---------------------------------------------------------------- anchorage houses
    for sa, sgn in ((a1, -1), (a2, 1)):
        c, u = _b_frame(L, sa)
        if not keep.contains(Point(c)): continue
        g = TZ(*c); z = Z(sa)
        _b_loft(B, MAT_BPIER, [_b_place(c, u, _b_chamf(9.0, WH + 1.0, 1.0), g - 1.0), _b_place(c, u, _b_chamf(9.0, WH + 1.0, 1.0), z - 0.5)])
        for sg in (-1, 1):
            q = P(sa + sgn * 2.0, sg * CH, 0)
            _b_loft(B, MAT_BPIER, [_b_place(q[:2], u, _b_chamf(6.0, 0.75, 0.2), z), _b_place(q[:2], u, _b_chamf(6.0, 0.75, 0.2), z + 6.5),
                                   _b_place(q[:2], u, _b_chamf(4.5, 0.6, 0.2), z + 8.0)])
    # ---------------------------------------------------------------- towers (sky-blue riveted steel, lattice struts)
    for st in (t1, t2):
        c, u = _b_frame(L, st)
        if not area.buffer(S.get("tower_margin", 700)).contains(Point(c)): continue
        g = TZ(*c); zt = S["tower_top_z"]; zd = Z(st)
        _b_loft(B, MAT_BPIER, [_b_place(c, u, _b_chamf(4.5, 14.0, 2.5), g - 2.0), _b_place(c, u, _b_chamf(4.5, 14.0, 2.5), 3.5),
                               _b_place(c, u, _b_chamf(3.6, 13.0, 1.5), 4.5)])
        legs = []
        for sg in (-1, 1):
            q = P(st, sg * CH, 0)[:2]
            secs = [_b_place(q, u, _b_chamf(1.7, 1.25, 0.25), 4.5), _b_place(q, u, _b_chamf(1.25, 0.95, 0.2), zt - 2.0)]
            _b_loft(B, MAT_AWB, secs)
            for zb in range(6, int(zt - 3), 4):                                  # riveted splice bands
                f_ = (zb - 4.5) / (zt - 6.5)
                _b_loft(B, MAT_AWB, [_b_place(q, u, _b_chamf(1.7 - 0.45 * f_ + 0.06, 1.25 - 0.3 * f_ + 0.06, 0.25), zb),
                                     _b_place(q, u, _b_chamf(1.7 - 0.45 * f_ + 0.06, 1.25 - 0.3 * f_ + 0.06, 0.25), zb + 0.35)])
            _b_loft(B, MAT_AWB, [_b_place(q, u, _b_chamf(1.6, 1.2, 0.2), zt - 2.0), _b_place(q, u, _b_chamf(1.6, 1.2, 0.2), zt - 0.6),
                                 _b_place(q, u, _b_chamf(0.9, 0.7, 0.1), zt)])  # saddle house
            legs.append(q)
        acr = (-u[1], u[0])

        def strut(z0, z1, rise):
            """latticed strut between the legs: arched top and bottom chords, X lattice between"""
            n = 12; pts = []
            for i in range(n + 1):
                f = i / n; t = -CH + 1.0 + (2 * CH - 2.0) * f; a = rise * 4 * f * (1 - f)
                pts.append((t, z0 + a, z1 + a))
            for i in range(n):
                (ta, b0, t0_), (tb, b1, t1_) = pts[i], pts[i + 1]
                for zz0, zz1 in ((b0, b1), (t0_, t1_)):
                    for du in (-0.55, 0.55):
                        A_ = (c[0] + acr[0] * ta + u[0] * du, c[1] + acr[1] * ta + u[1] * du, zz0)
                        B_ = (c[0] + acr[0] * tb + u[0] * du, c[1] + acr[1] * tb + u[1] * du, zz1)
                        _b_cyl(B, MAT_AWB, A_, B_, 0.2, 4)
                for du in (-0.55, 0.55):
                    for (za, zb_) in ((b0 + 0.2, t1_ - 0.2), (t0_ - 0.2, b1 + 0.2)):
                        A_ = (c[0] + acr[0] * ta + u[0] * du, c[1] + acr[1] * ta + u[1] * du, za)
                        B_ = (c[0] + acr[0] * tb + u[0] * du, c[1] + acr[1] * tb + u[1] * du, zb_)
                        _b_cyl(B, MAT_AWB, A_, B_, 0.07, 4)
        strut(zd + 6.8, zd + 9.6, 0.9)
        strut(zt - 8.5, zt - 4.0, 0.9)
        strut(zd - 9.0, zd - 3.0, 0.0)
    # ---------------------------------------------------------------- main cables + paired suspenders
    lo_, hi_ = max(a1, ss[0]), min(a2, ss[-1])
    if hi_ > lo_:
        for sg in (-1, 1):
            s = lo_; prev = None
            while True:
                q = P(s, sg * CH, 0); p3 = (q[0], q[1], _sus_cable_z(S, s, Z))
                if prev: _b_cyl(B, MAT_AWB, prev, p3, 0.2, 10)
                prev = p3
                if s >= hi_: break
                s = min(hi_, s + 2.0)
        k0 = math.ceil((lo_ - a1) / S["hanger_step"])
        s = a1 + k0 * S["hanger_step"]
        while s <= hi_:
            if min(abs(s - t1), abs(s - t2), abs(s - a1), abs(s - a2)) > 2.0:
                for sg in (-1, 1):
                    zc = _sus_cable_z(S, s, Z) - 0.2
                    for du in (-0.22, 0.22):
                        q = P(s + du, sg * CH, 2.3)
                        if zc - q[2] > 0.3: _b_cyl(B, MAT_HANGER, q, (q[0], q[1], zc), 0.03, 5)
            s += S["hanger_step"]
    B.done(S["key"], "bridge")


def build_arch_bascule(S):
    """closed-spandrel concrete arch approaches + steel double-leaf bascule on two piers with octagonal control houses"""
    keep = area.buffer(S.get("margin", 200))
    L = LineString(S["pts"]); step = S["step"]
    Z = lambda s: _b_prof(S["profile"], step, s)
    H, RH, WK, WZ = S["half"], S["road_half"], S["walk"], S["water_z"]
    B = MB()

    def P(s, t, dz, absz=None):
        c, u = _b_frame(L, s); return (c[0] - u[1] * t, c[1] + u[0] * t, (Z(s) + dz) if absz is None else absz)

    def seq(a, b, st=2.0):
        n = max(1, int(math.ceil((b - a) / st)))
        return [a + (b - a) * i / n for i in range(n + 1)]

    def sweep(m, ring, r):
        if len(r) > 1: _b_loft(B, m, [[P(s, t, dz) for t, dz in ring] for s in r])
    if not keep.intersects(L): return
    spans = S["spans"]
    fixed = [sp for sp in spans if sp[0] != "bascule"]
    # ---------------------------------------------------------------- deck slab, sidewalks, curbs, road + paint (the whole length)
    allr = seq(0, L.length, 3.0)
    for sp in fixed:
        r = seq(sp[1], sp[2], 3.0)
        sweep(MAT_ARCH, [(-H, -0.25), (H, -0.25), (H, -0.9), (-H, -0.9)], r)
    for sg in (-1, 1):
        for sp in fixed:
            r = seq(sp[1], sp[2], 3.0)
            sweep(MAT_SIDE, [(sg * (H - 0.35 - WK), 0.18), (sg * (H - 0.35), 0.18), (sg * (H - 0.35), -0.25), (sg * (H - 0.35 - WK), -0.25)], r)
            sweep(MAT_BCON, [(sg * RH, 0.0), (sg * (H - 0.35 - WK), 0.0), (sg * (H - 0.35 - WK), 0.2), (sg * RH, 0.2)], r)
    V, F = [], []
    for sp in fixed:
        for i, s in enumerate(seq(sp[1], sp[2], 3.0)):
            o = len(V); V += [P(s, -RH, 0.0), P(s, RH, 0.0)]
            if i: F.append([o - 2, o - 1, o + 1, o])
    B.add(MAT_ASPH, V, F)
    for t0, mt, dash in ((-1.9, MAT_BPAINT_Y, False), (-1.65, MAT_BPAINT_Y, True), (1.65, MAT_BPAINT_Y, True), (1.9, MAT_BPAINT_Y, False),
                         (-5.6, MAT_BPAINT_W, True), (5.6, MAT_BPAINT_W, True), (-RH + 0.3, MAT_BPAINT_W, False), (RH - 0.3, MAT_BPAINT_W, False)):
        V, F = [], []
        for a_, b_ in zip(allr, allr[1:]):
            if dash and (a_ % 12.0) >= 3.0: continue
            o = len(V); V += [P(a_, t0 - 0.06, 0.03), P(a_, t0 + 0.06, 0.03), P(b_, t0 + 0.06, 0.03), P(b_, t0 - 0.06, 0.03)]
            F.append([o, o + 1, o + 2, o + 3])
        if V: B.add(mt, V, F)
    # ---------------------------------------------------------------- arches: spandrel walls with elliptical openings, vaults, piers with cutwaters
    for sp in spans:
        kind, s0, s1 = sp[0], sp[1], sp[2]
        if kind == "arches":
            n = sp[3]; pw = 3.4; span = (s1 - s0) / n
            top = [(s, Z(s) - 0.9) for s in seq(s0, s1, 2.0)]
            wall = Polygon([(s0, WZ - 0.5)] + top + [(s1, WZ - 0.5)])
            holes = []
            for k in range(n):
                a = s0 + k * span + (pw / 2 if k else 0.0); b = s0 + (k + 1) * span - (pw / 2 if k < n - 1 else 0.0)
                zs = WZ + 0.8; rise = min(Z((a + b) / 2) - 2.2 - zs, (b - a) * 0.32)
                arc = [((a + b) / 2 + (b - a) / 2 * math.cos(math.pi * i / 24), zs + rise * math.sin(math.pi * i / 24)) for i in range(25)]
                holes.append(Polygon(arc + [(b, WZ - 0.6), (a, WZ - 0.6)][::-1]))
                for sg in (-1, 1):     # vault soffit
                    pass
                Vv = []; Fv = []
                for i, (ss_, zz) in enumerate(arc):
                    o = len(Vv); Vv += [P(ss_, -H + 0.2, 0, zz), P(ss_, H - 0.2, 0, zz)]
                    if i: Fv.append([o - 2, o - 1, o + 1, o])
                B.add(MAT_ARCH, Vv, Fv)
                if k:                  # pier with pointed cutwaters both faces
                    pc = s0 + k * span
                    c, u = _b_frame(L, pc)
                    prof_ = [(pw / 2, -H), (pw / 2, H), (0, H + 2.6), (-pw / 2, H), (-pw / 2, -H), (0, -H - 2.6)]
                    _b_loft(B, MAT_ARCH, [_b_place(c, u, prof_, WZ - 2.0), _b_place(c, u, prof_, zs + 0.6),
                                          _b_place(c, u, [(pw / 2 - 0.15, -H + 0.2), (pw / 2 - 0.15, H - 0.2), (0, H + 0.4), (-pw / 2 + 0.15, H - 0.2),
                                                          (-pw / 2 + 0.15, -H + 0.2), (0, -H - 0.4)], zs + 1.8)])
            wall = wall.difference(unary_union(holes))
            for sg in (-1, 1):
                for tr in tris(wall):
                    B.add(MAT_ARCH, [P(x, sg * H, 0, z) for x, z in tr], [[0, 1, 2]])
                # cornice band + belt course
                sweep(MAT_ARCH, [(sg * (H + 0.25), -0.25), (sg * (H - 0.1), -0.25), (sg * (H - 0.1), -1.1), (sg * (H + 0.25), -1.1)], seq(s0, s1, 2.0))
        elif kind == "beam":
            r = seq(s0, s1, 2.0)
            for sg in (-1, 1):
                sweep(MAT_ARCH, [(sg * (H - 0.6), -0.9), (sg * H, -0.9), (sg * H, -2.0), (sg * (H - 0.6), -2.0)], r)
            for s_ in (s0 + 0.8, s1 - 0.8):
                c, u = _b_frame(L, s_); _b_box(B, MAT_ARCH, c, u, 0.8, H, WZ - 1.0, Z(s_) - 0.9)
        elif kind == "pier":
            c, u = _b_frame(L, (s0 + s1) / 2); hl = (s1 - s0) / 2
            prof_ = [(hl, -H - 3.0), (hl, H + 3.0), (hl - 3, H + 5.5), (-hl + 3, H + 5.5), (-hl, H + 3.0), (-hl, -H - 3.0), (-hl + 3, -H - 5.5), (hl - 3, -H - 5.5)]
            zd = Z((s0 + s1) / 2)
            _b_loft(B, MAT_ARCH, [_b_place(c, u, prof_, WZ - 2.0), _b_place(c, u, prof_, zd - 0.25)])
            # pier deck (concrete) across the full width + balustrade around the overhangs comes with the railing pass
            Vp = _b_place(c, u, prof_, zd + 0.02)
            B.add(MAT_BCON, Vp, [list(range(len(prof_)))])
    # ---------------------------------------------------------------- bascule: two rolling leaves, 4 girders each, steel grid deck
    for sp in spans:
        if sp[0] != "bascule": continue
        s0, s1 = sp[1], sp[2]; sm = (s0 + s1) / 2
        for a, b in ((s0, sm - 0.05), (sm + 0.05, s1)):
            r = seq(a, b, 2.0)
            V, F = [], []
            for i, s_ in enumerate(r):
                o = len(V); V += [P(s_, -RH, 0.0), P(s_, RH, 0.0)]
                if i: F.append([o - 2, o - 1, o + 1, o])
            B.add(MAT_GRID, V, F)
            sweep(MAT_BSTEEL, [(-H + 0.3, -0.05), (H - 0.3, -0.05), (H - 0.3, -0.35), (-H + 0.3, -0.35)], r)
            for tg in (-9.0, -3.0, 3.0, 9.0):
                secs = []
                for s_ in r:
                    f = abs(s_ - (s0 if a == s0 else s1)) / (sm - s0)       # 0 at the pier, 1 at the tip
                    dpt = 2.8 - 1.6 * f
                    secs.append([P(s_, tg + dt, dz) for dt, dz in ((-0.3, -0.35), (0.3, -0.35), (0.3, -0.35 - dpt), (-0.3, -0.35 - dpt))])
                _b_loft(B, MAT_BSTEEL, secs)
            for sg in (-1, 1):         # crash barrier road | walk, steel walk plate, pipe handrail
                sweep(MAT_BCON, [(sg * RH, 0.0), (sg * (RH + 0.45), 0.0), (sg * (RH + 0.32), 0.82), (sg * RH, 0.82)], r)
                V, F = [], []
                for i, s_ in enumerate(r):
                    o = len(V); V += [P(s_, sg * (RH + 0.45), 0.05), P(s_, sg * (H - 0.35), 0.05)]
                    if i: F.append([o - 2, o - 1, o + 1, o])
                B.add(MAT_GRID, V, F)
                for hz in (0.55, 1.1):
                    sweep(MAT_BSTEEL, [(sg * (H - 0.35) + dt, hz + dz) for dt, dz in ((-0.04, -0.04), (0.04, -0.04), (0.04, 0.04), (-0.04, 0.04))], r)
                for s_ in r[::1]:
                    q = P(s_, sg * (H - 0.35), 0.05); _, u = _b_frame(L, s_)
                    _b_box(B, MAT_BSTEEL, q[:2], u, 0.05, 0.05, q[2], q[2] + 1.1)
    # ---------------------------------------------------------------- balustrade on the fixed spans (pedestals, balusters, cap), ornamental lamps
    def _bal(sg, a0, a1):
        r = seq(a0, a1, 2.0)
        sweep(MAT_ARCH, [(sg * (H - 0.35), 0.18), (sg * H, 0.18), (sg * H, 0.35), (sg * (H - 0.35), 0.35)], r)            # plinth
        sweep(MAT_ARCH, [(sg * (H - 0.4), 0.95), (sg * (H + 0.05), 0.95), (sg * (H + 0.05), 1.12), (sg * (H - 0.4), 1.12)], r)   # cap
        s_ = a0 + 0.2; k = 0
        while s_ < a1:
            q = P(s_, sg * (H - 0.17), 0.35); _, u = _b_frame(L, s_)
            if k % 9 == 0:
                _b_box(B, MAT_ARCH, q[:2], u, 0.28, 0.28, q[2] - 0.17, q[2] + 0.85)
                if k % 36 == 0:   # lamp standard on every fourth pedestal
                    _b_cyl(B, MAT_IRONB, (q[0], q[1], q[2] + 0.85), (q[0], q[1], q[2] + 5.0), 0.08, 8)
                    _b_box(B, MAT_IRONB, q[:2], u, 0.22, 0.22, q[2] + 5.0, q[2] + 5.15)
                    _b_box(B, MAT_LANTERN, q[:2], u, 0.18, 0.18, q[2] + 5.15, q[2] + 5.75)
                    _b_box(B, MAT_IRONB, q[:2], u, 0.24, 0.24, q[2] + 5.75, q[2] + 5.9)
            else:
                _b_loft(B, MAT_ARCH, [_b_place(q[:2], u, _b_chamf(0.07, 0.07, 0.02), q[2] + 0.0), _b_place(q[:2], u, _b_chamf(0.1, 0.1, 0.03), q[2] + 0.25),
                                      _b_place(q[:2], u, _b_chamf(0.06, 0.06, 0.02), q[2] + 0.45), _b_place(q[:2], u, _b_chamf(0.07, 0.07, 0.02), q[2] + 0.6)])
            s_ += 0.33; k += 1
    for sg in (-1, 1):
        gaps = [sh for sh, th in S["houses"] + S.get("platforms", []) if th * sg > 0]
        for sp in fixed:
            pieces = [(sp[1], sp[2])]
            if sp[0] == "pier":
                g_ = [x for x in gaps if sp[1] < x < sp[2]]
                if g_: pieces = [(sp[1], g_[0] - 3.6), (g_[0] + 3.6, sp[2])]
            for p0, p1 in pieces:
                _bal(sg, p0, p1)

    # ---------------------------------------------------------------- octagonal control houses on the pier corners
    for sh, th in S["houses"]:
        c, u = _b_frame(L, sh); q = P(sh, th, 0); zd = Z(sh)
        oc = [(3.3 * math.cos(math.pi / 8 + i * math.pi / 4), 3.3 * math.sin(math.pi / 8 + i * math.pi / 4)) for i in range(8)]
        oc2 = [(x * 1.08, y * 1.08) for x, y in oc]
        _b_loft(B, MAT_ARCH, [_b_place(q[:2], u, oc2, WZ - 2.0), _b_place(q[:2], u, oc2, zd + 0.05)])
        _b_loft(B, MAT_HOUSE, [_b_place(q[:2], u, oc, zd + 0.05), _b_place(q[:2], u, oc, zd + 4.2)])
        for i in range(8):            # window in every face
            a_, b_ = oc[i], oc[(i + 1) % 8]
            w = [(a_[0] * 0.25 + b_[0] * 0.75, a_[1] * 0.25 + b_[1] * 0.75), (a_[0] * 0.75 + b_[0] * 0.25, a_[1] * 0.75 + b_[1] * 0.25)]
            w = [(x * 1.01, y * 1.01) for x, y in w]
            Vw = _b_place(q[:2], u, w, zd + 1.5) + _b_place(q[:2], u, w[::-1], zd + 3.4)
            B.add(MAT_HGLASS, Vw, [[0, 1, 2, 3]])
        eave = [(x * 1.22, y * 1.22) for x, y in oc]
        _b_loft(B, MAT_HROOF, [_b_place(q[:2], u, eave, zd + 4.2), _b_place(q[:2], u, eave, zd + 4.45)])
        Vr = _b_place(q[:2], u, eave, zd + 4.45) + [(q[0], q[1], zd + 7.3)]
        B.add(MAT_HROOF, Vr, [[i, (i + 1) % 8, 8] for i in range(8)])
        _b_cyl(B, MAT_IRONB, (q[0], q[1], zd + 7.2), (q[0], q[1], zd + 8.3), 0.05, 6)
    for sh, th in S.get("platforms", []):      # octagonal overlooks on the other two pier corners
        c, u = _b_frame(L, sh); q = P(sh, th, 0); zd = Z(sh)
        oc = [(3.5 * math.cos(math.pi / 8 + i * math.pi / 4), 3.5 * math.sin(math.pi / 8 + i * math.pi / 4)) for i in range(8)]
        _b_loft(B, MAT_ARCH, [_b_place(q[:2], u, oc, WZ - 2.0), _b_place(q[:2], u, oc, zd + 0.05)])
        for i in range(8):
            a_, b_ = oc[i], oc[(i + 1) % 8]
            if abs(math.atan2((a_[1] + b_[1]) / 2, (a_[0] + b_[0]) / 2) - math.atan2(-th, 0)) < 0.5: continue   # open toward the deck
            A3 = _b_place(q[:2], u, [a_], zd + 1.05)[0]; B3 = _b_place(q[:2], u, [b_], zd + 1.05)[0]
            _b_cyl(B, MAT_BSTEEL, A3, B3, 0.04, 6); _b_cyl(B, MAT_BSTEEL, (A3[0], A3[1], zd + 0.05), A3, 0.04, 6)
    B.done(S["key"], "bridge")


def build_girder_bascule(S):
    """steel deck-girder approaches (wall piers in the river, column bents on land), two trunnion piers with pointed
    platforms and machinery / control houses, double-leaf trunnion bascule with an open grid deck"""
    keep = area.buffer(S.get("margin", 200))
    L = LineString(S["pts"]); step = S["step"]
    if not keep.intersects(L): return
    Z = lambda s: _b_prof(S["profile"], step, s)
    WZ = S["water_z"]; E0, E1 = S["edge"]; R0, R1 = S["road"]
    MS = MAT_CRAIG
    B = MB()

    def P(s, t, dz, absz=None):
        c, u = _b_frame(L, s); return (c[0] - u[1] * t, c[1] + u[0] * t, (Z(s) + dz) if absz is None else absz)

    def seq(a, b, st=2.0):
        n = max(1, int(math.ceil((b - a) / st))); return [a + (b - a) * i / n for i in range(n + 1)]

    def sweep(m, ring, r):
        if len(r) > 1: _b_loft(B, m, [[P(s, t, dz) for t, dz in ring] for s in r])

    def strip(m, t0, t1, r, dz):
        V, F = [], []
        for i, s_ in enumerate(r):
            o = len(V); V += [P(s_, t0, dz), P(s_, t1, dz)]
            if i: F.append([o - 2, o - 1, o + 1, o])
        B.add(m, V, F)
    spans = S["spans"]
    for sp in spans:
        kind, s0, s1 = sp[0], sp[1], sp[2]
        r = seq(s0, s1, 2.0)
        grid = kind == "bascule"
        if grid:
            sm = (s0 + s1) / 2
            parts = [(s0, sm - 0.05), (sm + 0.05, s1)]
        else:
            parts = [(s0, s1)]
        for a, b in parts:
            rr = seq(a, b, 2.0)
            # deck: slab (or grid), road surface, walks, barriers, railings
            if grid:
                strip(MAT_GRID, R0, R1, rr, 0.0)
                sweep(MS, [(E0 + 0.3, -0.05), (E1 - 0.3, -0.05), (E1 - 0.3, -0.3), (E0 + 0.3, -0.3)], rr)
                for w0, w1 in S["walks"]: strip(MAT_GRID, w0, w1, rr, 0.12)
            else:
                sweep(MAT_BCON, [(E0, -0.2), (E1, -0.2), (E1, -0.45), (E0, -0.45)], rr)
                strip(MAT_ASPH, R0, R1, rr, 0.0)
                for w0, w1 in S["walks"]: sweep(MAT_SIDE, [(w0, 0.18), (w1, 0.18), (w1, -0.2), (w0, -0.2)], rr)
            for tb, sg in ((R0, -1), (R1, 1)):      # concrete barrier between road and walk
                sweep(MAT_BCON, [(tb, 0.0), (tb + sg * 0.4, 0.0), (tb + sg * 0.25, 0.85), (tb, 0.85)], rr)
            for te, sg in ((E0, -1), (E1, 1)):      # outer steel railing
                for hz in (0.5, 1.05):
                    sweep(MS, [(te - sg * 0.15 + dt, hz + dz) for dt, dz in ((-0.05, -0.05), (0.05, -0.05), (0.05, 0.05), (-0.05, 0.05))], rr)
                for s_ in rr:
                    q = P(s_, te - sg * 0.15, 0.15); _, u = _b_frame(L, s_)
                    _b_box(B, MS, q[:2], u, 0.06, 0.06, q[2], q[2] + 1.05)
                sweep(MAT_BCON, [(te, -0.45), (te - sg * 0.3, -0.45), (te - sg * 0.3, 0.2), (te, 0.2)], rr)
            if grid:                               # four tapering leaf girders each leaf
                for tg in (-8.0, -3.0, 2.0, 7.0):
                    secs = []
                    for s_ in rr:
                        f_ = abs(s_ - (s0 if a == s0 else s1)) / (sm - s0)
                        dp = 3.0 - 1.7 * f_
                        secs.append([P(s_, tg + dt, dz) for dt, dz in ((-0.35, -0.3), (0.35, -0.3), (0.35, -0.3 - dp), (-0.35, -0.3 - dp))])
                    _b_loft(B, MS, secs)
        if kind == "girders":
            n, style = sp[3], sp[4]; dp = 2.4 if (s1 - s0) / n < 45 else 3.4
            for tg in (-8.5, 8.5):                 # two main deck girders + flanges
                sweep(MS, [(tg - 0.25, -0.45), (tg + 0.25, -0.45), (tg + 0.25, -0.45 - dp), (tg - 0.25, -0.45 - dp)], r)
                sweep(MS, [(tg - 0.45, -0.45 - dp), (tg + 0.45, -0.45 - dp), (tg + 0.45, -0.65 - dp), (tg - 0.45, -0.65 - dp)], r)
            s_ = s0 + 3.0
            while s_ < s1 - 1:                     # floorbeams with brackets out to the deck edges, stringers
                c, u = _b_frame(L, s_)
                if keep.contains(Point(c)):
                    q = P(s_, (E0 + E1) / 2, 0); acr = (-u[1], u[0])
                    _b_box(B, MS, q[:2], acr, (E1 - E0) / 2 - 0.4, 0.2, q[2] - 1.45, q[2] - 0.45)
                    for tg in (-8.5, 8.5):
                        qq = P(s_, tg, 0); _b_box(B, MS, qq[:2], u, 0.06, 0.3, qq[2] - 0.45 - dp, qq[2] - 0.45)
                s_ += 6.0
            for ts in (-5.0, -1.5, 2.0, 5.5):
                sweep(MS, [(ts - 0.15, -0.45), (ts + 0.15, -0.45), (ts + 0.15, -1.3), (ts - 0.15, -1.3)], r)
            for i in range(1, n + (0 if s1 >= L.length - 1 else 1)):
                sp_ = s0 + (s1 - s0) * i / n
                if sp_ >= s1 - 0.5 and any(x[0] == "tpier" and abs(x[1] - s1) < 1 for x in spans): continue
                c, u = _b_frame(L, sp_)
                if not keep.contains(Point(c)): continue
                g = TZ(*c); zt = Z(sp_) - 0.65 - dp
                if zt - g < 1.5: continue
                wet = style == "walls" or g < WZ + 1.5
                if wet:
                    prof_ = [(1.3, -11.0), (1.3, 11.0), (0, 12.8), (-1.3, 11.0), (-1.3, -11.0), (0, -12.8)]
                    _b_loft(B, MAT_BPIER, [_b_place(c, u, prof_, min(g, WZ) - 2.0), _b_place(c, u, prof_, zt - 1.2)])
                    _b_box(B, MAT_BPIER, c, u, 1.6, 11.5, zt - 1.2, zt)
                else:
                    for tc in (-8.5, 0.0, 8.5):
                        q = P(sp_, tc, 0); _b_cyl(B, MAT_BPIER, (q[0], q[1], g - 0.5), (q[0], q[1], zt - 1.3), 0.6, 10)
                    _b_box(B, MAT_BPIER, c, u, 0.9, 11.0, zt - 1.3, zt)
        if kind == "tpier":
            c, u = _b_frame(L, (s0 + s1) / 2); hl = (s1 - s0) / 2; zd = Z((s0 + s1) / 2)
            prof_ = [(hl, E0 - 2.0), (hl, E1 + 2.0), (hl - 4.0, E1 + 6.0), (-hl + 4.0, E1 + 6.0), (-hl, E1 + 2.0), (-hl, E0 - 2.0),
                     (-hl + 4.0, E0 - 6.0), (hl - 4.0, E0 - 6.0)]
            _b_loft(B, MAT_BPIER, [_b_place(c, u, prof_, WZ - 2.0), _b_place(c, u, prof_, zd - 0.5)])
            outer = Polygon(prof_).difference(sbox(-hl - 1, E0, hl + 1, E1))
            for pg in polys(outer):
                for tr in tris(pg): B.add(MAT_BCON, _b_place(c, u, tr, zd + 0.15), [[0, 1, 2]])
            for pg in polys(outer):                # pipe rail round the platforms
                cs = list(pg.exterior.coords)
                for (ax, ay), (bx, by) in zip(cs, cs[1:]):
                    if min(abs(ay - E0), abs(ay - E1)) < 0.05 and min(abs(by - E0), abs(by - E1)) < 0.05: continue
                    A3 = _b_place(c, u, [(ax, ay)], zd + 1.2)[0]; B3 = _b_place(c, u, [(bx, by)], zd + 1.2)[0]
                    _b_cyl(B, MS, A3, B3, 0.04, 6)
    # ---------------------------------------------------------------- machinery / control houses on the trunnion piers
    for sh, th, hlen, hw, hh in S["houses"]:
        c, u = _b_frame(L, sh); q = P(sh, th, 0); zd = Z(sh) + 0.15
        rect = [(hlen / 2, -hw / 2), (hlen / 2, hw / 2), (-hlen / 2, hw / 2), (-hlen / 2, -hw / 2)]
        _b_loft(B, MAT_CHOUSE, [_b_place(q[:2], u, rect, zd), _b_place(q[:2], u, rect, zd + hh)])
        ov = [(x * 1.06 + (0.3 if x > 0 else -0.3), y * 1.08) for x, y in rect]
        _b_loft(B, MAT_BCON, [_b_place(q[:2], u, ov, zd + hh), _b_place(q[:2], u, ov, zd + hh + 0.35)])
        if hh > 3.0:                               # window band facing the channel and the road
            for side in (1, -1):
                w = [(side * (hlen / 2 + 0.02), -hw / 2 + 0.6), (side * (hlen / 2 + 0.02), hw / 2 - 0.6)]
                V = _b_place(q[:2], u, w, zd + 1.4) + _b_place(q[:2], u, w[::-1], zd + hh - 0.6)
                B.add(MAT_HGLASS2, V, [[0, 1, 2, 3]])
            w = [(-hlen / 2 + 0.8, -math.copysign(hw / 2 + 0.02, th)), (hlen / 2 - 0.8, -math.copysign(hw / 2 + 0.02, th))]
            V = _b_place(q[:2], u, w, zd + 1.4) + _b_place(q[:2], u, w[::-1], zd + hh - 0.6)
            B.add(MAT_HGLASS2, V, [[0, 1, 2, 3]])
    # ---------------------------------------------------------------- cobra-head lights on the east barrier every 40 m
    s_ = 20.0
    while s_ < L.length:
        if keep.contains(Point(P(s_, 0, 0)[:2])):
            b0 = P(s_, R1 + 0.2, 0.85); b1 = P(s_, R1 + 0.2, 10.0); a_ = P(s_, R1 - 2.3, 10.3)
            _b_cyl(B, MS, b0, b1, 0.1, 8); _b_cyl(B, MS, (b1[0], b1[1], b1[2] - 0.2), a_, 0.05, 6)
            _, u = _b_frame(L, s_); acr = (-u[1], u[0])
            _b_box(B, MAT_POLEB, a_[:2], acr, 0.4, 0.16, a_[2] - 0.12, a_[2] + 0.02)
            _b_box(B, MAT_BLED, a_[:2], acr, 0.32, 0.1, a_[2] - 0.13, a_[2] - 0.12)
        s_ += 40.0
    # paint
    allr = seq(0, L.length, 3.0)
    for t0, col in S["lane_lines"] + [[R0 + 0.3, "e"], [R1 - 0.3, "e"]]:
        V, F = [], []
        for a_, b_ in zip(allr, allr[1:]):
            if col == "w" and (a_ % 12.0) >= 3.0: continue
            o = len(V); V += [P(a_, t0 - 0.06, 0.03), P(a_, t0 + 0.06, 0.03), P(b_, t0 + 0.06, 0.03), P(b_, t0 - 0.06, 0.03)]
            F.append([o, o + 1, o + 2, o + 3])
        if V: B.add(MAT_BPAINT_Y if col == "y" else MAT_BPAINT_W, V, F)
    B.done(S["key"], "bridge")


def _viaduct_single_dress(S, B, fr, P):
    """single deck: sidewalks with parapet + ornamental rail, curbs, 2+2 lanes with a double yellow, lamp posts"""
    RH = S["road_half"]
    for sg in (-1, 1):
        e = lambda f: f[6]
        _b_loft(B, MAT_SIDE, [[P(f, sg * RH, 0.2), P(f, sg * (e(f) - 0.45), 0.2), P(f, sg * (e(f) - 0.45), 0.0), P(f, sg * RH, 0.0)] for f in fr])
        _b_loft(B, MAT_BCON, [[P(f, sg * (e(f) - 0.45), 0.0), P(f, sg * e(f), 0.0), P(f, sg * e(f), 0.75), P(f, sg * (e(f) - 0.45), 0.75)] for f in fr])
        for hz in (1.1,):
            _b_loft(B, MAT_BRAIL, [[P(f, sg * (e(f) - 0.22) + dt, hz + dz) for dt, dz in ((-0.05, -0.04), (0.05, -0.04), (0.05, 0.04), (-0.05, 0.04))] for f in fr])
        for f in fr:
            q = P(f, sg * (e(f) - 0.22), 0.75); _b_box(B, MAT_BRAIL, q[:2], f[2], 0.04, 0.04, q[2], q[2] + 0.35)
            if f[0] % 36.0 < 4.0:                  # lamp posts on the parapet
                b0 = P(f, sg * (e(f) - 0.22), 0.75); b1 = P(f, sg * (e(f) - 0.22), 9.0); a1 = P(f, sg * (e(f) - 2.0), 9.3)
                _b_cyl(B, MAT_BRAIL, b0, b1, 0.09, 8); _b_cyl(B, MAT_BRAIL, (b1[0], b1[1], b1[2] - 0.2), a1, 0.05, 6)
                acr = (-f[2][1], f[2][0])
                _b_box(B, MAT_POLEB, a1[:2], acr, 0.4, 0.16, a1[2] - 0.12, a1[2] + 0.02)
                _b_box(B, MAT_BLED, a1[:2], acr, 0.32, 0.1, a1[2] - 0.13, a1[2] - 0.12)
    for t0, mt, dash in ((-0.12, MAT_BPAINT_Y, False), (0.12, MAT_BPAINT_Y, False), (-RH / 2, MAT_BPAINT_W, True), (RH / 2, MAT_BPAINT_W, True),
                         (-RH + 0.3, MAT_BPAINT_W, False), (RH - 0.3, MAT_BPAINT_W, False)):
        V, F = [], []
        for a_, b_ in zip(fr, fr[1:]):
            if dash and (a_[0] % 12.0) >= 3.0: continue
            o = len(V); V += [P(a_, t0 - 0.06, 0.035), P(a_, t0 + 0.06, 0.035), P(b_, t0 + 0.06, 0.035), P(b_, t0 - 0.06, 0.035)]
            F.append([o, o + 1, o + 2, o + 3])
        if V: B.add(mt, V, F)


def build_viaduct(S):
    """twin highway decks on steel plate girders (cross frames), single-slope barriers, paint, light poles on the
    median barriers, one hammerhead pier per deck every S["span"] m (none where the deck sits on fill)"""
    keep = area.buffer(S.get("margin", 200))
    single = "pts" in S
    L = {"c": LineString(S["pts"])} if single else {k: LineString(S[k]["pts"]) for k in ("nb", "sb")}
    step = S["step"]; HW = S["half_width"]; NG = S["girders"]; GD = S["girder_depth"]
    Z = {k: (lambda s, k=k: _b_prof((S if single else S[k])["profile"], step, s)) for k in L}
    HA = S.get("haunch", 0.0)

    def GDf(Lk, s):
        """girder depth: deeper over the piers when the girders are haunched"""
        if not HA: return GD
        sp_ = S["span"]; d = abs(s - round(s / sp_) * sp_)
        if s < sp_ / 2 or s > Lk.length - sp_ / 2: d = max(d, sp_)
        return GD + HA * max(0.0, 1.0 - d / (0.3 * sp_)) ** 2
    B = MB()
    for k, Lk in L.items():
        other = None if single else L["sb" if k == "nb" else "nb"]
        ss = [min(i * 4.0, Lk.length) for i in range(int(Lk.length // 4.0) + 2)]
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
                if other is None:
                    fr.append((s, c, u, z, 1.0, HW, HW, GDf(Lk, s))); continue
                q = other.interpolate(other.project(Point(c))); nx, ny = -u[1], u[0]
                side = 1.0 if (q.x - c[0]) * nx + (q.y - c[1]) * ny > 0 else -1.0
                sep = math.hypot(q.x - c[0], q.y - c[1])
                fr.append((s, c, u, z, side, min(HW, sep / 2 - 0.15), HW, GDf(Lk, s)))

            def P(f, t, dz):
                s, c, u, z, side, hi, ho = f[:7]
                return (c[0] - u[1] * t * side, c[1] + u[0] * t * side, z + dz)
            _b_loft(B, MAT_BCON, [[P(f, t, dz) for t, dz in ((-f[6], 0.0), (f[5], 0.0), (f[5], -0.3), (-f[6], -0.3))] for f in fr])
            V, F = [], []
            for f in fr:
                o = len(V); V += [P(f, -f[6] + 0.55, 0.02), P(f, f[5] - 0.55, 0.02)]
                if o: F.append([o - 2, o - 1, o + 1, o])
            B.add(MAT_ASPH, V, F)
            span_t = 2 * HW - 2.0
            for gi in range(NG):                   # plate girders: web + bottom flange
                tg = -HW + 1.0 + span_t * gi / (NG - 1)
                tgf = lambda f, tg=tg: min(tg, f[5] - 0.8)
                _b_loft(B, MAT_VSTEEL, [[P(f, tgf(f) + dt, dz) for dt, dz in ((-0.03, -0.3), (0.03, -0.3), (0.03, -0.3 - f[7]), (-0.03, -0.3 - f[7]))] for f in fr])
                _b_loft(B, MAT_VSTEEL, [[P(f, tgf(f) + dt, dz) for dt, dz in ((-0.3, -0.3 - f[7]), (0.3, -0.3 - f[7]), (0.3, -0.36 - f[7]), (-0.3, -0.36 - f[7]))] for f in fr])
                _b_loft(B, MAT_VSTEEL, [[P(f, tgf(f) + dt, dz) for dt, dz in ((-0.25, -0.3), (0.25, -0.3), (0.25, -0.34), (-0.25, -0.34))] for f in fr])
            for f in fr[::2]:                      # cross frames (X) every 8 m
                for gi in range(NG - 1):
                    ta = min(-HW + 1.0 + span_t * gi / (NG - 1), f[5] - 0.8); tb = min(-HW + 1.0 + span_t * (gi + 1) / (NG - 1), f[5] - 0.8)
                    if tb - ta < 0.5: continue
                    _b_cyl(B, MAT_VSTEEL, P(f, ta, -0.5), P(f, tb, -0.2 - f[7]), 0.05, 4)
                    _b_cyl(B, MAT_VSTEEL, P(f, ta, -0.2 - f[7]), P(f, tb, -0.5), 0.05, 4)
            if single:
                _viaduct_single_dress(S, B, fr, P)
                continue
            for sg in (-1, 1):                     # single-slope barriers both edges
                e = (lambda f: -f[6]) if sg < 0 else (lambda f: f[5])
                _b_loft(B, MAT_BCON, [[P(f, e(f), 0.0), P(f, e(f) - sg * 0.6, 0.0), P(f, e(f) - sg * 0.25, 1.07), P(f, e(f), 1.07)] for f in fr])
            for f in fr:                           # median-side light poles, twin arms every 60 m
                if f[0] % 60.0 >= 4.0: continue
                b0 = P(f, f[5] - 0.3, 1.07); b1 = P(f, f[5] - 0.3, 13.0); a1 = P(f, f[5] - 3.0, 13.3)
                _b_cyl(B, MAT_BRAIL, b0, b1, 0.12, 8); _b_cyl(B, MAT_BRAIL, (b1[0], b1[1], b1[2] - 0.2), a1, 0.06, 6)
                acr = (-f[2][1] * f[4], f[2][0] * f[4])
                _b_box(B, MAT_POLEB, a1[:2], acr, 0.45, 0.18, a1[2] - 0.12, a1[2] + 0.02)
                _b_box(B, MAT_BLED, a1[:2], acr, 0.36, 0.12, a1[2] - 0.13, a1[2] - 0.12)
            lanes = [(-f_ + 0.55 + 3.05) for f_ in (HW,)]
            for t0f, mt, dash in ((lambda f: -f[6] + 3.6, MAT_BPAINT_W, False), (lambda f: -f[6] + 3.6 + 3.66, MAT_BPAINT_W, True),
                                  (lambda f: -f[6] + 3.6 + 7.32, MAT_BPAINT_W, True), (lambda f: -f[6] + 3.6 + 10.98, MAT_BPAINT_W, True),
                                  (lambda f: min(-f[6] + 3.6 + 14.64, f[5] - 1.0), MAT_BPAINT_Y, False)):
                V, F = [], []
                for a_, b_ in zip(fr, fr[1:]):
                    if dash and (a_[0] % 12.0) >= 3.0: continue
                    o = len(V)
                    V += [P(a_, t0f(a_) - 0.075, 0.035), P(a_, t0f(a_) + 0.075, 0.035), P(b_, t0f(b_) + 0.075, 0.035), P(b_, t0f(b_) - 0.075, 0.035)]
                    F.append([o, o + 1, o + 2, o + 3])
                if V: B.add(mt, V, F)
        # hammerhead piers
        s = S["span"]
        while s < Lk.length - 5:
            c, u = _b_frame(Lk, s)
            if keep.contains(Point(c)):
                zb = Z[k](s) - 0.36 - GDf(Lk, s); g = TZ(*c)
                if zb - g > 3.0:
                    side = 1.0
                    if other is not None:
                        q = other.interpolate(other.project(Point(c))); nx, ny = -u[1], u[0]
                        side = 1.0 if (q.x - c[0]) * nx + (q.y - c[1]) * ny > 0 else -1.0
                    off = 0.0
                    cc = (c[0], c[1])
                    col = _b_chamf(1.4, 2.6, 0.6)
                    cap0 = _b_chamf(1.4, 3.2, 0.6); cap1 = _b_chamf(1.4, HW - 0.6, 0.3)
                    _b_loft(B, MAT_BPIER, [_b_place(cc, u, col, min(g, -1.2) - 1.0), _b_place(cc, u, col, zb - 3.2),
                                           _b_place(cc, u, cap0, zb - 3.0), _b_place(cc, u, cap1, zb - 1.0), _b_place(cc, u, cap1, zb - 0.05)])
                    for gi in range(NG):           # bearings
                        tg = -HW + 1.0 + (2 * HW - 2.0) * gi / (NG - 1)
                        pp = (c[0] - u[1] * tg * side, c[1] + u[0] * tg * side)
                        _b_box(B, MAT_BRAIL, pp, u, 0.35, 0.35, zb - 0.05, zb + 0.0)
            s += S["span"]
    for x, y, ang, a_, b_, h_ in S.get("ruins", []):     # old piers left standing in the river
        c = (x, y); u = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
        g = min(TZ(x, y), WATER_Z)
        prof_ = [(a_ / 2, -b_ / 2), (a_ / 2, b_ / 2), (-a_ / 2 + b_ / 2, b_ / 2), (-a_ / 2, 0), (-a_ / 2 + b_ / 2, -b_ / 2)]
        _b_loft(B, MAT_RUIN, [_b_place(c, u, prof_, g - 1.0), _b_place(c, u, prof_, WATER_Z + h_)])
    B.done(S["key"], "bridge")


RAIL_GAPS = []           # stretches of track over an open draw: no rails there
RAIL_DECKS = []          # (cover polygon, rail-top z) of hand-built railway bridges: rails.py lays open-deck track there


def _truss(B, m, L, Zb, s0, s1, th, n, hfun, end_inclined=True, warren=False):
    """two through trusses (t = +-th) from chainage s0 to s1, bottom chord at Zb, depth hfun(f) at panel fraction f:
    chords, end posts, verticals, Pratt diagonals, top struts and lateral X bracing, portals, floor beams"""
    P = lambda s, t, z: (_b_frame(L, s)[0][0] - _b_frame(L, s)[1][1] * t, _b_frame(L, s)[0][1] + _b_frame(L, s)[1][0] * t, z)
    ss = [s0 + (s1 - s0) * k / n for k in range(n + 1)]
    hs = [hfun(k / n) for k in range(n + 1)]
    for t in (-th, th):
        Bn = [P(s, t, Zb) for s in ss]; Tn = [P(s, t, Zb + h) for s, h in zip(ss, hs)]
        for a, b in zip(Bn, Bn[1:]): _b_cyl(B, m, a, b, 0.42, 4)
        k0, k1 = (1, n - 1) if end_inclined else (0, n)
        for k in range(k0, k1): _b_cyl(B, m, Tn[k], Tn[k + 1], 0.45, 4)
        if end_inclined:
            _b_cyl(B, m, Bn[0], Tn[1], 0.45, 4); _b_cyl(B, m, Bn[n], Tn[n - 1], 0.45, 4)
        for k in range(k0 if end_inclined else 0, (k1 if end_inclined else n) + 1):
            if 0 < k < n or not end_inclined: _b_cyl(B, m, Bn[k], Tn[k], 0.28, 4)
        if warren:                                     # Warren: alternating diagonals
            for k in range(1, n - 1):
                if k % 2: _b_cyl(B, m, Tn[k], Bn[k + 1], 0.2, 4)
                else: _b_cyl(B, m, Bn[k], Tn[k + 1], 0.2, 4)
            continue
        for k in range(1, n - 1):                      # Pratt diagonals, sloping down toward mid-span
            if k < n / 2: _b_cyl(B, m, Tn[k], Bn[k + 1], 0.18, 4)
            if k + 1 > n / 2: _b_cyl(B, m, Bn[k], Tn[k + 1], 0.18, 4)
        if n % 2 == 0:
            c = n // 2; _b_cyl(B, m, Tn[c - 1], Bn[c], 0.12, 4); _b_cyl(B, m, Tn[c + 1], Bn[c], 0.12, 4)
    k0, k1 = (1, n - 1) if end_inclined else (0, n)
    for k in range(k0, k1 + 1):                       # top struts + lateral X bracing
        za = Zb + hs[k]
        _b_cyl(B, m, P(ss[k], -th, za - 0.3), P(ss[k], th, za - 0.3), 0.22, 4)
        if k < k1:
            zb_ = Zb + hs[k + 1]
            _b_cyl(B, m, P(ss[k], -th, za - 0.3), P(ss[k + 1], th, zb_ - 0.3), 0.08, 4)
            _b_cyl(B, m, P(ss[k], th, za - 0.3), P(ss[k + 1], -th, zb_ - 0.3), 0.08, 4)
    for k in (k0, k1):                                # portal knee braces
        za = Zb + hs[k]
        for sg in (-1, 1):
            _b_cyl(B, m, P(ss[k], sg * th, za - 2.8), P(ss[k], sg * (th - 2.2), za - 0.3), 0.15, 4)
    for k in range(n + 1):                            # floor beams
        c, u = _b_frame(L, ss[k]); _b_box(B, m, c, (-u[1], u[0]), th, 0.25, Zb - 1.3, Zb + 0.1)


def build_rail_swing(S):
    keep = area.buffer(S.get("margin", 250))
    L = LineString(S["pts"])
    if not keep.intersects(L): return
    RZ = S["rail_z"]; TH = S["truss_half"]; WZ = S["water_z"]
    Zb = RZ - 0.95                                    # bottom chord / floor-beam top under the open deck
    B = MB()
    for kind, s0, s1, *rest in S["spans"]:
        if kind in ("parker", "pratt", "warren"):
            H = rest[0]; n = max(4, int(round((s1 - s0) / 7.0)) // 2 * 2)
            hf = (lambda f, H=H: H * (0.72 + 0.28 * math.sin(math.pi * f))) if kind == "parker" else (lambda f, H=H: H)
            _truss(B, MAT_RSTEEL, L, Zb, s0, s1, TH, n, hf, warren=kind == "warren")
        elif kind == "swing":
            Hc = rest[0]; He = rest[1] if len(rest) > 1 else Hc * 0.9; n = 14
            sp = S["pivot"]; c, u = _b_frame(L, sp)
            if S.get("swing_open"):                  # the draw left open (as in the aerial): trusses turned 90 degrees on the pivot
                hl = (s1 - s0) / 2
                Ls = LineString([(c[0] + u[1] * hl, c[1] - u[0] * hl), (c[0] - u[1] * hl, c[1] + u[0] * hl)]); a0, a1 = 0.0, 2 * hl
                RAIL_GAPS.append(L.buffer(S.get("cover_buf", 6)).intersection(Point(c).buffer(hl + 0.5)))
            else:
                Ls, a0, a1 = L, s0, s1
            _truss(B, MAT_RSTEEL, Ls, Zb, a0, a1, TH, n, lambda f, Hc=Hc, He=He: He + (Hc - He) * math.sin(math.pi * f))
            if S.get("swing_open"):
                for to in ([-S["track_off"], S["track_off"]] if S["track_off"] else [0.0]):
                    for rr in (-0.8, 0.8):
                        _b_loft(B, MAT_RSTEEL, [[(lambda c_, u_: (c_[0] - u_[1] * (to + rr + dt), c_[1] + u_[0] * (to + rr + dt), Zb + dz))(*_b_frame(Ls, s_)) for dt, dz in
                                                 ((-0.15, -0.9), (0.15, -0.9), (0.15, 0.55), (-0.15, 0.55))] for s_ in (a0, a1)])
            cu = (c, _b_frame(Ls, (a0 + a1) / 2)[1])
            c, u = cu
            ring = lambda r, z: [(c[0] + r * math.cos(2 * math.pi * i / 32), c[1] + r * math.sin(2 * math.pi * i / 32), z) for i in range(32)]
            _b_loft(B, MAT_MASON, [ring(9.5, WZ - 3.0), ring(9.5, Zb - 3.2), ring(9.0, Zb - 3.0)])
            _b_loft(B, MAT_RSTEEL, [ring(7.0, Zb - 3.0), ring(7.0, Zb - 1.3)])
            zt = Zb + Hc
            if S.get("house_on_top", True):
                hz0, hz1 = zt - 0.2, zt + 3.2
            else:                                    # operator's house on the deck between the trusses at the pivot
                hz0, hz1 = Zb + 0.3, Zb + 3.6
            rect = [(4.5, -TH - 0.6), (4.5, TH + 0.6), (-4.5, TH + 0.6), (-4.5, -TH - 0.6)] if S.get("house_on_top", True) else [(3.5, -TH + 0.6), (3.5, TH - 0.6), (-3.5, TH - 0.6), (-3.5, -TH + 0.6)]
            _b_loft(B, MAT_OPHOUSE, [_b_place(c, u, rect, hz0), _b_place(c, u, rect, hz1)])
            hx = rect[0][0]; hy = rect[1][1]
            for side in (1, -1):
                w = [(side * (hx + 0.02), -hy + 0.4), (side * (hx + 0.02), hy - 0.4)]
                B.add(MAT_HGLASS2 if "MAT_HGLASS2" in globals() else MAT_RSTEEL, _b_place(c, u, w, hz0 + 1.2) + _b_place(c, u, w[::-1], hz1 - 0.6), [[0, 1, 2, 3]])
            ridge = _b_place(c, u, [(hx + 0.3, 0.0), (-hx - 0.3, 0.0)], hz1 + 1.4)
            eav = _b_place(c, u, [(hx + 0.3, -hy - 0.3), (hx + 0.3, hy + 0.3), (-hx - 0.3, hy + 0.3), (-hx - 0.3, -hy - 0.3)], hz1)
            B.add(MAT_ROOFW if "MAT_ROOFW" in globals() else MAT_RSTEEL, eav + ridge, [[0, 1, 4], [1, 2, 5, 4], [2, 3, 5], [3, 0, 4, 5]])
        elif kind == "girder":
            r = [s0 + (s1 - s0) * i / 8 for i in range(9)]
            for t in (-TH, TH):
                _b_loft(B, MAT_RSTEEL, [[(lambda c, u: (c[0] - u[1] * (t + dt), c[1] + u[0] * (t + dt), Zb + dz))(*_b_frame(L, s)) for dt, dz in
                                         ((-0.03, -1.2), (0.03, -1.2), (0.03, 2.4), (-0.03, 2.4))] for s in r])
                _b_loft(B, MAT_RSTEEL, [[(lambda c, u: (c[0] - u[1] * (t + dt), c[1] + u[0] * (t + dt), Zb + dz))(*_b_frame(L, s)) for dt, dz in
                                         ((-0.35, 2.4), (0.35, 2.4), (0.35, 2.55), (-0.35, 2.55))] for s in r])
            for s in r:
                c, u = _b_frame(L, s); _b_box(B, MAT_RSTEEL, c, (-u[1], u[0]), TH, 0.25, Zb - 1.2, Zb + 0.1)
        # stringers under each rail of each track
        if kind == "swing" and S.get("swing_open"): continue
        for to in ([-S["track_off"], S["track_off"]] if S["track_off"] else [0.0]):
            for rr in (-0.8, 0.8):
                r = [s0 + (s1 - s0) * i / 12 for i in range(13)]
                _b_loft(B, MAT_RSTEEL, [[(lambda c, u: (c[0] - u[1] * (to + rr + dt), c[1] + u[0] * (to + rr + dt), Zb + dz))(*_b_frame(L, s)) for dt, dz in
                                         ((-0.15, -0.9), (0.15, -0.9), (0.15, 0.55), (-0.15, 0.55))] for s in r])
    # masonry rest piers at every span break and the abutments
    breaks = sorted({round(sp[1], 1) for sp in S["spans"]} | {round(sp[2], 1) for sp in S["spans"]})
    for sb in breaks:
        c, u = _b_frame(L, sb)
        g = min(TZ(*c), WZ) if True else WZ
        prof_ = [(2.0, -TH - 1.2), (2.0, TH + 1.2), (0, TH + 3.0), (-2.0, TH + 1.2), (-2.0, -TH - 1.2), (0, -TH - 3.0)]
        _b_loft(B, MAT_MASON, [_b_place(c, u, prof_, g - 3.0), _b_place(c, u, prof_, Zb - 1.3)])
    # protection pier the open draw swings onto: two timber fender walls, cross walers, a walkway, pointed ends, a pad
    Fd = S.get("fender")
    if Fd:
        if Fd.get("perp"):
            c_, u_ = _b_frame(L, S["pivot"]); Fd = dict(Fd, centre=list(c_), along=[-u_[1], u_[0]])
        cx, cy = Fd["centre"]; ax, ay = Fd["along"]; nx, ny = -ay, ax; hl = Fd["length"] / 2; hw = Fd["width"] / 2
        Q = lambda a, b, z: (cx + ax * a + nx * b, cy + ay * a + ny * b, z)
        for sg in (-1, 1):
            pts = [(-hl, 0.0), (-hl + hw * 1.6, sg * hw), (hl - hw * 1.6, sg * hw), (hl, 0.0)]
            for (a0, b0), (a1, b1) in zip(pts, pts[1:]):
                V = [Q(a0, b0, WZ - 2.0), Q(a1, b1, WZ - 2.0), Q(a1, b1, WZ + 3.2), Q(a0, b0, WZ + 3.2)]
                V += [Q(a0, b0 - sg * 0.5, WZ - 2.0), Q(a1, b1 - sg * 0.5, WZ - 2.0), Q(a1, b1 - sg * 0.5, WZ + 3.2), Q(a0, b0 - sg * 0.5, WZ + 3.2)]
                B.add(MAT_FENDER, V, [[0, 1, 2, 3], [4, 7, 6, 5], [3, 2, 6, 7]])
        a = -hl + hw * 1.6
        while a < hl - hw * 1.6:
            V = [Q(a, -hw, WZ + 2.6), Q(a + 0.4, -hw, WZ + 2.6), Q(a + 0.4, hw, WZ + 2.6), Q(a, hw, WZ + 2.6)]
            V += [(x, y, z + 0.6) for x, y, z in V]
            B.add(MAT_FENDER, V, [[4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6]])
            a += 6.0
        if not Fd.get("pad"): pass
        else:
          px_, py_, pl, pw = Fd["pad"]
          q = [(px_ + ax * a_ + nx * b_, py_ + ay * a_ + ny * b_) for a_, b_ in ((-pl / 2, -pw / 2), (pl / 2, -pw / 2), (pl / 2, pw / 2), (-pl / 2, pw / 2))]
          _b_loft(B, MAT_BPIER, [[(x, y, WZ - 2.0) for x, y in q], [(x, y, WZ + 2.4) for x, y in q]])
    for x, y, r in S.get("dolphins", []):
        ring = lambda rr, z: [(x + rr * math.cos(2 * math.pi * i / 20), y + rr * math.sin(2 * math.pi * i / 20), z) for i in range(20)]
        _b_loft(B, MAT_BPIER, [ring(r, WZ - 2.0), ring(r, WZ + 2.4), ring(r * 0.4, WZ + 3.2)])
    B.done(S["key"], "bridge")
    RAIL_DECKS.append((L.buffer(S.get("cover_buf", 6)), RZ))


_BR_DONE = []
MAT_HANGER = plain_mat("hanger_rope", "", (0.12, 0.13, 0.13), 0.5, 0.8, 1.0)
MAT_POLEB = plain_mat("bridge_pole_head", "", (0.05, 0.05, 0.055), 0.5, 0.6, 1.0)
for _f in sorted(_bglob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "*_bridge.json"))):
    _S = _bj.load(open(_f))
    _lines = [LineString(_S[k]["pts"]) for k in ("nb", "sb") if k in _S] or [LineString(_S["pts"])]
    _cov = unary_union([l_.buffer(_S.get("cover_buf", 5)) for l_ in _lines])
    if not _cov.intersects(area.buffer(_S.get("pylon_margin", 700))): continue
    bridges[:] = [b_ for b_ in bridges if not _cov.contains(b_[0])]
    if _S["key"] == "skyway": build_skyway(_S)
    elif _S.get("kind") == "viaduct":
        if "MAT_VSTEEL" not in globals():
            MAT_VSTEEL = plain_mat("viaduct_steel", "", (0.36, 0.25, 0.17), 0.7, 0.35, 1.0)    # weathering steel
            MAT_RUIN = plain_mat("old_pier_stone", "concrete_wall_008", (0.5, 0.47, 0.42), 0.95, 0.0, 2.0)
        build_viaduct(_S)
    elif _S.get("kind") == "arch_bascule":
        if "MAT_ARCH" not in globals():
            MAT_ARCH = plain_mat("arch_concrete", "concrete_wall_008", (0.86, 0.83, 0.77), 0.85, 0.0, 3.0)
            MAT_BSTEEL = plain_mat("bascule_steel", "", (0.16, 0.2, 0.22), 0.5, 0.5, 1.0)
            MAT_GRID = plain_mat("grid_deck", "", (0.09, 0.09, 0.09), 0.6, 0.7, 1.0)
            MAT_IRONB = plain_mat("bridge_iron", "", (0.02, 0.022, 0.025), 0.45, 0.7, 1.0)
            MAT_LANTERN = glass("bridge_lantern", (0.75, 0.72, 0.6), 0.2)
            MAT_HOUSE = plain_mat("house_panels", "concrete_wall_008", (0.88, 0.84, 0.76), 0.8, 0.0, 2.0)
            MAT_HGLASS = glass("house_glass", (0.04, 0.05, 0.06))
            MAT_HROOF = plain_mat("house_roof", "", (0.12, 0.25, 0.38), 0.4, 0.6, 1.0)
        build_arch_bascule(_S)
    elif _S.get("kind") == "girder_bascule":
        for _n, _a in (("MAT_GRID", ("grid_deck", "", (0.09, 0.09, 0.09), 0.6, 0.7, 1.0)), ("MAT_HGLASS2", None), ("MAT_CHOUSE", ("craig_house", "concrete_wall_008", (0.8, 0.78, 0.72), 0.85, 0.0, 2.0))):
            if _n not in globals(): globals()[_n] = plain_mat(*_a) if _a else glass("ctl_glass", (0.04, 0.05, 0.06))
        MAT_CRAIG = plain_mat("craig_steel", "", tuple(_S.get("paint", (0.34, 0.37, 0.37))), 0.55, 0.45, 1.0)
        build_girder_bascule(_S)
    elif _S.get("kind") == "rail_swing":
        if "MAT_RSTEEL" not in globals():
            MAT_RSTEEL = plain_mat("rail_bridge_steel", "", (0.07, 0.07, 0.075), 0.6, 0.6, 1.0)
            MAT_RSTEEL_RUST = plain_mat("rail_bridge_rust", "rusty_metal_02", (0.32, 0.17, 0.1), 0.75, 0.45, 2.0)
            MAT_MASON = plain_mat("bridge_masonry", "large_sandstone_blocks", (0.62, 0.6, 0.56), 0.9, 0.0, 3.0)
            MAT_FENDER = plain_mat("fender_timber", "wood_planks_grey", (0.45, 0.4, 0.34), 0.9, 0.0, 2.0)
            MAT_OPHOUSE = plain_mat("swing_house", "", (0.12, 0.12, 0.12), 0.6, 0.4, 1.0)
            MAT_ROOFW = plain_mat("swing_house_roof", "", (0.75, 0.75, 0.72), 0.6, 0.3, 1.0)
        _keep_m = MAT_RSTEEL
        if _S.get("paint") == "rust": MAT_RSTEEL = MAT_RSTEEL_RUST
        build_rail_swing(_S)
        MAT_RSTEEL = _keep_m
    elif _S.get("kind") == "suspension":
        if "MAT_AWB" not in globals():
            MAT_AWB = plain_mat("awb_skyblue", "", tuple(_S.get("paint", (0.3, 0.5, 0.62))), 0.55, 0.4, 1.0)
        _S["_mat"] = MAT_AWB
        build_suspension(_S)
    _BR_DONE.append(_S["key"])
print("photoreal bridges:", _BR_DONE)
