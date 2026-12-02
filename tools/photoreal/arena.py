"""Indoor arena bowls (the inside of The Glasshouse, real Huntington Center), exec'd by build_downtown.py after
campus.py (shares its globals: SP sports batch, TZ, tris, plain_mat, glass, CAMPUSES). A campus JSON with an "arena"
key gets, inside its walls:
  "arena": {"centre": [x, y], "dir": [dx, dy] (rink length axis), "rink": [61, 26] (m), "corner_r": 8.5,
            "rows": 20, "row_d": 0.85, "row_h": 0.42, "aisle": 1.6 (gap boards -> first row), "inner": plan polygon the
            bowl must stay inside (the walls less the concourse), "seat": "#rrggbb", "suites": {"n": 22, "depth": 4.2},
            "board_z": 15.5 (scoreboard bottom above the floor), "lights": n}
Built: concrete event floor, the hockey rink (white ice, red centre and goal lines, blue lines, centre and face-off
circles and dots, creases), dasher boards with a yellow kick plate and white caps, see-through glass (taller behind the
goals), two goals, team benches and penalty boxes; the seating bowl as stepped rows (concrete treads, risers, a strip of
seat backs and cushions in the seat colour) following the rounded rink outline and clipped to the building, vomitory
gaps, the concourse floor at the top, the suite / club ring (glass fronts, lit rooms) along both sides above the bowl,
a centre-hung four-sided video board with LED faces, catwalk trusses, and area lights under the roof (there is no
daylight inside). Seat colour, suite count and the board size follow published figures where they exist (8,000 seats,
22 suites); the rest is estimated."""
from shapely.geometry import Polygon as _AP, Point as _APt, LineString as _AL, box as _Abox
import shapely.affinity as _Aaff


def _arena_mats(seat):
    return {"floor": plain_mat("ar_floor", "brushed_concrete", (0.55, 0.55, 0.54), 0.8, 0.0, 3.0),
            "ice": plain_mat("ar_ice", "", (0.88, 0.92, 0.95), 0.12, 0.0, 1.0),
            "red": plain_mat("ar_red", "", (0.7, 0.04, 0.04), 0.3, 0.0, 1.0),
            "blue": plain_mat("ar_blue", "", (0.03, 0.12, 0.55), 0.3, 0.0, 1.0),
            "crease": plain_mat("ar_crease", "", (0.35, 0.55, 0.85), 0.3, 0.0, 1.0),
            "board": plain_mat("ar_board", "", (0.92, 0.92, 0.9), 0.4, 0.0, 1.0),
            "kick": plain_mat("ar_kick", "", (0.85, 0.7, 0.05), 0.5, 0.0, 1.0),
            "glass": glass("ar_glass", (0.6, 0.65, 0.66), 0.02),
            "sglass": glass("ar_suite_glass", (0.05, 0.06, 0.065), 0.03),
            "net": plain_mat("ar_net", "", (0.9, 0.9, 0.9), 0.8, 0.0, 1.0),
            "tread": plain_mat("ar_tread", "brushed_concrete", (0.5, 0.5, 0.5), 0.85, 0.0, 2.0),
            "seat": plain_mat("ar_seat", "", _hexlin(seat), 0.55, 0.0, 1.0),
            "rail": plain_mat("ar_rail", "", (0.6, 0.62, 0.64), 0.3, 0.9, 1.0),
            "dark": plain_mat("ar_dark", "", (0.04, 0.04, 0.045), 0.6, 0.3, 1.0),
            "suite": plain_mat("ar_suite", "", (0.55, 0.5, 0.44), 0.8, 0.0, 1.0),
            "led": _led_mat()}


def _led_mat():
    m = bpy.data.materials.new("ar_led"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.02, 0.05, 0.12, 1)
    b.inputs["Emission Color"].default_value = (0.25, 0.45, 0.9, 1); b.inputs["Emission Strength"].default_value = 1.5
    return m


def _flat_poly(m, geom, z):
    for p in polys(geom):
        for t in tris(p):
            (ax, ay), (bx, by), (cx_, cy_) = t
            if (bx - ax) * (cy_ - ay) - (by - ay) * (cx_ - ax) < 0: t = [t[0], t[2], t[1]]
            SP.add(m, [(x, y, z) for x, y in t], [[0, 1, 2]])


def _wall_line(m, pts, z0, z1):
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        SP.add(m, [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)], [[0, 1, 2, 3]])


