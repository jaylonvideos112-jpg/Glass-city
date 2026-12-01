"""Generic road bridges and overpasses, exec'd by build_downtown.py where it used to lay flat decks (shares its
globals: bridges, MB, TZ, roads, MAT_ASPH, area, W_ and the bridges.py helpers _b_cyl / _b_box / _b_loft).

Every OSM road bridge way that no hand-built bridge covers gets: an asphalt deck sloping between the terrain heights at
its two ends; a concrete slab with fascia; precast girders under it; jersey barriers (motorways, trunks, ramps) or a
parapet with a steel rail (streets); edge lines and centre / lane lines; multi-column bents every ~30 m where the deck
stands more than 4 m above the ground, slid along the deck so the columns stay off roads underneath; abutment walls
where an end stands more than 1.5 m over the ground beside it."""
MAT_OPCON = plain_mat("overpass_concrete", "concrete_wall_008", (0.78, 0.77, 0.74), 0.85, 0.0, 3.0)
_ROADS_UNDER = roads
_UNDER_LINES = [(LineString(r_["pts"]), W_[r_["tags"]["highway"]], r_["tags"]["highway"]) for r_ in D["roads"]
                if r_["tags"].get("highway") in W_ and not r_["tags"].get("bridge") and r_["tags"].get("layer", "0") in ("0", "", "-1", "-2")]
