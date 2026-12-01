"""Photoreal railways, exec'd by build_downtown.py just before the grass drape (shares its globals: D, MB, plain_mat,
TZ, area, roads, NOGRASS, drape, W_ ...).

Textures (Poly Haven, fetch_assets.py): gray_rocks (ballast), river_small_rocks (right of way), wood_planks_grey (ties),
rusty_metal_02 (rails).

Every OSM railway=rail way (main lines, branches, sidings, spurs, yard tracks; railway=disused too, rusty and weedy)
inside the area gets:
  * a cinder / dirt right-of-way strip under it (no lawn grass on it),
  * a ballast shoulder (trapezoid, 3.5 m top, 5.8 m bottom) following a smoothed ground profile,
  * timber ties every 0.6 m (2.6 x 0.23 x 0.18 m), standard gauge rails (1,435 mm) with a bright worn head on used
    track and plain rust on sidings / disused track, tie plates under each rail,
  * at grade crossings (track crossing a road that is not a bridge): the track profile eases down so the rail tops
    sit at the road surface, rubber crossing panels across the road, crossbuck signs on both approaches, and on main
    and branch lines flashing-light masts with gate arms (raised),
  * railway bridges (bridge=yes): an open-deck steel plate girder span between the ground heights at its ends, with
    concrete piers every 25 m where the gap below is over 3 m.
Hand-built railway bridges can later go in landmarks/*_bridge.json like the road bridges."""
import random as _rr

_rng = _rr.Random(7)
MAT_BALLAST = plain_mat("ballast", "gray_rocks", (0.92, 0.9, 0.87), 0.95, 0.0, 1.2, bump=1.5)
MAT_CINDER = plain_mat("rail_cinder", "river_small_rocks", (0.6, 0.55, 0.5), 0.95, 0.0, 2.5)
MAT_TIE = plain_mat("rail_tie", "wood_planks_grey", (0.55, 0.46, 0.38), 0.9, 0.0, 1.5)
MAT_RAILRUST = plain_mat("rail_rust", "rusty_metal_02", (0.3, 0.19, 0.13), 0.8, 0.4, 0.6)
MAT_RAILHEAD = plain_mat("rail_head", "", (0.62, 0.62, 0.62), 0.22, 1.0, 1.0)
MAT_RAILDULL = plain_mat("rail_head_dull", "", (0.36, 0.33, 0.31), 0.45, 0.8, 1.0)
MAT_RUBBER = plain_mat("crossing_panel", "", (0.06, 0.06, 0.065), 0.85, 0.0, 1.0)
MAT_XSIGN = plain_mat("crossbuck_white", "", (0.85, 0.85, 0.82), 0.5, 0.0, 1.0)
MAT_XPOLE = plain_mat("crossing_pole", "", (0.7, 0.71, 0.72), 0.4, 0.9, 1.0)
MAT_XRED = plain_mat("crossing_red", "", (0.55, 0.03, 0.02), 0.4, 0.0, 1.0)
MAT_XBLACK = plain_mat("crossing_black", "", (0.02, 0.02, 0.02), 0.5, 0.0, 1.0)

RAIL_KINDS = ("rail", "disused", "light_rail")
_tracks = []
_RD = RAIL_DECKS if "RAIL_DECKS" in globals() else []
_RDU = unary_union([c_ for c_, z_ in _RD]) if _RD else Polygon()
_RGU = unary_union(RAIL_GAPS) if "RAIL_GAPS" in globals() and RAIL_GAPS else Polygon()
for l_ in D.get("lines", []):
    t_ = l_["tags"]
    if t_.get("railway") not in RAIL_KINDS or t_.get("tunnel"): continue
    ls0_ = LineString(l_["pts"]).intersection(area.buffer(30))
    if not _RGU.is_empty: ls0_ = ls0_.difference(_RGU)
    for part_, deck_ in ((ls0_.difference(_RDU), None), (ls0_.intersection(_RDU), True)) if not _RDU.is_empty else ((ls0_, None),):
        for g_ in getattr(part_, "geoms", [part_]):
            if g_.geom_type == "LineString" and g_.length > 2:
                if deck_:
                    z_ = next(z for c_, z in _RD if c_.buffer(0.5).contains(g_.interpolate(0.5, normalized=True)))
                    _tracks.append((g_, dict(t_, bridge="hand", _deck_z=z_)))
                else:
                    _tracks.append((g_, dict(t_, bridge=None) if t_.get("bridge") and False else t_))
print("railway tracks", len(_tracks))

# at-grade road lines (no bridges / tunnels) for crossings
_xroads = []
for r_ in D["roads"]:
    t_ = r_["tags"]
    if t_.get("bridge") or t_.get("tunnel") or t_.get("layer") not in (None, "0"): continue
    if t_.get("highway") not in W_: continue
    _xroads.append((LineString(r_["pts"]), W_[t_["highway"]], t_["highway"]))