def _rrect(c, u, v, L, W, r):
    """rounded rectangle, length L along u, width W along v, corner radius r (plan polygon)"""
    core = _Abox(-L / 2 + r, -W / 2 + r, L / 2 - r, W / 2 - r).buffer(r, quad_segs=8)
    a = math.degrees(math.atan2(u[1], u[0]))
    return _Aaff.translate(_Aaff.rotate(core, a, origin=(0, 0)), c[0], c[1])


def _on(boundary, pts, tol=0.08):
    """split a coordinate list into runs whose points lie on the given boundary"""
    runs, cur = [], []
    for p in pts:
        if boundary.distance(_APt(p)) < tol: cur.append(p)
        else:
            if len(cur) > 1: runs.append(cur)
            cur = []
    if len(cur) > 1: runs.append(cur)
    return runs


def build_arena(C):
    A = C["arena"]; MA = _arena_mats(A.get("seat", "#1d4fa8"))
    c = A["centre"]; d = A["dir"]; n_ = math.hypot(*d); u = (d[0] / n_, d[1] / n_); v = (-u[1], u[0])
    L, W = A.get("rink", [61.0, 26.0]); R = A.get("corner_r", 8.5)
    G = min(TZ(*_c_poly(b).centroid.coords[0]) for b in C["blocks"])
    inner = _AP(A["inner"]).buffer(0)
    W_ = lambda a, b: (c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b)
    # event floor across the whole bowl footprint
    _flat_poly(MA["floor"], inner, G + 0.02)
    rink = _rrect(c, u, v, L, W, R)
    _flat_poly(MA["ice"], rink, G + 0.06)
    # markings (stripes across the width, clipped to the rink)
    def stripe(mat, x, w):
        g = _AP([W_(x - w / 2, -W), W_(x + w / 2, -W), W_(x + w / 2, W), W_(x - w / 2, W)]).intersection(rink)
        _flat_poly(mat, g, G + 0.07)
    stripe(MA["red"], 0.0, 0.3)
    for s in (-1, 1):
        stripe(MA["blue"], s * 11.0, 0.3)
        stripe(MA["red"], s * (L / 2 - 3.35), 0.05)
        cr = _APt(*W_(s * (L / 2 - 3.35), 0)).buffer(1.83, quad_segs=10).intersection(
            _AP([W_(s * (L / 2 - 3.35), -3), W_(s * (L / 2 - 3.35) - s * 3, -3), W_(s * (L / 2 - 3.35) - s * 3, 3), W_(s * (L / 2 - 3.35), 3)]))
        _flat_poly(MA["crease"], cr, G + 0.075)
        for t in (-1, 1):
            fx, fy = s * (L / 2 - 3.35 - 6.1), t * 6.71
            ring = _APt(*W_(fx, fy)).buffer(4.57, quad_segs=16).difference(_APt(*W_(fx, fy)).buffer(4.52, quad_segs=16))
            _flat_poly(MA["red"], ring, G + 0.075); _flat_poly(MA["red"], _APt(*W_(fx, fy)).buffer(0.3), G + 0.076)
            _flat_poly(MA["red"], _APt(*W_(s * 6.1, t * 6.71)).buffer(0.3), G + 0.076)       # neutral-zone dots
        # goal: red posts and crossbar, white net box behind
        gx = s * (L / 2 - 3.35)
        for t in (-1, 1): _box(MA["red"], *W_(gx, t * 0.915), u, v, 0.03, 0.03, G + 0.07, G + 1.29)
        _box(MA["red"], *W_(gx, 0), u, v, 0.03, 0.95, G + 1.22, G + 1.29)
        _box(MA["net"], *W_(gx + s * 0.5, 0), u, v, 0.5, 0.9, G + 0.07, G + 1.2)
    _flat_poly(MA["blue"], _APt(*W_(0, 0)).buffer(4.57, quad_segs=16).difference(_APt(*W_(0, 0)).buffer(4.52, quad_segs=16)), G + 0.075)
    _flat_poly(MA["blue"], _APt(*W_(0, 0)).buffer(0.3), G + 0.076)
    # dasher boards (kick plate, white boards, cap) and the glass above them
    bl = list(rink.exterior.coords)
    _wall_line(MA["kick"], bl, G + 0.05, G + 0.3); _wall_line(MA["board"], bl, G + 0.3, G + 1.07)
    ob = list(rink.buffer(0.12, quad_segs=8).exterior.coords)
    _wall_line(MA["board"], ob, G + 0.05, G + 1.07)
    _flat_poly(MA["board"], rink.buffer(0.12, quad_segs=8).difference(rink), G + 1.07)
    for (ax, ay), (bx, by) in zip(bl, bl[1:]):
        mx, my = (ax + bx) / 2 - c[0], (ay + by) / 2 - c[1]
        along = abs(mx * u[0] + my * u[1])
        top = 2.5 if along > L / 2 - R - 1 else 1.55            # taller glass behind the goals
        SP.add(MA["glass"], [(ax, ay, G + 1.07), (bx, by, G + 1.07), (bx, by, G + 1.07 + top), (ax, ay, G + 1.07 + top)], [[0, 1, 2, 3]])
    # benches and penalty boxes along one side
    for x0, x1, k in ((-12, -3, "board"), (3, 12, "board"), (-2.2, -0.3, "dark"), (0.3, 2.2, "dark")):
        side = 1 if k == "board" else -1
        _box(MA["dark"], *W_((x0 + x1) / 2, side * (W / 2 + 1.0)), u, v, (x1 - x0) / 2, 0.8, G + 0.05, G + 0.5)
    # seating bowl
    rows = A.get("rows", 20); rd = A.get("row_d", 0.85); rh = A.get("row_h", 0.42); gap = A.get("aisle", 1.6)
    z_prev = G + 1.2
    vom = []                                                  # vomitory gaps: tunnels through the lower rows
    for k in range(-2, 3):
        for s in (-1, 1): vom.append(_AL([W_(k * 13.0, s * W / 2), W_(k * 13.0, s * 60)]).buffer(1.3, cap_style="flat"))
    for s in (-1, 1): vom.append(_AL([W_(s * L / 2, 0), W_(s * 70, 0)]).buffer(1.6, cap_style="flat"))
    vom_u = unary_union(vom)
    zk = z_prev
    for k in range(rows):
        d0 = gap + k * rd; d1 = d0 + rd
        zk = G + 1.2 + (k + 1) * rh
        inner_o = rink.buffer(d0, quad_segs=10); outer_o = rink.buffer(d1, quad_segs=10)
        band = outer_o.difference(inner_o).intersection(inner)
        if k < 8: band = band.difference(vom_u)
        if band.is_empty or band.area < 1: break
        _flat_poly(MA["tread"], band, zk)
        bnd = inner_o.exterior
        for p in polys(band):
            for run in _on(bnd, list(p.exterior.coords)):
                _wall_line(MA["tread"], run, z_prev if k else G + 0.05, zk)
        seat_line = rink.buffer(d1 - 0.18, quad_segs=10).exterior.intersection(inner).difference(vom_u if k < 8 else _AP())
        for ln in getattr(seat_line, "geoms", [seat_line]):
            if ln.geom_type != "LineString" or ln.length < 0.6: continue
            pts = list(ln.coords)
            _wall_line(MA["seat"], pts, zk, zk + 0.48)                       # seat backs
            off = ln.parallel_offset(0.42, "left")
            if off.is_empty: continue
            for o_ in getattr(off, "geoms", [off]):
                q = list(o_.coords)
                if len(q) > 1: _wall_line(MA["seat"], q, zk + 0.4, zk + 0.42)  # cushion line (thin)
        z_prev = zk
    z_top = zk
    # vomitory tunnel walls through the lower rows
    for g in vom:
        g2 = g.intersection(rink.buffer(gap + 8 * rd, quad_segs=10)).difference(rink.buffer(gap, quad_segs=10)).intersection(inner)
        for p in polys(g2): _flat_poly(MA["floor"], p, G + 0.05)                          # tunnel floor (open to the bowl)
    # concourse floor from the last row out to the walls, and a glass rail along the top row
    conc = inner.difference(rink.buffer(gap + rows * rd, quad_segs=10))
    _flat_poly(MA["tread"], conc, z_top)
    rl = rink.buffer(gap + rows * rd + 0.1, quad_segs=10).exterior.intersection(inner)
    for ln in getattr(rl, "geoms", [rl]):
        if ln.geom_type == "LineString" and ln.length > 1: _wall_line(MA["glass"], list(ln.coords), z_top, z_top + 1.05)
    # suites: a ring of boxes on both long sides, above the concourse, glass fronts toward the ice
    S_ = A.get("suites", {"n": 22, "depth": 4.2}); ns = S_["n"] // 2; dep = S_.get("depth", 4.2)
    zs0, zs1 = z_top + 3.2, z_top + 6.2
    sw = (L + 8) / ns
    for s in (-1, 1):
        y0 = W / 2 + gap + rows * rd + 1.5
        for i in range(ns):
            x = -(L + 8) / 2 + (i + 0.5) * sw
            cx_, cy_ = W_(x, s * (y0 + dep / 2))
            if not inner.buffer(3).contains(_APt(cx_, cy_)): continue
            _box(MA["suite"], cx_, cy_, u, v, sw / 2 - 0.1, dep / 2, zs0 - 0.3, zs0)                       # floor slab
            _box(MA["suite"], cx_, cy_, u, v, sw / 2 - 0.1, dep / 2, zs1, zs1 + 0.3)                       # ceiling slab
            _box(MA["dark"], *W_(x - sw / 2 + 0.1, s * (y0 + dep / 2)), u, v, 0.08, dep / 2, zs0, zs1)     # dividers
            fx, fy = W_(x, s * y0)
            a_, b_ = W_(x - sw / 2 + 0.15, s * y0), W_(x + sw / 2 - 0.15, s * y0)
            SP.add(MA["sglass"], [(a_[0], a_[1], zs0), (b_[0], b_[1], zs0), (b_[0], b_[1], zs1), (a_[0], a_[1], zs1)], [[0, 1, 2, 3]])
            _box(MA["suite"], *W_(x, s * (y0 + dep)), u, v, sw / 2 - 0.1, 0.1, zs0, zs1)                   # back wall
    # centre-hung video board (four LED faces, dark frame) and catwalk trusses
    bz = G + A.get("board_z", 15.5)
    _box(MA["dark"], *W_(0, 0), u, v, 3.6, 2.6, bz - 0.3, bz + 4.6)
    for s in (-1, 1):
        a_, b_ = W_(-3.3, s * 2.62), W_(3.3, s * 2.62)
        SP.add(MA["led"], [(a_[0], a_[1], bz), (b_[0], b_[1], bz), (b_[0], b_[1], bz + 4.0), (a_[0], a_[1], bz + 4.0)][::(1 if s > 0 else -1)], [[0, 1, 2, 3]])
        a_, b_ = W_(s * 3.62, -2.3), W_(s * 3.62, 2.3)
        SP.add(MA["led"], [(a_[0], a_[1], bz), (b_[0], b_[1], bz), (b_[0], b_[1], bz + 4.0), (a_[0], a_[1], bz + 4.0)][::(-1 if s > 0 else 1)], [[0, 1, 2, 3]])
    _box(MA["led"], *W_(0, 0), u, v, 3.4, 2.4, bz - 1.0, bz - 0.3)                                       # under-ring
    roof_z = G + A.get("roof_z", 23.6)
    for k in range(-4, 5):
        _box(MA["dark"], *W_(k * 8.0, 0), u, v, 0.25, W / 2 + 20, roof_z - 1.6, roof_z - 1.3)
        _box(MA["dark"], *W_(k * 8.0, 0), u, v, 0.25, W / 2 + 20, roof_z - 0.3, roof_z)
    for s in (-1, 1): _box(MA["rail"], *W_(0, s * 9), u, v, L / 2 + 8, 0.6, roof_z - 2.4, roof_z - 2.3)     # catwalks
    _cyl(MA["rail"], *W_(0, 0), 0.04, bz + 4.6, roof_z - 1.3, 4)                                         # board hoist
    # house lights: area lights over the ice and the bowl
    nl = A.get("lights", 12)
    for i in range(nl):
        x = -L / 2 + (i % 6 + 0.5) * L / 6; y = (-1 if i < 6 else 1) * W / 4
        lx, ly = W_(x, y)
        ld = bpy.data.lights.new("arena_light_%d" % i, "AREA"); ld.energy = 7000; ld.size = 5.0; ld.color = (1.0, 0.97, 0.92)
        lo = bpy.data.objects.new("arena_light_%d" % i, ld); lo.location = (lx, ly, roof_z - 2.0); bpy.context.scene.collection.objects.link(lo)
    for s in (-1, 1):
        for t in (-1, 1):
            lx, ly = W_(s * (L / 2 + 6), t * (W / 2 + 8))
            ld = bpy.data.lights.new("arena_fill", "AREA"); ld.energy = 4500; ld.size = 8.0
            lo = bpy.data.objects.new("arena_fill", ld); lo.location = (lx, ly, roof_z - 2.5); bpy.context.scene.collection.objects.link(lo)
    print("arena bowl", C["key"], "rows", rows, "top", round(z_top - G, 1))


for C_ in CAMPUSES:
    if C_.get("arena") and not area.buffer(60).disjoint(_APt(*C_["centre"])):
        build_arena(C_)