_nb, _npier = 0, 0
OB = MB()
HIGHWAY_KINDS = ("motorway", "motorway_link", "trunk", "trunk_link", "primary_link")
for ls, w, t in bridges:
    if ls.length < 3: continue
    a, b = ls.coords[0], ls.coords[-1]
    za, zb = TZ(*a), TZ(*b)
    hw = t.get("highway", "")
    gd0 = 0.9 if ls.length < 35 else 1.5
    # clearance: where a road passes underneath, lift the deck (a vertical curve back to the ends) so there is 4.3 m (14 ft)
    bumps = []; _xings = []
    if ls.length > 12:
        for rl_, rw_, rh_ in _UNDER_LINES:
            if not rl_.intersects(ls): continue
            for p_ in getattr(rl_.intersection(ls), "geoms", [rl_.intersection(ls)]):
                if p_.geom_type != "Point": continue
                sc = ls.project(p_)
                if sc < 3 or sc > ls.length - 3: continue
                lin = za + (zb - za) * sc / ls.length
                need = TZ(p_.x, p_.y) + 4.3 + 0.3 + gd0
                if need > lin: bumps.append((sc, need - lin))
                _xings.append((sc, rw_, rl_, p_))

    def Zs(s, za=za, zb=zb, L=ls.length, bumps=bumps):
        z = za + (zb - za) * s / max(L, 1) + 0.05
        for sc, dz in bumps:
            half_ = max(sc, L - sc)
            f = 1 - ((s - sc) / half_) ** 2 if s != sc else 1.0
            z += dz * max(0.0, f) if (s - sc) * (s - sc) <= half_ * half_ else 0.0
        return z
    hwy = hw in HIGHWAY_KINDS
    try: _ln = int(t.get("lanes", "0"))
    except ValueError: _ln = 0
    if t.get("oneway") == "yes" and _ln:                 # one carriageway of a divided road: lanes + shoulders, not W_
        w = _ln * 3.66 + (4.3 if hw in ("motorway", "trunk") else 2.4)
    elif _ln: w = min(w, _ln * 3.5 + 2.0)
    half = w / 2
    n = max(2, int(ls.length / 2.0) + 1)
    ss = [ls.length * i / (n - 1) for i in range(n)]

    def F(s):
        s = min(max(s, 0.0), ls.length)
        p = ls.interpolate(s); p0 = ls.interpolate(max(0, s - 0.8)); p1 = ls.interpolate(min(ls.length, s + 0.8))
        dx, dy = p1.x - p0.x, p1.y - p0.y; d = math.hypot(dx, dy) or 1
        return (p.x, p.y), (dx / d, dy / d)

    def P(s, tt, dz):
        c, u = F(s); return (c[0] - u[1] * tt, c[1] + u[0] * tt, Zs(s) + dz)

    def sweep(m, ring):
        k = len(ring); V = [P(s, tt, dz) for s in ss for tt, dz in ring]; Fs = []
        for i in range(n - 1):
            p_, q_ = i * k, (i + 1) * k
            Fs += [[p_ + j, p_ + (j + 1) % k, q_ + (j + 1) % k, q_ + j] for j in range(k)]
        OB.add(m, V, Fs)
    # deck: asphalt top, slab with fascia, underside
    V, Fs = [], []
    for i, s in enumerate(ss):
        o = len(V); V += [P(s, -half, 0.0), P(s, half, 0.0)]
        if i: Fs.append([o - 2, o - 1, o + 1, o])
    OB.add(MAT_ASPH, V, Fs)
    sweep(MAT_OPCON, [(-half - 0.4, -0.02), (half + 0.4, -0.02), (half + 0.4, -0.3), (-half - 0.4, -0.3)])
    sweep(MAT_OPCON, [(-half - 0.4, -0.02), (-half - 0.1, -0.02), (-half - 0.1, -0.3 - gd0), (-half - 0.4, -0.3 - gd0)])
    sweep(MAT_OPCON, [(half + 0.1, -0.02), (half + 0.4, -0.02), (half + 0.4, -0.3 - gd0), (half + 0.1, -0.3 - gd0)])
    gd = gd0
    ng = max(3, int(w / 2.6))
    for g in range(ng):
        tt = -half + 0.8 + (w - 1.6) * g / (ng - 1)
        sweep(MAT_OPCON, [(tt - 0.22, -0.3), (tt + 0.22, -0.3), (tt + 0.22, -0.3 - gd), (tt - 0.22, -0.3 - gd)])
    for sg in (-1, 1):
        e = sg * (half + 0.4)
        if hwy:
            sweep(MAT_OPCON, [(e, 0.0), (e - sg * 0.6, 0.0), (e - sg * 0.4, 0.3), (e - sg * 0.17, 0.81), (e, 0.81)])
        else:
            sweep(MAT_OPCON, [(e, 0.0), (e - sg * 0.35, 0.0), (e - sg * 0.35, 0.7), (e, 0.7)])
            for hz in (1.05,):
                sweep(MAT_POLE, [(e - sg * 0.17 + dt, hz + dz) for dt, dz in ((-0.04, -0.04), (0.04, -0.04), (0.04, 0.04), (-0.04, 0.04))])
            s = 1.0
            while s < ls.length - 0.5:
                q = P(s, e - sg * 0.17, 0.7); c_, u_ = F(s)
                _b_box(OB, MAT_POLE, q[:2], u_, 0.03, 0.03, q[2], q[2] + 0.35); s += 2.0
    # paint: edge lines + centre (two-way) or dashed lane lines (one-way)
    def line(tt, mt, dash):
        V, Fs = [], []
        for s0, s1 in zip(ss, ss[1:]):
            if dash and (s0 % 12.0) >= 3.0: continue
            o = len(V); V += [P(s0, tt - 0.06, 0.03), P(s0, tt + 0.06, 0.03), P(s1, tt + 0.06, 0.03), P(s1, tt - 0.06, 0.03)]
            Fs.append([o, o + 1, o + 2, o + 3])
        if V: OB.add(mt, V, Fs)
    MPW = MAT_PAINT_W if "MAT_PAINT_W" in globals() else MAT_BPAINT_W
    MPY = MAT_PAINT_Y if "MAT_PAINT_Y" in globals() else MAT_BPAINT_Y
    line(-half + 0.5, MPW, False); line(half - 0.5, MPW if t.get("oneway") == "yes" or hwy else MPW, False)
    try: lanes = int(t.get("lanes", "2"))
    except ValueError: lanes = 2
    if t.get("oneway") == "yes" or hw.endswith("_link") or hw == "motorway":
        for k in range(1, lanes): line(-half + 0.5 + (w - 1.0) * k / lanes, MPW, True)
    else:
        line(-0.1, MPY, False); line(0.1, MPY, False)
    # bents every ~30 m where the deck stands high; slid along to stay off the roads below; abutments at high ends
    nsp = max(1, int(round(ls.length / 30.0)))
    for k in range(1, nsp):
        s0 = ls.length * k / nsp; placed = False
        for ds in (0, 4, -4, 8, -8, 12, -12):
            s = s0 + ds
            if s < 4 or s > ls.length - 4: continue
            c, u = F(s); zt = Zs(s) - 0.3 - gd
            g = TZ(*c)
            if zt - g < 4.0: placed = True; break
            cols = [tt for tt in [-half + 1.5 + (w - 3.0) * i / max(1, int(w / 7.0)) for i in range(int(w / 7.0) + 1)]]
            pts = [(c[0] - u[1] * tt, c[1] + u[0] * tt) for tt in cols]
            if any(_ROADS_UNDER.contains(Point(x, y)) for x, y in pts): continue
            for x, y in pts:
                _b_cyl(OB, MAT_OPCON, (x, y, TZ(x, y) - 0.5), (x, y, zt - 1.2), 0.55, 12)
            _b_box(OB, MAT_OPCON, c, (-u[1], u[0]), half + 0.3, 0.75, zt - 1.2, zt)
            _npier += 1; placed = True; break
    for s in (0.0, ls.length):
        c, u = F(s); g = TZ(c[0] + u[0] * (1.5 if s == 0 else -1.5), c[1] + u[1] * (1.5 if s == 0 else -1.5))
        if Zs(s) - g > 1.5:
            _b_box(OB, MAT_OPCON, c, (-u[1], u[0]), half + 0.6, 0.6, g - 0.5, Zs(s) - 0.3 - gd)
    _nb += 1
OB.done("overpasses", "bridge")
print("generic bridges", _nb, "bents", _npier)