GAUGE = 1.435; RAIL_TOP = 0.05 + 0.16          # tie + plate + rail above the ballast top


def _track_profile(ls, crossings, bridge, deck_z=0.0):
    """ballast-top height every 2 m: smoothed ground, eased down to the road at crossings; bridges: straight line"""
    n = max(2, int(ls.length / 2.0) + 1)
    ss = [ls.length * i / (n - 1) for i in range(n)]
    if bridge == "hand":
        return ss, [deck_z - 0.38] * n
    if bridge:
        z0 = TZ(*ls.coords[0]) - 0.1; z1 = TZ(*ls.coords[-1]) - 0.1
        return ss, [z0 + (z1 - z0) * s / ls.length for s in ss]
    g = [TZ(*ls.interpolate(s).coords[0]) for s in ss]
    k = 10
    med = [sorted(g[max(0, i - k):i + k + 1])[len(g[max(0, i - k):i + k + 1]) // 2] for i in range(n)]
    z = [sum(med[max(0, i - 6):i + 7]) / len(med[max(0, i - 6):i + 7]) + 0.05 for i in range(n)]
    for sc, zc in crossings:                       # rail top at the road surface, eased over 30 m
        for i, s in enumerate(ss):
            d = abs(s - sc)
            if d < 30:
                f = 0.5 + 0.5 * math.cos(math.pi * d / 30)
                z[i] = z[i] * (1 - f) + (zc - RAIL_TOP) * f
    return ss, z


def _frame(ls, s):
    s = min(max(s, 0.0), ls.length)
    p = ls.interpolate(s); a = ls.interpolate(max(0, s - 1)); b = ls.interpolate(min(ls.length, s + 1))
    dx, dy = b.x - a.x, b.y - a.y; d = math.hypot(dx, dy) or 1
    return (p.x, p.y), (dx / d, dy / d)


RB = MB()
_row = []
_cross_done = []
for ls, tg in _tracks:
    bridge = "hand" if tg.get("bridge") == "hand" else bool(tg.get("bridge"))
    busy = tg.get("railway") == "rail" and not tg.get("service") and tg.get("usage") in (None, "main", "branch", "industrial")
    disused = tg.get("railway") == "disused"
    # crossings with at-grade roads
    crs = []
    if not bridge:
        for rl, rw, hw in _xroads:
            if not rl.intersects(ls): continue
            for p_ in getattr(rl.intersection(ls), "geoms", [rl.intersection(ls)]):
                if p_.geom_type != "Point": continue
                crs.append((ls.project(p_), TZ(p_.x, p_.y) + 0.06, p_, rl, rw, hw))
    ss, zz = _track_profile(ls, [(c[0], c[1]) for c in crs], bridge, tg.get("_deck_z", 0.0))
    Z = lambda s: zz[min(len(zz) - 1, int(round(s / (ls.length / (len(zz) - 1)))))] if len(zz) > 1 else zz[0]
    fr = []
    for s, z in zip(ss, zz):
        c, u = _frame(ls, s); fr.append((s, c, u, z))

    def P(f, t, dz):
        s, c, u, z = f
        return (c[0] - u[1] * t, c[1] + u[0] * t, z + dz)

    def sweep(m, ring):
        n = len(ring); V = [P(f, t, dz) for f in fr for t, dz in ring]; F = []
        for k in range(len(fr) - 1):
            a, b = k * n, (k + 1) * n
            F += [[a + i, a + (i + 1) % n, b + (i + 1) % n, b + i] for i in range(n)]
        RB.add(m, V, F)
    if not bridge:
        _row.append(ls.buffer(3.6, cap_style=2))
        sweep(MAT_BALLAST, [(-2.9, -0.6), (-1.75, 0.0), (1.75, 0.0), (2.9, -0.6)])
    elif bridge != "hand":
        # open-deck plate girder bridge: two girders under the rails, walkway grating, handrail, piers
        for tg_ in (-0.95, 0.95):
            sweep(MAT_RAILRUST, [(tg_ - 0.02, -0.02), (tg_ + 0.02, -0.02), (tg_ + 0.02, -1.9), (tg_ - 0.02, -1.9)])
            sweep(MAT_RAILRUST, [(tg_ - 0.25, -0.02), (tg_ + 0.25, -0.02), (tg_ + 0.25, 0.0), (tg_ - 0.25, 0.0)])
            sweep(MAT_RAILRUST, [(tg_ - 0.25, -1.9), (tg_ + 0.25, -1.9), (tg_ + 0.25, -1.94), (tg_ - 0.25, -1.94)])
        for sg in (-1, 1):
            sweep(MAT_RAILRUST, [(sg * 2.35, 1.05), (sg * 2.4, 1.05), (sg * 2.4, 1.1), (sg * 2.35, 1.1)])
        s = 12.5
        while s < ls.length - 3:
            c, u = _frame(ls, s); g = TZ(*c); zt = Z(s) - 1.94
            if zt - g > 3.0 and area.contains(Point(c)):
                prof_ = [(0.9, -2.2), (0.9, 2.2), (0, 2.9), (-0.9, 2.2), (-0.9, -2.2), (0, -2.9)]
                V = [(c[0] + u[0] * a_ - u[1] * b_, c[1] + u[1] * a_ + u[0] * b_, z_) for z_ in (g - 1.0, zt) for a_, b_ in prof_]
                RB.add(MAT_BPIER if "MAT_BPIER" in globals() else MAT_BALLAST, V,
                       [[i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i] for i in range(6)] + [[6 + i for i in range(6)]])
            s += 25.0
    # ties (every 0.6 m; skipped where a road panel covers them), tie plates, rails
    s = 0.3
    jit = 0.0
    while s < ls.length - 0.3:
        c, u = _frame(ls, s); z = Z(s)
        if not area.buffer(10).contains(Point(c)): s += 0.6; continue
        ang = _rng.uniform(-0.03, 0.03); off = _rng.uniform(-0.04, 0.04)
        ux, uy = u[0] * math.cos(ang) - u[1] * math.sin(ang), u[0] * math.sin(ang) + u[1] * math.cos(ang)
        nx, ny = -uy, ux
        cx, cy = c[0] + nx * off, c[1] + ny * off
        h = 0.18 if not bridge else 0.2
        q = [(cx + ux * a_ + nx * b_, cy + uy * a_ + ny * b_) for a_, b_ in ((-0.115, -1.3), (0.115, -1.3), (0.115, 1.3), (-0.115, 1.3))]
        zb = z - 0.15 if not bridge else z
        V = [(x, y, zb) for x, y in q] + [(x, y, zb + h) for x, y in q]
        RB.add(MAT_TIE, V, [[4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
        for sg in (-1, 1):
            b0 = sg * (GAUGE / 2 + 0.035)
            q = [(c[0] + u[0] * a_ - u[1] * (b0 + b_), c[1] + u[1] * a_ + u[0] * (b0 + b_)) for a_, b_ in ((-0.1, -0.17), (0.1, -0.17), (0.1, 0.17), (-0.1, 0.17))]
            V = [(x, y, zb + h) for x, y in q] + [(x, y, zb + h + 0.02) for x, y in q]
            RB.add(MAT_RAILRUST, V, [[4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
        s += 0.6 if busy or bridge else 0.65
    base = 0.18 + 0.02 - 0.15 if not bridge else 0.22
    for sg in (-1, 1):
        b0 = sg * (GAUGE / 2 + 0.035)          # rail centre (head inner face at gauge/2)
        prof = [(-0.075, 0.0), (0.075, 0.0), (0.075, 0.012), (0.012, 0.03), (0.01, 0.12), (0.036, 0.13), (0.036, 0.16),
                (-0.036, 0.16), (-0.036, 0.13), (-0.01, 0.12), (-0.012, 0.03), (-0.075, 0.012)]
        sweep(MAT_RAILRUST, [(b0 + t, base + dz) for t, dz in prof])
        if not disused:
            sweep(MAT_RAILHEAD if busy else MAT_RAILDULL, [(b0 - 0.034, base + 0.1605), (b0 + 0.034, base + 0.1605), (b0 + 0.034, base + 0.161), (b0 - 0.034, base + 0.161)])
    # grade crossings
    for sc, zc, p_, rl, rw, hw in crs:
        key = (p_.x, p_.y)
        c, u = _frame(ls, sc)
        ru = rl.interpolate(rl.project(p_) + 1.0); rb_ = rl.interpolate(rl.project(p_) - 1.0)
        rdx, rdy = ru.x - rb_.x, ru.y - rb_.y; rd = math.hypot(rdx, rdy) or 1; rdx, rdy = rdx / rd, rdy / rd
        sin_ = abs(u[0] * rdy - u[1] * rdx) or 0.3
        half = (rw / 2 + 1.0) / max(sin_, 0.3)      # along the track, over the road width
        zt = Z(sc) + base + 0.16
        for a0, a1, t0, t1 in ((-half, half, -1.3, -GAUGE / 2 - 0.07), (-half, half, -GAUGE / 2 + 0.0, GAUGE / 2 - 0.0), (-half, half, GAUGE / 2 + 0.07, 1.3)):
            q = [(c[0] + u[0] * a_ - u[1] * b_, c[1] + u[1] * a_ + u[0] * b_) for a_, b_ in ((a0, t0), (a1, t0), (a1, t1), (a0, t1))]
            V = [(x, y, zt - 0.2) for x, y in q] + [(x, y, zt + 0.005) for x, y in q]
            RB.add(MAT_RUBBER, V, [[4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
        if any(math.hypot(key[0] - a, key[1] - b) < 30 for a, b in _cross_done): continue      # one set of signs per crossing
        _cross_done.append(key)
        sin_ = max(sin_, 0.5); _span = max(3.8, 3.8 + max(0.0, max((abs(ls2.distance(p_)) for ls2, _t in _tracks if ls2 is not ls and ls2.distance(p_) < 25), default=0.0)))
        # signs: each road approach, right-hand side, 4 m off the track and 1 m off the road edge
        for sg in (-1, 1):
            dirx, diry = -rdx * sg, -rdy * sg                  # driving toward the crossing along -dir
            px_, py_ = p_.x + dirx * (_span / sin_), p_.y + diry * (_span / sin_)
            rx, ry = -diry, dirx                               # right of the approaching driver
            ox, oy = px_ + rx * (rw / 2 + 1.0), py_ + ry * (rw / 2 + 1.0)
            if not area.contains(Point(ox, oy)): continue
            g = TZ(ox, oy)
            gates = busy and hw not in ("service",)
            _b_cyl(RB, MAT_XPOLE, (ox, oy, g), (ox, oy, g + (4.2 if gates else 3.4)), 0.06 if not gates else 0.11, 8)
            zc_ = g + (4.0 if gates else 3.2)
            for a in (0.6, -0.6):                              # crossbuck: two boards in an X, facing the road
                ca, sa = math.cos(a), math.sin(a)
                ex, ey = rx * 0.61, ry * 0.61
                q0 = (ox - ex * ca, oy - ey * ca, zc_ - 0.61 * sa); q1 = (ox + ex * ca, oy + ey * ca, zc_ + 0.61 * sa)
                V = [(q0[0], q0[1], q0[2] - 0.11), (q1[0], q1[1], q1[2] - 0.11), (q1[0], q1[1], q1[2] + 0.11), (q0[0], q0[1], q0[2] + 0.11)]
                V = [(x - dirx * 0.08, y - diry * 0.08, z) for x, y, z in V]
                RB.add(MAT_XSIGN, V, [[0, 1, 2, 3]])
            if gates:
                # light bar with two red lamps facing the traffic, gate mechanism and a raised striped arm
                lb = (ox - dirx * 0.1, oy - diry * 0.1)
                _b_cyl(RB, MAT_XBLACK, (lb[0] - rx * 0.5, lb[1] - ry * 0.5, g + 2.9), (lb[0] + rx * 0.5, lb[1] + ry * 0.5, g + 2.9), 0.04, 6)
                for sgl in (-1, 1):
                    lx, ly = lb[0] + rx * 0.5 * sgl, lb[1] + ry * 0.5 * sgl
                    _b_cyl(RB, MAT_XBLACK, (lx, ly, g + 2.9), (lx + dirx * 0.25, ly + diry * 0.25, g + 2.9), 0.19, 12)
                    _b_cyl(RB, MAT_XRED, (lx + dirx * 0.25, ly + diry * 0.25, g + 2.9), (lx + dirx * 0.27, ly + diry * 0.27, g + 2.9), 0.15, 12)
                _b_box(RB, MAT_XBLACK, (ox + dirx * 0.45, oy + diry * 0.45), (dirx, diry), 0.3, 0.35, g + 0.8, g + 1.9)
                ax, ay = ox + dirx * 0.45, oy + diry * 0.45
                tip = (ax - rx * 1.0, ay - ry * 1.0, g + 1.5 + min(rw, 12.0) * 0.97)   # raised, nearly vertical
                _b_cyl(RB, MAT_XSIGN, (ax, ay, g + 1.5), tip, 0.06, 6)
                for k_ in range(1, 6, 2):                    # red bands on the arm
                    f0, f1 = k_ / 7.0, (k_ + 1) / 7.0
                    pa = (ax + (tip[0] - ax) * f0, ay + (tip[1] - ay) * f0, g + 1.5 + (tip[2] - g - 1.5) * f0)
                    pb = (ax + (tip[0] - ax) * f1, ay + (tip[1] - ay) * f1, g + 1.5 + (tip[2] - g - 1.5) * f1)
                    _b_cyl(RB, MAT_XRED, pa, pb, 0.065, 6)
RB.done("railways", "rail")
if _row:
    _rowg = unary_union(_row).intersection(area).difference(roads)
    if not _rowg.is_empty:
        drape("rail_row", _rowg, MAT_CINDER, "ground", dz=0.12)
        NOGRASS.append(_rowg)
print("railway crossings", len(_cross_done))
