"""Detailed (photoreal-level) countryside models, exec'd by countryside.py before it builds (owner, 2026-12-02: "I need
them at the level of handmade ones in city"; "every model you make has to be a photorealistic one").

Farmhouses are built by the city house builder itself (houses.py real_house: siding or brick in a period paint, double-hung
windows with casings, panel doors, porches with posts and railings, dormers, gutters and downspouts, corner boards,
chimneys, a front walk, shrubs, trash carts), fed with a made-up county-style record (year, storeys, wall, wings).
Barns: concrete foundation, vertical boards with battens, white corner boards, fascia and rake trim, gambrel or gable roof
of ribbed steel or shingles with a ridge cap, sliding doors with white X-braced frames on a track, a hayloft door under a
hay hood with its beam, small barn windows, cupolas with louvres and a weathervane rod, sometimes a lean-to.
Machine sheds: vertical-rib steel siding, coloured trim, ribbed roof, sliding doors, a walk door, skylight panels.
Stave silos with steel hoops, the unloading chute with ladder rungs and a dome; corrugated grain bins with vertical
stiffeners, roof ribs, a vent cap, a ladder, a door hatch and an aeration fan. Ruined barns lose boards (you see the dark
frame inside), roof bays and paint. Trailers: ribbed aluminium skin, framed windows, door and steps, skirting with vents,
roof seams, a window AC unit and a propane tank."""

M_BATTEN = {}
M_TRIMC = {c: _cm("trim_" + c, "", t, 0.6) for c, t in (("white", (0.88, 0.88, 0.85)), ("green", (0.08, 0.2, 0.1)), ("maroon", (0.3, 0.05, 0.04)),
                                                         ("charcoal", (0.12, 0.12, 0.13)), ("tan", (0.6, 0.5, 0.36)))}
M_RIBWALL = {c: _cm("rib_" + c, "corrugated_iron", t, 0.45, 0.55, 0.9) for c, t in (("grey", (0.78, 0.8, 0.82)), ("tan", (0.82, 0.74, 0.6)),
                                                                                   ("white", (0.92, 0.92, 0.9)), ("blue", (0.45, 0.55, 0.68)))}
M_FRAME = _cm("barn_frame", "wood_planks_grey", (0.25, 0.22, 0.2), 0.9, 0.0, 2.0)
M_INSIDE = _cm("barn_inside", "", (0.02, 0.018, 0.015), 0.95)
M_STAVE = _cm("stave", "concrete_wall_008", (0.86, 0.84, 0.8), 0.9, 0.0, 1.2)
M_HOOP = _cm("hoop", "rusty_metal_02", (0.55, 0.5, 0.46), 0.6, 0.6, 1.0)
M_FOUND2 = _cm("found2", "concrete_wall_008", (0.7, 0.68, 0.64), 0.9, 0.0, 2.0)
M_FAN = _cm("fan", "", (0.55, 0.57, 0.58), 0.4, 0.7)


def _wall_segs(w, d):
    """the four walls of a w x d body, counter-clockwise: (a0, b0, a1, b1, outward normal (na, nb), gable_end)"""
    return [(-w / 2, -d / 2, w / 2, -d / 2, (0, -1), True), (w / 2, -d / 2, w / 2, d / 2, (1, 0), False),
            (w / 2, d / 2, -w / 2, d / 2, (0, 1), True), (-w / 2, d / 2, -w / 2, -d / 2, (-1, 0), False)]


def _profile(w, h, rise, gambrel, ov=0.0):
    hw = w / 2
    if gambrel: return [(-hw - ov, h - 0.3 * ov), (-hw * 0.56, h + rise * 0.66), (0, h + rise), (hw * 0.56, h + rise * 0.66), (hw + ov, h - 0.3 * ov)]
    return [(-hw - ov, h - 0.4 * ov * rise / hw), (0, h + rise), (hw + ov, h - 0.4 * ov * rise / hw)]


def _top_at(u, w, h, rise, gambrel):
    pr = _profile(w, h, rise, gambrel)
    for (u0, z0), (u1, z1) in zip(pr, pr[1:]):
        if u0 - 1e-6 <= u <= u1 + 1e-6: return z0 + (z1 - z0) * (u - u0) / max(1e-6, u1 - u0)
    return h


def barn_body(F, w, d, h, rise, wallm, roofm, trimm, gambrel=True, boards=True, ribs=False, missing=0.0, roof_keep=1.0, r=None, lean=0.0):
    """walls (segmented so boards can be missing), battens or ribs, trim, foundation, roof with overhang, fascia, ridge cap"""
    r = r or random.Random(1)
    def Q(a, b, z): return F.P(a + lean * z, b, z)
    bx(F, M_FOUND2, 0, 0, w + 0.1, d + 0.1, -0.5, 0.55)
    for a0, b0, a1, b1, (na, nb), gend in _wall_segs(w, d):
        L = math.hypot(a1 - a0, b1 - b0); ua, ub = (a1 - a0) / L, (b1 - b0) / L
        n = max(1, int(L / 0.6))
        for k in range(n):
            t0, t1 = k / n, (k + 1) / n
            p0 = (a0 + (a1 - a0) * t0, b0 + (b1 - b0) * t0); p1 = (a0 + (a1 - a0) * t1, b0 + (b1 - b0) * t1)
            u0 = p0[0] if gend else 0; u1 = p1[0] if gend else 0
            z0t = _top_at(u0, w, h, rise, gambrel) if gend else h; z1t = _top_at(u1, w, h, rise, gambrel) if gend else h
            if missing and r.random() < missing:          # a board gone: the dark frame inside shows
                CS.add(M_INSIDE, [Q(p0[0] - na * 0.25, p0[1] - nb * 0.25, 0.55), Q(p1[0] - na * 0.25, p1[1] - nb * 0.25, 0.55), Q(p1[0] - na * 0.25, p1[1] - nb * 0.25, z1t), Q(p0[0] - na * 0.25, p0[1] - nb * 0.25, z0t)], [[0, 1, 2, 3], [3, 2, 1, 0]])
                continue
            CS.add(wallm, [Q(*p0, 0.55), Q(*p1, 0.55), Q(*p1, z1t), Q(*p0, z0t)], [[0, 1, 2, 3], [3, 2, 1, 0]])
            if boards:                                    # batten over the board joint
                a_, b_ = p0[0] + na * 0.02, p0[1] + nb * 0.02
                CS.add(wallm, [Q(a_ - ua * 0.04, b_ - ub * 0.04, 0.55), Q(a_ + ua * 0.04, b_ + ub * 0.04, 0.55), Q(a_ + ua * 0.04, b_ + ub * 0.04, z0t - 0.05), Q(a_ - ua * 0.04, b_ - ub * 0.04, z0t - 0.05)], [[0, 1, 2, 3]])
            if ribs:
                for f_ in (0.0, 0.5):
                    a_, b_ = p0[0] + (p1[0] - p0[0]) * f_ + na * 0.025, p0[1] + (p1[1] - p0[1]) * f_ + nb * 0.025
                    CS.add(wallm, [Q(a_ - ua * 0.03, b_ - ub * 0.03, 0.55), Q(a_ + ua * 0.03, b_ + ub * 0.03, 0.55), Q(a_ + ua * 0.03, b_ + ub * 0.03, z0t - 0.02), Q(a_ - ua * 0.03, b_ - ub * 0.03, z0t - 0.02)], [[0, 1, 2, 3]])
        # corner boards
        a_, b_ = a0 + na * 0.04, b0 + nb * 0.04
        CS.add(trimm, [Q(a_ - ua * 0.0, b_, 0.5), Q(a_ + ua * 0.2, b_ + ub * 0.2, 0.5), Q(a_ + ua * 0.2, b_ + ub * 0.2, h), Q(a_, b_, h)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    # roof: ribbed panels by bays, overhang, fascia and rake boards, ridge cap
    ov = 0.45; pr = _profile(w, h, rise, gambrel, ov); hd = d / 2 + ov
    nb_ = max(1, int(d / 2.4))
    for k in range(nb_):
        if roof_keep < 1 and r.random() > roof_keep: continue
        v0, v1 = -hd + 2 * hd * k / nb_, -hd + 2 * hd * (k + 1) / nb_
        for (u0, z0), (u1, z1) in zip(pr, pr[1:]):
            CS.add(roofm, [Q(u0, v0, z0), Q(u1, v0, z1), Q(u1, v1, z1), Q(u0, v1, z0)], [[0, 1, 2, 3], [3, 2, 1, 0]])
            if ribs or roofm in (M_TIN, M_RUST2):
                for j in range(int((v1 - v0) / 0.3)):
                    vv = v0 + j * 0.3
                    CS.add(roofm, [Q(u0, vv, z0 + 0.03), Q(u1, vv, z1 + 0.03), Q(u1, vv + 0.04, z1 + 0.03), Q(u0, vv + 0.04, z0 + 0.03)], [[0, 1, 2, 3]])
    if roof_keep >= 1:
        bx(F, roofm, 0, 0, 0.35, 2 * hd, h + rise - 0.05, h + rise + 0.12)
        for sgn in (-1, 1):                               # rake boards along the gable edges
            for (u0, z0), (u1, z1) in zip(pr, pr[1:]):
                CS.add(trimm, [Q(u0, sgn * hd, z0 - 0.22), Q(u1, sgn * hd, z1 - 0.22), Q(u1, sgn * hd, z1 + 0.02), Q(u0, sgn * hd, z0 + 0.02)], [[0, 1, 2, 3], [3, 2, 1, 0]])
        for su in (-1, 1):                                # eave fascia
            u_, z_ = pr[0] if su < 0 else pr[-1]
            CS.add(trimm, [Q(u_, -hd, z_ - 0.22), Q(u_, hd, z_ - 0.22), Q(u_, hd, z_ + 0.02), Q(u_, -hd, z_ + 0.02)], [[0, 1, 2, 3], [3, 2, 1, 0]])


def xdoor(F, a, b, w, h, z0, doorm, trimm, face=1):
    """a barn door on a wall facing local +b (face 1) or -b: boards, white frame and X brace"""
    bb = b + face * 0.06
    def P(u, z): return F.P(a + u, bb, z0 + z)
    CS.add(doorm, [P(-w / 2, 0), P(w / 2, 0), P(w / 2, h), P(-w / 2, h)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    bb2 = b + face * 0.1
    def T(u0, z0_, u1, z1_, t=0.09):
        dx, dz = u1 - u0, z1_ - z0_; L = math.hypot(dx, dz); px, pz = -dz / L * t, dx / L * t
        CS.add(trimm, [F.P(a + u0 - px, bb2, z0 + z0_ - pz), F.P(a + u1 - px, bb2, z0 + z1_ - pz), F.P(a + u1 + px, bb2, z0 + z1_ + pz), F.P(a + u0 + px, bb2, z0 + z0_ + pz)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    for u0, z0_, u1, z1_ in ((-w / 2, 0, -w / 2, h), (w / 2, 0, w / 2, h), (-w / 2, h, w / 2, h), (-w / 2, h * 0.5, w / 2, h * 0.5), (-w / 2, 0, w / 2, 0),
                             (-w / 2, 0, w / 2, h * 0.5), (w / 2, 0, -w / 2, h * 0.5), (-w / 2, h * 0.5, w / 2, h), (w / 2, h * 0.5, -w / 2, h)):
        T(u0, z0_, u1, z1_)


def cupola(F, a, b, z, s, roofm, wallm, trimm):
    bx(F, wallm, a, b, s, s, z, z + s * 0.9)
    for sg in (-1, 1):
        for k in range(5):
            CS.add(M_DARK, [F.P(a - s * 0.35, b + sg * (s / 2 + 0.02), z + 0.15 + k * 0.13), F.P(a + s * 0.35, b + sg * (s / 2 + 0.02), z + 0.15 + k * 0.13),
                            F.P(a + s * 0.35, b + sg * (s / 2 + 0.02), z + 0.22 + k * 0.13), F.P(a - s * 0.35, b + sg * (s / 2 + 0.02), z + 0.22 + k * 0.13)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    zt = z + s * 0.9; o = s * 0.65
    CS.add(roofm, [F.P(a - o, b - o, zt), F.P(a + o, b - o, zt), F.P(a + o, b + o, zt), F.P(a - o, b + o, zt), F.P(a, b, zt + s * 0.7)], [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
    cyl(F, M_DARK, a, b, 0.025, zt + s * 0.7, zt + s * 0.7 + 1.1, n=6)
    bx(F, M_DARK, a, b, 0.6, 0.03, zt + s * 0.7 + 0.8, zt + s * 0.7 + 0.83); bx(F, M_DARK, a, b, 0.03, 0.6, zt + s * 0.7 + 0.8, zt + s * 0.7 + 0.83)


def barn(F, r, color="red", ruin=False):
    w, d = r.uniform(12, 15), r.uniform(20, 30); h = r.uniform(4.6, 5.4); gam = r.random() < 0.7; rise = r.uniform(5.5, 7.0) if gam else r.uniform(4.0, 5.0)
    wallm = M_OLDWOOD if ruin else M_BARN[color]; trimm = M_OLDWOOD if ruin else (M_TRIMC["white"] if color != "white" else M_TRIMC["maroon"])
    roofm = (M_RUST2 if ruin else (M_TIN if r.random() < 0.55 else M_SHINGLE))
    lean = r.uniform(-0.035, 0.035) if ruin else 0.0
    barn_body(F, w, d, h, rise, wallm, roofm, trimm, gambrel=gam, missing=(r.uniform(0.12, 0.35) if ruin else 0.0), roof_keep=(r.uniform(0.35, 0.75) if ruin else 1.0), r=r, lean=lean)
    # front gable end (local +b): sliding doors on a track, the hayloft door, hay hood
    dw = min(4.4, w * 0.32); doorm = M_OLDWOOD if ruin else wallm
    if not ruin or r.random() < 0.6:
        xdoor(F, -dw / 2 - 0.05, d / 2, dw, 4.0, 0.55, doorm, trimm); xdoor(F, dw / 2 + 0.05, d / 2, dw, 4.0, 0.55, doorm, trimm)
    else: panel(F, M_INSIDE, 0, d / 2, dw * 2, 0.55, 4.55)
    bx(F, M_DARK, 0, d / 2 + 0.2, dw * 4, 0.12, 4.7, 4.85)
    xdoor(F, 0, d / 2, 1.8, 2.0, h + 0.6, M_INSIDE if ruin else doorm, trimm)
    if not ruin:
        zt = h + rise
        CS.add(M_TIN if roofm is M_TIN else roofm, [F.P(-1.2, d / 2, zt - 0.9), F.P(0, d / 2, zt + 0.05), F.P(0, d / 2 + 1.6, zt - 0.1), F.P(-1.2, d / 2 + 1.6, zt - 1.0)], [[0, 1, 2, 3], [3, 2, 1, 0]])
        CS.add(M_TIN if roofm is M_TIN else roofm, [F.P(1.2, d / 2, zt - 0.9), F.P(0, d / 2, zt + 0.05), F.P(0, d / 2 + 1.6, zt - 0.1), F.P(1.2, d / 2 + 1.6, zt - 1.0)], [[0, 1, 2, 3], [3, 2, 1, 0]])
        bx(F, M_FRAME, 0, d / 2 + 0.9, 0.18, 1.8, zt - 0.5, zt - 0.32)
        for k in range(r.choice([1, 1, 2])): cupola(F, 0, -d / 4 + k * d / 2 if k else (0 if r.random() < 0.5 else -d / 4), h + rise + 0.1, 1.3, roofm, M_TRIMC["white"] if color == "red" else wallm, trimm)
    # side windows
    for sg in (-1, 1):
        for k in range(int(d / 6)):
            b_ = -d / 2 + 3 + k * 6
            if ruin and r.random() < 0.5:
                CS.add(M_INSIDE, [F.P(sg * (w / 2 + 0.07), b_ - 0.45, 1.6), F.P(sg * (w / 2 + 0.07), b_ + 0.45, 1.6), F.P(sg * (w / 2 + 0.07), b_ + 0.45, 2.4), F.P(sg * (w / 2 + 0.07), b_ - 0.45, 2.4)], [[0, 1, 2, 3], [3, 2, 1, 0]])
            else:
                x_, y_ = F.xy(sg * (w / 2 + 0.06), b_); part("hp_attic", "#ece9e0" if not ruin else "#6a645c", x_, y_, F.z + 1.4, F.s[0] * sg, F.s[1] * sg)
    if not ruin and r.random() < 0.45:                    # lean-to along one side
        sg = r.choice([-1, 1]); lw = 4.5
        for k in range(int(d / 4) + 1):
            bb = -d / 2 + 0.3 + k * (d - 0.6) / int(d / 4)
            bx(F, M_FRAME, sg * (w / 2 + lw), bb, 0.2, 0.2, 0, 3.0)
        CS.add(M_TIN, [F.P(sg * (w / 2), -d / 2 - 0.3, 4.2), F.P(sg * (w / 2), d / 2 + 0.3, 4.2), F.P(sg * (w / 2 + lw + 0.4), d / 2 + 0.3, 2.9), F.P(sg * (w / 2 + lw + 0.4), -d / 2 - 0.3, 2.9)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    foot_add(F, w + 10, d + 4)


def machine_shed(F, r):
    w, d, h = r.uniform(14, 18), r.uniform(24, 36), r.uniform(4.5, 5.5)
    col = r.choice(list(M_RIBWALL)); trim = M_TRIMC[r.choice(["green", "maroon", "charcoal", "white", "tan"])]
    barn_body(F, w, d, h, w * 0.18, M_RIBWALL[col], M_TIN, trim, gambrel=False, boards=False, ribs=True, r=r)
    for sg in (-1, 1): xdoor(F, sg * 3.1, d / 2, 6.0, 4.2, 0.55, M_RIBWALL[col], trim)
    bx(F, trim, 0, d / 2 + 0.25, 13, 0.15, 4.85, 5.0)
    x_, y_ = F.xy(-w / 2 - 0.06, -d / 4); part("hp_door_w", "#ece9e0", x_, y_, F.z + 0.55, -F.s[0], -F.s[1])
    for k in range(3):                                    # translucent skylight panels in the roof
        b_ = -d / 2 + d * (k + 1) / 4
        for sgn in (-1, 1):
            u0, u1 = sgn * w * 0.15, sgn * w * 0.4; z0 = h + w * 0.18 * (1 - abs(u0) / (w / 2)); z1 = h + w * 0.18 * (1 - abs(u1) / (w / 2))
            CS.add(_cm("skylight", "", (0.85, 0.85, 0.75), 0.3), [F.P(u0, b_ - 0.5, z0 + 0.05), F.P(u1, b_ - 0.5, z1 + 0.05), F.P(u1, b_ + 0.5, z1 + 0.05), F.P(u0, b_ + 0.5, z0 + 0.05)], [[0, 1, 2, 3]])
    foot_add(F, w + 2, d + 2)


def stave_silo(F, a, b, r, h, blue=False):
    rad = 3.0
    cyl(F, _cm("harvestore", "", (0.06, 0.12, 0.3), 0.35, 0.3) if blue else M_STAVE, a, b, rad, -0.3, h, n=28, top=("dome", 2.4), capm=M_STEEL)
    if not blue:
        for k in range(int(h / 0.75)):                    # steel hoops
            z = 0.6 + k * 0.75; S = [F.P(a + (rad + 0.03) * math.cos(2 * math.pi * i / 28), b + (rad + 0.03) * math.sin(2 * math.pi * i / 28), z) for i in range(28)]
            CS.add(M_HOOP, S + [(p[0], p[1], p[2] + 0.05) for p in S], [[i, (i + 1) % 28, 28 + (i + 1) % 28, 28 + i] for i in range(28)])
    else:
        for k in range(14):
            t = 2 * math.pi * k / 14; ca, sa = math.cos(t), math.sin(t)
            CS.add(M_STEEL, [F.P(a + (rad + 0.02) * ca - sa * 0.04, b + (rad + 0.02) * sa + ca * 0.04, 0), F.P(a + (rad + 0.02) * ca + sa * 0.04, b + (rad + 0.02) * sa - ca * 0.04, 0),
                             F.P(a + (rad + 0.02) * ca + sa * 0.04, b + (rad + 0.02) * sa - ca * 0.04, h), F.P(a + (rad + 0.02) * ca - sa * 0.04, b + (rad + 0.02) * sa + ca * 0.04, h)], [[0, 1, 2, 3]])
    # unloading chute with ladder rungs, roofed at the top
    ca_, cb_ = a, b + rad + 0.45
    bx(F, M_STEEL if blue else M_STAVE, ca_, cb_, 0.9, 0.8, 0, h + 1.0)
    for k in range(int(h / 0.35)): bx(F, M_DARK, ca_, cb_ + 0.42, 0.55, 0.04, 0.4 + k * 0.35, 0.43 + k * 0.35)
    CS.add(M_TIN, [F.P(ca_ - 0.6, cb_ - 0.6, h + 1.0), F.P(ca_ + 0.6, cb_ - 0.6, h + 1.0), F.P(ca_ + 0.6, cb_ + 0.6, h + 0.6), F.P(ca_ - 0.6, cb_ + 0.6, h + 0.6)], [[0, 1, 2, 3], [3, 2, 1, 0]])


def grain_bin(F, a, b, r, rad=4.2, h=6.5):
    n = 32
    cyl(F, M_TIN, a, b, rad, -0.25, h, n=n, top=("cone", rad * 0.6), capm=M_STEEL)
    for k in range(12):                                   # vertical stiffeners
        t = 2 * math.pi * k / 12; ca, sa = math.cos(t), math.sin(t)
        CS.add(M_STEEL, [F.P(a + (rad + 0.04) * ca - sa * 0.05, b + (rad + 0.04) * sa + ca * 0.05, 0), F.P(a + (rad + 0.04) * ca + sa * 0.05, b + (rad + 0.04) * sa - ca * 0.05, 0),
                         F.P(a + (rad + 0.04) * ca + sa * 0.05, b + (rad + 0.04) * sa - ca * 0.05, h), F.P(a + (rad + 0.04) * ca - sa * 0.05, b + (rad + 0.04) * sa + ca * 0.05, h)], [[0, 1, 2, 3]])
    for k in range(16):                                   # roof ribs
        t = 2 * math.pi * k / 16; ca, sa = math.cos(t), math.sin(t)
        CS.add(M_STEEL, [F.P(a + (rad + 0.15) * ca, b + (rad + 0.15) * sa, h + 0.02), F.P(a + 0.4 * ca, b + 0.4 * sa, h + rad * 0.6 * (1 - 0.4 / rad) + 0.04),
                         F.P(a + 0.4 * ca + sa * 0.06, b + 0.4 * sa - ca * 0.06, h + rad * 0.6 * (1 - 0.4 / rad) + 0.04), F.P(a + (rad + 0.15) * ca + sa * 0.06, b + (rad + 0.15) * sa - ca * 0.06, h + 0.02)], [[0, 1, 2, 3]])
    cyl(F, M_STEEL, a, b, 0.55, h + rad * 0.6 - 0.2, h + rad * 0.6 + 0.35, n=12, top=("cone", 0.3))
    t = r.uniform(0, 6.28); ca, sa = math.cos(t), math.sin(t)
    for k in range(int(h / 0.32)):                        # ladder
        CS.add(M_STEEL, [F.P(a + (rad + 0.3) * ca - sa * 0.22, b + (rad + 0.3) * sa + ca * 0.22, 0.4 + k * 0.32), F.P(a + (rad + 0.3) * ca + sa * 0.22, b + (rad + 0.3) * sa - ca * 0.22, 0.4 + k * 0.32),
                         F.P(a + (rad + 0.3) * ca + sa * 0.22, b + (rad + 0.3) * sa - ca * 0.22, 0.43 + k * 0.32), F.P(a + (rad + 0.3) * ca - sa * 0.22, b + (rad + 0.3) * sa + ca * 0.22, 0.43 + k * 0.32)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    t2 = t + 1.3; c2, s2 = math.cos(t2), math.sin(t2)                                   # aeration fan and door hatch
    bx(F, M_FAN, a + (rad + 0.7) * c2, b + (rad + 0.7) * s2, 1.0, 1.0, 0, 1.0, rot=t2); hcyl(F, M_FAN, a + (rad + 1.3) * c2, b + (rad + 1.3) * s2, 0.6, 0.45, 0.6, t2)
    t3 = t - 1.4; c3, s3 = math.cos(t3), math.sin(t3)
    bx(F, M_STEEL, a + (rad + 0.05) * c3, b + (rad + 0.05) * s3, 0.8, 0.08, 0.3, 1.3, rot=t3 + math.pi / 2)
    cyl(F, M_FOUND2, a, b, rad + 0.6, -0.4, 0.12, n=n)


_HID = [0]


def farmhouse(Fh, r, year, two=True):
    """a farmhouse built by the city house builder (houses.py real_house) from a made-up county record"""
    global HB
    _HID[0] += 1
    w, d = (r.uniform(7.5, 9.0), r.uniform(9.5, 12.0)) if two else (r.uniform(8, 9.5), r.uniform(13, 17))
    eave = 5.7 if two else 2.9; top = eave + (r.uniform(2.6, 3.6) if two else r.uniform(1.8, 2.4))
    rect = [Fh.xy(-w / 2, -d / 2), Fh.xy(w / 2, -d / 2), Fh.xy(w / 2, d / 2), Fh.xy(-w / 2, d / 2)]
    wings = [{"rect": rect, "h": top, "eave": eave, "shape": r.choice(["gable", "gable", "gable_cross", "hip"]) if two else r.choice(["gable", "hip"]), "n": 40}]
    if two and r.random() < 0.6:                          # one-storey kitchen ell at the back
        ew, ed = r.uniform(4.5, 6), r.uniform(5, 7); ea = r.choice([-1, 1]) * (w / 2 - ew / 2)
        wings.append({"rect": [Fh.xy(ea - ew / 2, -d / 2 - ed), Fh.xy(ea + ew / 2, -d / 2 - ed), Fh.xy(ea + ew / 2, -d / 2 + 0.3), Fh.xy(ea - ew / 2, -d / 2 + 0.3)],
                      "h": 5.0, "eave": 3.0, "shape": "gable", "n": 30})
    pg = unary_union([Polygon(wg["rect"]) for wg in wings]).buffer(0)
    wall = r.choices(["wood", "", "brick"], weights=[45, 45, 10])[0]
    era = "old" if year < 1915 else "mid" if year < 1946 else "post"
    paint = r.choice(["#f3f1ea", "#f3f1ea", "#efe9da", "#d9cdb0", "#c9c2a8", "#a9b3a0", "#e8dcc0", "#b8b6ae"])
    b = {"id": "cs_farmhouse_%d" % _HID[0], "tags": {"c:year": str(year), "c:stories": "2" if two else "1", "c:wall": wall},
         "look": {"wall": paint, "trim": r.choice(["#f4f2ec", "#f4f2ec", "#2f3a2f", "#3a2e28"]), "roof": r.choice(["#3e3a38", "#4a4644", "#55504b", "#2e3034"])},
         "wings": wings}
    old_hb = HB; HB = MB(); HB.cur = {}
    try: real_house(b, pg, {}, Fh.z)
    except Exception as e: print("farmhouse failed", e)
    HB.done("cs_farmhouses_%d" % _HID[0], "houses"); HB = old_hb
    CS_FOOT.append(pg.buffer(1.5))


def farmstead(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"])
    Hf = Fr(*F.xy(r.uniform(-16, -8), r.uniform(12, 18)), it["r"], F.z)
    farmhouse(Hf, r, r.choice([1885, 1898, 1905, 1912, 1920, 1928, 1955, 1968]), two=r.random() < 0.8)
    Bf = Fr(*F.xy(r.uniform(4, 14), r.uniform(-24, -12)), it["r"] + r.choice([0, math.pi / 2, math.pi]), F.z)
    barn(Bf, r, it.get("barn", "red"))
    sa, sb = Bf.xy(9.5, -6)
    if r.random() < 0.75: stave_silo(Fr(sa, sb, it["r"], F.z), 0, 0, r, r.uniform(14, 21), blue=r.random() < 0.3)
    nb = r.choice([0, 2, 3, 4])
    for k in range(nb): grain_bin(Fr(*F.xy(-34 + (k % 2) * 10, -16 - (k // 2) * 10), 0, F.z), 0, 0, r, rad=r.uniform(3.6, 4.6), h=r.uniform(5.5, 7.5))
    if r.random() < 0.8: machine_shed(Fr(*F.xy(r.uniform(-34, -26), r.uniform(-48, -40)), it["r"] + math.pi / 2, F.z), r)
    rx, ry = it.get("rx", F.x), it.get("ry", F.y)
    yard = Polygon([F.xy(-44, -60), F.xy(26, -60), F.xy(26, -6), F.xy(-44, -6)])
    drive = LineString([(rx, ry), F.xy(-2, 8), F.xy(-6, -12)]).buffer(2.2)
    ground(drive.union(yard), M_GRAVEL)
    for k in range(r.randint(5, 10)):
        CS_TREES.append((*F.xy(r.uniform(-30, 24), r.uniform(26, 34) if k < 3 else r.uniform(-74, -66)), r.uniform(10, 19)))
    if globals().get("CAMPUS_PROPS") is not None and r.random() < 0.85: CAMPUS_PROPS.append(("fleet", *F.xy(-5, -2), it["r"] + math.pi / 2))


def abandoned_barn(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"] + r.uniform(-0.4, 0.4))
    barn(F, r, ruin=True)
    for k in range(r.randint(6, 14)):                     # fallen boards, a rusted implement
        bx(F, M_OLDWOOD, r.uniform(-10, 10), r.uniform(-16, 16), r.uniform(0.2, 0.3), r.uniform(2, 4), 0, 0.05, rot=r.uniform(0, 3))
    CS_TREES.extend((*F.xy(r.uniform(-11, 11), r.uniform(-14, 14)), r.uniform(5, 11)) for _ in range(r.randint(1, 4)))


def trailer(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"] + math.pi / 2 + r.uniform(-0.2, 0.2))
    L_, W_ = r.uniform(16, 20), 4.3; hz = 0.75
    skin = r.choice([M_RIBWALL["white"], M_RIBWALL["tan"], M_RIBWALL["grey"], M_RIBWALL["blue"]])
    # skirting with vents, ribbed skin with horizontal ribs, roof seams
    bx(F, r.choice([M_RIBWALL["tan"], M_RUST2, M_PLY]), 0, 0, W_ - 0.1, L_ - 0.1, -0.1, hz)
    for sg in (-1, 1):
        for k in range(int(L_ / 3)): CS.add(M_DARK, [F.P(sg * (W_ / 2 - 0.02), -L_ / 2 + 1.5 + k * 3 - 0.2, 0.25), F.P(sg * (W_ / 2 - 0.02), -L_ / 2 + 1.5 + k * 3 + 0.2, 0.25), F.P(sg * (W_ / 2 - 0.02), -L_ / 2 + 1.5 + k * 3 + 0.2, 0.45), F.P(sg * (W_ / 2 - 0.02), -L_ / 2 + 1.5 + k * 3 - 0.2, 0.45)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    bx(F, skin, 0, 0, W_, L_, hz, 3.3)
    for zz in [hz + 0.3 + k * 0.3 for k in range(8)]:
        for sg in (-1, 1): CS.add(skin, [F.P(sg * (W_ / 2 + 0.015), -L_ / 2, zz), F.P(sg * (W_ / 2 + 0.015), L_ / 2, zz), F.P(sg * (W_ / 2 + 0.015), L_ / 2, zz + 0.04), F.P(sg * (W_ / 2 + 0.015), -L_ / 2, zz + 0.04)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    CS.add(M_STEEL, [F.P(-W_ / 2 - 0.05, -L_ / 2 - 0.05, 3.3), F.P(W_ / 2 + 0.05, -L_ / 2 - 0.05, 3.3), F.P(W_ / 2 + 0.05, L_ / 2 + 0.05, 3.3), F.P(-W_ / 2 - 0.05, L_ / 2 + 0.05, 3.3), F.P(0, -L_ / 2, 3.45), F.P(0, L_ / 2, 3.45)], [[0, 1, 5, 4], [1, 2, 5], [2, 3, 4, 5], [3, 0, 4], [0, 4, 3]])
    for k in range(int(L_ / 1.2)): bx(F, M_STEEL, 0, -L_ / 2 + 0.6 + k * 1.2, W_ - 0.2, 0.05, 3.3, 3.42)
    trim = "#ece9e0" if skin is not M_RIBWALL["white"] else "#4a4a46"
    for k in range(int(L_ / 3.6)):                        # windows with frames on both long sides, a door with steps
        bb = -L_ / 2 + 1.8 + k * 3.6
        for sg in (-1, 1):
            if sg == -1 and abs(bb) < 1.5: continue
            x_, y_ = F.xy(sg * (W_ / 2 + 0.02), bb); part("hp_win", trim, x_, y_, F.z + hz + 0.75, F.s[0] * sg, F.s[1] * sg)
    x_, y_ = F.xy(-W_ / 2 - 0.02, 0.5); part("hp_door_w", trim, x_, y_, F.z + hz, -F.s[0], -F.s[1])
    x_, y_ = F.xy(-W_ / 2 - 0.02, 0.5); part("hp_steps", trim, x_, y_, F.z + hz - 0.55, -F.s[0], -F.s[1])
    bx(F, M_STEEL, W_ / 2 + 0.3, 3.0, 0.6, 0.7, hz + 1.2, hz + 1.65)                    # window AC unit
    cyl(F, M_WHITE, -W_ / 2 - 1.3, -L_ / 2 + 2, 0.4, 0.0, 1.3, n=12, top=("dome", 0.35))   # propane tank (upright)
    foot_add(F, W_ + 2, L_ + 1)
    if r.random() < 0.6: Sh = Fr(*F.xy(r.uniform(6, 9), r.uniform(-6, 6)), it["r"], F.z); barn_body(Sh, 3.0, 3.6, 2.2, 0.9, M_PLY, M_RUST, M_TRIMC["tan"], gambrel=r.random() < 0.5, r=r)
    if globals().get("CAMPUS_PROPS") is not None and r.random() < 0.6: CAMPUS_PROPS.append(("fleet", *F.xy(-6, r.uniform(-5, 5)), it["r"] + r.uniform(0, 6)))
    for k in range(r.randint(2, 6)): bx(F, r.choice(M_LITTER + M_HULKS), r.uniform(-8, 8), r.uniform(-12, 12), r.uniform(0.4, 1.4), r.uniform(0.4, 1.4), 0, r.uniform(0.2, 0.9), rot=r.uniform(0, 3))
    ground(Point(F.x, F.y).buffer(L_ * 0.7), M_DIRT2, 0.05)


def shack(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"] + r.uniform(-0.3, 0.3))
    w, d, h = r.uniform(3.6, 5), r.uniform(4.2, 6), r.uniform(2.4, 2.8)
    barn_body(F, w, d, h, 0.9, r.choice([M_PLY, M_OLDWOOD]), r.choice([M_RUST, M_RUST2]), M_OLDWOOD, gambrel=False, missing=r.uniform(0.0, 0.15), r=r)
    x_, y_ = F.xy(0, d / 2 + 0.02); part("hp_door_r", "#6a645c", x_, y_, F.z + 0.55, F.f[0], F.f[1])
    x_, y_ = F.xy(w / 2 + 0.02, 0); part("hp_attic", "#6a645c", x_, y_, F.z + 1.2, F.s[0], F.s[1])
    foot_add(F, w + 1, d + 1)
    for k in range(r.randint(1, 5)): bx(F, r.choice(M_LITTER + M_HULKS), r.uniform(-6, 6), r.uniform(-6, 6), r.uniform(0.3, 1.2), r.uniform(0.3, 1.2), 0, r.uniform(0.2, 0.8), rot=r.uniform(0, 3))
    CS_TREES.extend((*F.xy(r.uniform(-9, 9), r.uniform(-14, -7)), r.uniform(7, 14)) for _ in range(r.randint(1, 3)))


# ---------------------------------------------------------------- vehicles and machines
def _extrude_profile(F, m, prof, a, b, z, half_w, rot):
    """side profile [(along, up)] extruded across half_w each way; local direction rot"""
    ca, sa = math.cos(rot), math.sin(rot); n = len(prof)
    def P(t, w, h): return F.P(a + ca * t - sa * w, b + sa * t + ca * w, z + h)
    V = [P(t, -half_w, h) for t, h in prof] + [P(t, half_w, h) for t, h in prof]
    Fc = [list(range(n))[::-1], list(range(n, 2 * n))] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    CS.add(m, V, Fc)


def car_hulk(F, a, b, z, rot, r, wrecked=True):
    paint = r.choice(M_HULKS)
    prof = [(-2.3, 0.32), (2.3, 0.32), (2.32, 0.72), (2.2, 0.88), (1.15, 0.96), (0.62, 1.38), (-0.85, 1.42), (-1.55, 1.0), (-2.32, 0.94)]
    lift = 0.0 if (wrecked and r.random() < 0.5) else 0.0
    _extrude_profile(F, paint, prof, a, b, z + lift, 0.86, rot)
    ca, sa = math.cos(rot), math.sin(rot)
    def P(t, w, h): return F.P(a + ca * t - sa * w, b + sa * t + ca * w, z + lift + h)
    for sg in (-1, 1):                                    # side windows, dark (some smashed: no glass, darker)
        CS.add(M_DARK, [P(0.55, sg * 0.87, 1.0), P(-0.8, sg * 0.87, 1.0), P(-0.82, sg * 0.87, 1.36), P(0.58, sg * 0.87, 1.33)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    CS.add(M_DARK, [P(1.12, -0.75, 0.98), P(1.12, 0.75, 0.98), P(0.66, 0.72, 1.35), P(0.66, -0.72, 1.35)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    CS.add(M_DARK, [P(-1.5, -0.75, 1.02), P(-1.5, 0.75, 1.02), P(-0.9, 0.72, 1.38), P(-0.9, -0.72, 1.38)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    for t in (-1.45, 1.4):
        for sg in (-1, 1):
            if wrecked and r.random() < 0.35: continue    # wheel gone: the hulk sits on its rims
            hcyl(F, M_TIRE, a + ca * t - sa * sg * 0.72, b + sa * t + ca * sg * 0.72, z + 0.33, 0.33, 0.22, rot + math.pi / 2, n=12)
    if wrecked and r.random() < 0.3:                      # hood up / gone
        CS.add(paint, [P(2.2, -0.8, 0.9), P(2.2, 0.8, 0.9), P(1.3, 0.8, 1.7), P(1.3, -0.8, 1.7)], [[0, 1, 2, 3], [3, 2, 1, 0]])


def tractor_model(F, a, b, rot, m, r):
    ca, sa = math.cos(rot), math.sin(rot)
    Fl = Fr(*F.xy(a, b), F_rot(F) + rot, F.z)
    bx(Fl, M_DARK, 0, 0.2, 0.7, 3.4, 0.55, 0.9)                                      # frame
    _extrude_profile(Fl, m, [(0.2, 0.9), (2.0, 0.9), (2.05, 1.55), (1.9, 1.75), (0.2, 1.85)], 0, 0, 0, 0.42, math.pi / 2)   # hood
    bx(Fl, m, 0, -0.9, 1.0, 1.4, 0.9, 1.6)
    for sg in (-1, 1):                                                               # fenders
        CS.add(m, [Fl.P(sg * 0.65, -1.9, 1.5), Fl.P(sg * 1.35, -1.9, 1.5), Fl.P(sg * 1.35, -0.2, 1.5), Fl.P(sg * 0.65, -0.2, 1.5)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    for sa_ in (-0.75, 0.75):
        for sb_ in (-1.6, -0.2): bx(Fl, M_DARK, sa_, sb_, 0.07, 0.07, 1.6, 3.0)       # cab posts
    bx(Fl, M_GLASS, 0, -0.9, 1.45, 1.35, 1.6, 2.95); bx(Fl, m, 0, -0.9, 1.75, 1.75, 2.95, 3.12)
    cyl(Fl, M_DARK, 0.25, 1.4, 0.06, 1.8, 2.9, n=8)                                  # exhaust stack
    for sg in (-1, 1):
        hcyl(Fl, M_TIRE, sg * 1.0, -1.05, 0.88, 0.88, 0.5, 0.0, n=20); hcyl(Fl, M_YEL if r.random() < 0.5 else m, sg * 1.0, -1.05, 0.88, 0.45, 0.52, 0.0, n=12)
        hcyl(Fl, M_TIRE, sg * 0.85, 1.55, 0.5, 0.5, 0.32, 0.0, n=16)


def F_rot(F): return math.atan2(F.f[1], F.f[0])


def dump_truck(F, a, b, rot, r):
    Fl = Fr(*F.xy(a, b), F_rot(F) + rot, F.z)
    cm = r.choice([M_WHITE, M_TRAC["red"], M_YEL])
    bx(Fl, M_DARK, 0, 0, 1.1, 7.6, 0.6, 1.0)
    _extrude_profile(Fl, cm, [(2.3, 1.0), (3.6, 1.0), (3.7, 1.7), (3.2, 1.9), (2.3, 1.95)], 0, 0, 0, 1.1, math.pi / 2)
    bx(Fl, cm, 0, 1.75, 2.4, 1.7, 1.0, 3.1); bx(Fl, M_GLASS, 0, 2.62, 2.1, 0.06, 2.0, 2.95)
    _extrude_profile(Fl, M_RUST2, [(-3.8, 1.05), (1.0, 1.05), (1.1, 2.6), (-3.9, 2.4)], 0, 0, 0, 1.2, math.pi / 2)
    for t in (2.6, -1.4, -2.8):
        for sg in (-1, 1): hcyl(Fl, M_TIRE, sg * 1.05, t, 0.55, 0.55, 0.42 if t > 0 else 0.7, 0.0, n=16)


def dozer(F, a, b, rot, z=0.0):
    Fl = Fr(*F.xy(a, b), F_rot(F) + rot, F.z + z)
    for sg in (-1, 1):                                                               # tracks
        bx(Fl, M_DARK, sg * 1.25, 0, 0.6, 3.2, 0.0, 0.95)
        for t in (-1.6, 1.6): hcyl(Fl, M_DARK, sg * 1.25, t, 0.475, 0.475, 0.6, 0.0, n=12)
    bx(Fl, M_YEL, 0, -0.2, 1.9, 3.0, 0.95, 2.0); bx(Fl, M_YEL, 0, 0.9, 1.6, 1.6, 2.0, 2.3)
    for sa_ in (-0.7, 0.7):
        for sb_ in (-1.4, -0.2): bx(Fl, M_DARK, sa_, sb_, 0.08, 0.08, 2.0, 3.4)
    bx(Fl, M_GLASS, 0, -0.8, 1.3, 1.1, 2.0, 3.3); bx(Fl, M_YEL, 0, -0.8, 1.6, 1.4, 3.35, 3.5)
    CS.add(M_YEL, [Fl.P(-1.8, 2.3, 0.0), Fl.P(1.8, 2.3, 0.0), Fl.P(1.8, 2.55, 1.3), Fl.P(-1.8, 2.55, 1.3)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    for sg in (-1, 1): bx(Fl, M_YEL, sg * 1.0, 1.85, 0.15, 1.2, 0.5, 0.8)
    cyl(Fl, M_DARK, 0.5, 0.9, 0.07, 2.3, 3.4, n=8)


def loader(F, a, b, rot, z=0.0):
    Fl = Fr(*F.xy(a, b), F_rot(F) + rot, F.z + z)
    bx(Fl, M_YEL, 0, -0.8, 2.0, 3.0, 0.8, 2.2); bx(Fl, M_YEL, 0, 1.4, 1.6, 1.6, 0.8, 1.8)
    for sa_ in (-0.8, 0.8):
        for sb_ in (-1.2, 0.2): bx(Fl, M_DARK, sa_, sb_, 0.08, 0.08, 2.2, 3.6)
    bx(Fl, M_GLASS, 0, -0.5, 1.5, 1.3, 2.2, 3.5); bx(Fl, M_YEL, 0, -0.5, 1.9, 1.7, 3.55, 3.7)
    for sg in (-1, 1):
        bx(Fl, M_YEL, sg * 0.7, 2.6, 0.2, 1.8, 1.0, 1.4)
        for t in (-1.4, 1.4): hcyl(Fl, M_TIRE, sg * 1.15, t, 0.8, 0.8, 0.6, 0.0, n=18)
    CS.add(M_YEL, [Fl.P(-1.3, 3.4, 0.05), Fl.P(1.3, 3.4, 0.05), Fl.P(1.3, 3.9, 1.1), Fl.P(-1.3, 3.9, 1.1)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    CS.add(M_YEL, [Fl.P(-1.3, 2.9, 0.05), Fl.P(1.3, 2.9, 0.05), Fl.P(1.3, 3.4, 0.05), Fl.P(-1.3, 3.4, 0.05)], [[0, 1, 2, 3], [3, 2, 1, 0]])


def tractor(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"])
    tractor_model(F, 0, 0, 0, M_TRAC[it.get("col", "green")], r)
    if r.random() < 0.6:                                  # a disc harrow or wagon behind it
        bx(F, M_RUST, 0, -4.6, 3.6, 1.6, 0.5, 0.65)
        for k in range(7): hcyl(F, M_STEEL, -1.6 + k * 0.53, -4.6, 0.45, 0.42, 0.04, 0.0, n=10)
    foot_add(F, 3, 7)


# ---------------------------------------------------------------- roadside buildings in detail
def gas_station(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"])
    # the small block building: painted block, parapet with a faded band, boarded windows, a door
    B_ = Fr(*F.xy(-6, -9), it["r"], F.z)
    bx(B_, _cm("paintblock", "concrete_block_wall", (0.95, 0.94, 0.9), 0.85, 0.0, 1.2), 0, 0, 11, 8, -0.2, 4.2)
    bx(B_, M_TRIMC["white"], 0, 0, 11.3, 8.3, 4.2, 4.9); bx(B_, _cm("fadedband", "", (0.55, 0.22, 0.18), 0.8), 0, 4.16, 11.32, 0.04, 4.35, 4.65)
    for u in (-3.6, -1.2, 3.2):
        panel(B_, M_PLY, u, 4.0, 2.0, 0.9, 2.7); bx(B_, M_TRIMC["white"], u, 4.03, 2.2, 0.08, 0.8, 0.9)
    x_, y_ = B_.xy(1.2, 4.02); part("hp_door_k", "#6a6a66", x_, y_, B_.z, B_.f[0], B_.f[1])
    # canopy on steel columns with a fascia and soffit lights, two pump islands with dead pumps
    for u in (-6, 6):
        for v in (2.5, 9.5): cyl(F, M_STEEL, u, v, 0.18, -0.1, 4.8, n=10)
    bx(F, M_WHITE, 0, 6, 16, 10, 4.8, 5.0); bx(F, M_WHITE, 0, 6, 16.4, 10.4, 5.0, 5.7)
    bx(F, _cm("fadedband2", "", (0.5, 0.25, 0.2), 0.8), 0, 6, 16.45, 10.45, 5.25, 5.45)
    for u in (-5, -1.7, 1.7, 5):
        for v in (3, 6, 9): bx(F, _cm("soffit", "", (0.95, 0.95, 0.92), 0.3), u, v, 1.2, 0.6, 4.75, 4.8)
    for u in (-3, 3):
        bx(F, M_CONC, u, 6, 1.4, 6.0, -0.1, 0.25)
        for v in (4.2, 7.8):
            bx(F, M_RUST2, u, v, 0.9, 0.55, 0.25, 1.9); panel(Fr(*F.xy(u, v), it["r"], F.z), M_DARK, 0, 0.28, 0.5, 1.2, 1.55)
            cyl(F, M_DARK, u + 0.46, v, 0.025, 0.6, 1.5, n=6)
        cyl(F, M_TRAC["red"], u, 2.8, 0.22, 0.25, 1.1, n=10)       # bollard
    # tall roadside sign: one pole, a blank weathered cabinet
    cyl(F, M_STEEL, 9, 12, 0.22, -0.2, 8.0, n=12); bx(F, _cm("signbox", "", (0.82, 0.82, 0.78), 0.6), 9, 12, 3.2, 0.5, 6.0, 8.6)
    bx(F, M_STEEL, 9, 12, 3.4, 0.6, 5.9, 6.0)
    ground(Polygon([F.xy(-15, -15), F.xy(15, -15), F.xy(15, 17), F.xy(-15, 17)]), _cm("oldasphalt", "asphalt_02", (0.75, 0.74, 0.7), 0.9, 0.0, 3.0), 0.05)
    foot_add(F, 17, 30)
    for k in range(r.randint(1, 4)): CS_TREES.append((*F.xy(r.uniform(-14, 14), r.uniform(-16, -12)), r.uniform(3, 7)))


def stand(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"])
    barn_body(Fr(*F.xy(0, -0.8), it["r"], F.z), 4.4, 2.4, 2.3, 0.9, M_OLDWOOD, M_TIN, M_TRIMC["white"], gambrel=False, r=r)
    bx(F, M_OLDWOOD, 0, 0.9, 4.6, 1.2, 0.85, 0.95)
    for u in (-2.1, 2.1):
        for v in (0.4, 1.4): bx(F, M_OLDWOOD, u, v, 0.08, 0.08, 0, 0.85)
    for k in range(7):                                    # crates heaped with produce
        cu = -1.8 + k * 0.6; bx(F, M_PLY, cu, 0.9, 0.5, 0.4, 0.95, 1.15)
        for j in range(5): cyl(F, r.choice(M_PRODUCE), cu + r.uniform(-0.17, 0.17), 0.9 + r.uniform(-0.12, 0.12), 0.07, 1.1, 1.2, n=6, top=("dome", 0.06))
    for k in range(r.randint(3, 8)): cyl(F, _cm("pumpkin", "", (0.85, 0.38, 0.04), 0.7), r.uniform(-3, 3), r.uniform(2, 3.5), r.uniform(0.18, 0.3), -0.05, 0.2, n=10, top=("dome", 0.2))
    _sign(F, "FRESH PRODUCE", 0, 1.5, 3.0, 2.6, "#ffffff", "#2c6b2f", both=True)
    for u in (-1.4, 1.4): bx(F, M_OLDWOOD, u, 1.4, 0.08, 0.08, 0, 2.6)


def billboard(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"] + math.pi / 2)
    for u in (-3.6, 3.6):
        bx(F, M_STEEL, u, 0, 0.36, 0.25, -0.3, 6.0); bx(F, M_STEEL, u, 0, 0.08, 0.6, -0.3, 6.0)     # I-beam posts
        CS.add(M_STEEL, [F.P(u - 0.05, 0, 0.4), F.P(u + 0.05, 0, 0.4), F.P(u + 0.05, -1.6, 0.0), F.P(u - 0.05, -1.6, 0.0)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    for z in (1.5, 3.2, 4.9): bx(F, M_STEEL, 0, 0, 7.4, 0.12, z, z + 0.15)
    bx(F, M_STEEL, 0, 0.75, 14.8, 1.1, 5.85, 5.95)                                       # catwalk with a rail
    for k in range(9): bx(F, M_STEEL, -7.2 + k * 1.8, 1.28, 0.05, 0.05, 5.95, 6.95)
    bx(F, M_STEEL, 0, 1.28, 14.6, 0.05, 6.9, 6.95)
    bx(F, M_RUST2, 0, -0.1, 14.9, 0.12, 6.0, 10.4); bx(F, M_STEEL, 0, -0.03, 15.0, 0.18, 10.4, 10.55)
    for k in range(3):                                    # flood lights on arms
        u = -5 + k * 5; bx(F, M_STEEL, u, 1.6, 0.06, 1.2, 6.0, 6.06); bx(F, M_DARK, u, 2.2, 0.45, 0.3, 6.06, 6.35)
    if r.random() < 0.18: return
    t, s_, fg, bg = ADS[it.get("ad", 0) % len(ADS)]
    _sign(F, t, 0, 0.02, 14.6, 6.05, fg, bg, sub=s_, weathered=r.choice([0.0, 0.0, 0.3, 0.6]), both=True)


def elevator(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"]); h = r.uniform(28, 36)
    n = r.choice([4, 6, 8]); half = n // 2
    for k in range(n):
        a_ = -9 + (k % half) * 8.4; b_ = -8 + (k // half) * 8.4
        cyl(F, M_CONC, a_, b_, 4.1, -0.3, h, n=28)
        if k % half == 0:
            for j in range(int(h / 0.4)): bx(F, M_STEEL, a_ - 4.2, b_, 0.05, 0.5, 0.6 + j * 0.4, 0.64 + j * 0.4)
    a_end = -9 + half * 8.4
    bx(F, M_CONC, -9 + (half - 1) * 4.2, -3.8, half * 8.4, 2.6, h, h + 3.2)                  # gallery over the silos
    for k in range(half * 3): panel(Fr(*F.xy(-12 + k * 2.8, -2.5), F_rot(F), F.z), M_DARK, 0, 0, 0.9, h + 1.4, h + 2.4)
    bx(F, M_CONC, a_end, -3.8, 8, 10, -0.3, h + 10); bx(F, M_TIN, a_end, -3.8, 8.4, 10.4, h + 10, h + 11.5)   # headhouse
    for z in range(4, int(h + 9), 6):
        x_, y_ = F.xy(a_end + 4.02, -3.8); part("hp_attic", "#8a8a86", x_, y_, F.z + z, F.s[0], F.s[1])
    for k in range(3):
        bc = (a_end + 16, -18 + k * 16)
        grain_bin(Fr(*F.xy(*bc), 0, F.z), 0, 0, r, rad=7.5, h=13)
        p0 = F.P(a_end + 4, -3.8, h + 8); p1 = F.P(bc[0], bc[1], 13 + 4.6)        # spout pipes from the headhouse
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(dx, dy); px, py = -dy / L * 0.18, dx / L * 0.18
        CS.add(M_STEEL, [(p0[0] - px, p0[1] - py, p0[2]), (p0[0] + px, p0[1] + py, p0[2]), (p1[0] + px, p1[1] + py, p1[2]), (p1[0] - px, p1[1] - py, p1[2])], [[0, 1, 2, 3], [3, 2, 1, 0]])
    dshed = Fr(*F.xy(a_end + 2, 12), F_rot(F), F.z)                 # truck dump shed with its drive-through
    barn_body(dshed, 7, 12, 5.5, 1.2, M_RIBWALL["grey"], M_TIN, M_TRIMC["charcoal"], gambrel=False, boards=False, ribs=True, r=r)
    panel(dshed, M_INSIDE, 0, 6.0, 4.8, 0.55, 5.0)
    ground(Polygon([F.xy(-22, -30), F.xy(44, -30), F.xy(44, 26), F.xy(-22, 26)]), M_GRAVEL)
    if globals().get("CAMPUS_PROPS") is not None:
        for k in range(r.randint(1, 3)): CAMPUS_PROPS.append(("fleet", *F.xy(-16 + k * 5, 20), F_rot(F)))
    CS_FOOT.append(Polygon([F.xy(-22, -30), F.xy(44, -30), F.xy(44, 26), F.xy(-22, 26)]))


def hulk(F, a, b, z, rot, r):
    car_hulk(F, a, b, z, rot, r)


# ---------------------------------------------------------------- ponds, landfills, gravel pits, turbines, bales in detail
M_MUD = _cm("mud", "brown_mud_02", (0.6, 0.5, 0.4), 0.6, 0.0, 2.0)
M_REED = _cm("reed", "", (0.32, 0.36, 0.14), 0.8)
M_REEDHEAD = _cm("reedhead", "", (0.25, 0.14, 0.06), 0.8)
M_ROCK = _cm("rock", "rocks_ground_02", (0.8, 0.78, 0.74), 0.9, 0.0, 2.0)
M_PITWALL = _cm("pitwall", "rocky_gravel", (0.9, 0.84, 0.74), 0.95, 0.0, 3.0)
M_SAND = _cm("sandpile", "gravel_stones", (1.0, 0.92, 0.78), 0.95, 0.0, 1.5)
M_STONE = _cm("stonepile", "gravel", (0.85, 0.85, 0.85), 0.95, 0.0, 1.2)
M_WRAP = _cm("balewrap", "", (0.92, 0.92, 0.9), 0.35)
def _straw():
    m = bpy.data.materials.new("cs_straw"); m.use_nodes = True; N, Lk = m.node_tree.nodes, m.node_tree.links; b_ = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); n1 = N.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 9.0; n1.inputs["Detail"].default_value = 12
    n1.inputs["Distortion"].default_value = 2.5; Lk.new(tc.outputs["Object"], n1.inputs["Vector"])
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].color = (0.36, 0.25, 0.09, 1); cr.color_ramp.elements[1].color = (0.72, 0.55, 0.22, 1)
    Lk.new(n1.outputs["Fac"], cr.inputs["Fac"]); Lk.new(cr.outputs["Color"], b_.inputs["Base Color"])
    n2 = N.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 60.0; n2.inputs["Detail"].default_value = 8; n2.inputs["Distortion"].default_value = 4
    Lk.new(tc.outputs["Object"], n2.inputs["Vector"]); bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.8
    Lk.new(n2.outputs["Fac"], bp.inputs["Height"]); Lk.new(bp.outputs["Normal"], b_.inputs["Normal"]); b_.inputs["Roughness"].default_value = 0.95
    return m


M_HAY = _straw()
M_GULLY = _cm("gully", "dirt", (0.7, 0.62, 0.5), 0.95, 0.0, 2.0)


def _see_through(name, rgb, alpha):
    m = bpy.data.materials.new("cs_" + name); m.use_nodes = True; b_ = m.node_tree.nodes["Principled BSDF"]
    b_.inputs["Base Color"].default_value = (*rgb, 1); b_.inputs["Alpha"].default_value = alpha; b_.inputs["Metallic"].default_value = 0.6
    b_.inputs["Roughness"].default_value = 0.5
    try: m.blend_method = "BLEND"
    except Exception: pass
    return m


M_CHAIN = _see_through("chainlink", (0.45, 0.47, 0.48), 0.28)
M_NET = _see_through("litternet", (0.06, 0.08, 0.06), 0.55)


def _reeds(F, a, b, n, r):
    for k in range(n):
        u, v = a + r.gauss(0, 1.2), b + r.gauss(0, 1.2); h = r.uniform(1.0, 2.0); t = r.uniform(0, 3.14)
        ca, sa = math.cos(t) * 0.04, math.sin(t) * 0.04; lx, ly = r.uniform(-0.15, 0.15), r.uniform(-0.15, 0.15)
        CS.add(M_REED, [F.P(u - ca, v - sa, -0.2), F.P(u + ca, v + sa, -0.2), F.P(u + lx, v + ly, h)], [[0, 1, 2], [2, 1, 0]])
        if r.random() < 0.35: cyl(F, M_REEDHEAD, u + lx * 0.9, v + ly * 0.9, 0.035, h * 0.82, h * 0.95, n=5)


def pond(it):
    r = random.Random(it["s"]); R = it["rad"]; F = Fr(it["x"], it["y"], it["r"])
    ph = [r.uniform(0, 6.28) for _ in range(3)]
    def rad(t): return R * (1 + 0.18 * math.sin(3 * t + ph[0]) + 0.1 * math.sin(5 * t + ph[1]) + 0.05 * math.sin(9 * t + ph[2]))
    N = 48; ang = [2 * math.pi * k / N for k in range(N)]
    shore = [F.xy(rad(t) * math.cos(t), rad(t) * 0.72 * math.sin(t)) for t in ang]
    if _ROAD_PP.intersects(Polygon(shore).buffer(R * 0.45 + 4)) or (_FOOT_PP and _FOOT_PP.intersects(Polygon(shore).buffer(R * 0.4))): return   # keep clear of roads and buildings
    zw = min(TZ(x, y) for x, y in shore) - 0.45
    # banks: rings sloping from the land down under the water (mud at the waterline, grass above)
    rings = [(1.35, 0.0, M_CAP), (1.12, None, M_MUD), (1.0, -0.05, M_MUD), (0.85, -0.9, M_MUD)]
    pts = []
    for s_, dz, m in rings:
        row = []
        for t in ang:
            x, y = F.xy(rad(t) * s_ * math.cos(t), rad(t) * s_ * 0.72 * math.sin(t))
            z = TZ(x, y) + 0.04 if dz == 0.0 else (zw + 0.15 if dz is None else zw + dz)
            row.append((x, y, z))
        pts.append((row, m))
    for (r0, m0), (r1, _) in zip(pts, pts[1:]):
        CS.add(m0, r0 + r1, [[i, (i + 1) % N, N + (i + 1) % N, N + i] for i in range(N)])
    pg = Polygon(shore).buffer(0)
    NOGRASS.append(Polygon([(p[0], p[1]) for p in pts[0][0]]).buffer(0).intersection(area))
    g = pg.buffer(R * 0.08).intersection(area)
    if not g.is_empty: drape("cs_pond", g, MAT_WATER, "ground", flat=zw)
    for k in range(r.randint(3, 8)):                       # cattail clumps at the edge
        t = r.uniform(0, 6.28); s_ = r.uniform(0.95, 1.08)
        _reeds(F, rad(t) * s_ * math.cos(t), rad(t) * s_ * 0.72 * math.sin(t), r.randint(15, 40), r)
    for k in range(r.randint(2, 6)):                       # rocks on the bank
        t = r.uniform(0, 6.28); u, v = rad(t) * 1.15 * math.cos(t), rad(t) * 1.15 * 0.72 * math.sin(t)
        cyl(F, M_ROCK, u, v, r.uniform(0.3, 0.8), TZ(*F.xy(u, v)) - F.z - 0.2, TZ(*F.xy(u, v)) - F.z + 0.1, n=7, top=("dome", r.uniform(0.2, 0.5)))
    if r.random() < 0.35:                                  # a small wooden dock
        t = r.uniform(0, 6.28); u0, v0 = rad(t) * 1.15 * math.cos(t), rad(t) * 1.15 * 0.72 * math.sin(t)
        D = Fr(*F.xy(u0, v0), math.atan2(-v0, -u0) + F_rot(F), zw)
        for k in range(10): bx(D, M_OLDWOOD, 0, 0.6 + k * 0.5, 1.6, 0.42, 0.42, 0.5)
        for sg in (-0.7, 0.7):
            for k in range(3): bx(D, M_FRAME, sg, 1.0 + k * 2, 0.15, 0.15, -1.2, 0.5)
        bx(D, M_FRAME, 0, 0.8, 1.7, 0.12, 0.3, 0.42); bx(D, M_FRAME, 0, 5.2, 1.7, 0.12, 0.3, 0.42)
    for k in range(r.randint(0, 3)): CS_TREES.append((*F.xy(R * 1.5 * math.cos(k * 2.1 + ph[0]), R * 1.1 * math.sin(k * 2.1 + ph[0])), r.uniform(8, 15)))


def bales(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"])
    wrapped = it.get("kind") == "round" and r.random() < 0.3
    for k in range(it.get("n", 10)):
        a_, b_ = r.uniform(-25, 25), (k % 5) * 18 - 36 + r.uniform(-2, 2)
        if it.get("kind") == "square":
            for lv in range(r.choice([1, 2, 3])):
                bx(F, M_HAY, a_, b_, 1.2, 2.4, lv * 0.9, lv * 0.9 + 0.88, rot=r.uniform(-0.1, 0.1))
                for tw in (-0.35, 0.35): bx(F, M_DARK, a_ + tw, b_, 0.02, 2.42, lv * 0.9 + 0.86, lv * 0.9 + 0.89, rot=0)
        else:
            t = r.uniform(0, 3.14)
            hcyl(F, M_WRAP if wrapped else M_HAY, a_, b_, 0.86, 0.86, 1.5, t, n=40)


def turbine(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"]); h = it.get("h", 85)
    cyl(F, M_WHITE, 0, 0, 2.2, -0.5, h, n=28, r1=1.35)
    for k in range(1, 4):                                 # flange rings between tower sections
        z = h * k / 4; rr = 2.2 - (2.2 - 1.35) * z / h
        cyl(F, M_WHITE, 0, 0, rr + 0.04, z - 0.08, z + 0.08, n=28)
    panel(F, M_STEEL, 0, 2.2, 1.0, 0.4, 2.6)                                       # door, steps, platform
    bx(F, M_STEEL, 0, 3.0, 1.6, 1.4, 0.0, 0.4); bx(F, M_STEEL, 0, 2.7, 1.6, 0.05, 0.4, 1.4)
    bx(F, M_CONC, 0, 0, 7, 7, -0.6, 0.05)
    bx(F, _cm("xfmr", "", (0.35, 0.42, 0.35), 0.5, 0.3), 5.5, 0, 1.6, 2.0, 0.0, 1.8)   # pad transformer
    # nacelle: rounded housing, spinner, three tapered blades with a twist
    N_ = Fr(F.x, F.y, it["r"], F.z + h)
    _extrude_profile(N_, M_WHITE, [(-8.0, 0.4), (2.6, 0.2), (3.2, 1.2), (3.0, 3.4), (-7.4, 3.6), (-8.2, 2.6)], 0, -1.6, 0, 1.75, math.pi / 2)
    cyl(Fr(*N_.xy(0, 3.4), 0, N_.z), M_DARK, 0, 0, 0.12, 3.6, 3.9, n=6)       # aviation light
    hub = (0, 4.4); hz = 1.9
    S = []
    for k in range(10):                                   # spinner cone toward the wind
        t = k / 9; rr = 1.5 * math.sqrt(max(0.0, 1 - t)); S.append((t * 2.6, rr))
    for (b0, r0), (b1, r1) in zip(S, S[1:]):
        n = 16
        V = [N_.P(r0 * math.cos(2 * math.pi * i / n), hub[1] + b0, hz + r0 * math.sin(2 * math.pi * i / n)) for i in range(n)] + \
            [N_.P(r1 * math.cos(2 * math.pi * i / n), hub[1] + b1, hz + r1 * math.sin(2 * math.pi * i / n)) for i in range(n)]
        CS.add(M_WHITE, V, [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)])
    ph = r.uniform(0, 2 * math.pi); L = 42.0
    for k in range(3):
        t = ph + 2 * math.pi * k / 3; ca, sa = math.cos(t), math.sin(t)
        sta = [(1.2, 0.9, 0.0), (4.0, 1.9, 0.25), (9.0, 2.6, 0.18), (20.0, 2.0, 0.1), (32.0, 1.3, 0.05), (L, 0.35, 0.0)]
        for (e0, c0, tw0), (e1, c1, tw1) in zip(sta, sta[1:]):
            def Pb(e, c, tw, side): return N_.P(ca * e - sa * c * 0.5 * side, hub[1] + 0.6 + tw * side, hz + sa * e + ca * c * 0.5 * side)
            V = [Pb(e0, c0, tw0, -1), Pb(e1, c1, tw1, -1), Pb(e1, c1, tw1, 1), Pb(e0, c0, tw0, 1)]
            CS.add(M_WHITE, V, [[0, 1, 2, 3], [3, 2, 1, 0]])
    ground(Point(F.x, F.y).buffer(14), M_GRAVEL)
    CS_FOOT.append(Point(F.x, F.y).buffer(8))


def landfill(it):
    """terraced mound: grassed cap with benches and down-drains, gas wells with header pipes, a raw working face with
    heaped refuse, a compactor and a dozer, litter fences, haul road, scale house and truck scale, leachate tanks"""
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"]); W_, D_, H_ = it["w"], it["d"], it["h"]
    cell = 6.0; na, nb = int(W_ / cell), int(D_ / cell)
    def hgt(a, b):
        e = min(W_ / 2 - abs(a), D_ / 2 - abs(b))
        if e <= 0: return 0.0
        z = H_ * (0.5 - 0.5 * math.cos(math.pi * min(1.0, e / 80.0)))
        return z - 1.2 * (1 - abs(math.cos(math.pi * z / 6.0))) if z < H_ - 2 else z   # benches every 6 m
    def Z(a, b): return TZ(*F.xy(a, b)) - F.z + hgt(a, b)
    face = r.uniform(-0.25, 0.25)
    def raw(a, b): return b > D_ * (0.08 + face) and a > -W_ * 0.12
    for i in range(na):
        for j in range(nb):
            a0, b0 = -W_ / 2 + i * cell, -D_ / 2 + j * cell
            q = [(a0, b0), (a0 + cell, b0), (a0 + cell, b0 + cell), (a0, b0 + cell)]
            V = [F.P(a, b, Z(a, b) + 0.05) for a, b in q]
            rw = raw(a0 + cell / 2, b0 + cell / 2)
            m = M_DIRT if rw else (M_GULLY if (abs(a0 + cell / 2) < 3.5 and hgt(a0, b0) > 0.5) else M_CAP)   # a down-drain swale
            CS.add(m, V, [[0, 1, 2, 3]])
            if rw:                                        # heaped refuse: bags, boards, scraps
                for k in range(r.randint(6, 16)):
                    a, b = a0 + r.uniform(0, cell), b0 + r.uniform(0, cell); z = Z(a, b)
                    if r.random() < 0.55: cyl(F, r.choice(M_LITTER), a, b, r.uniform(0.25, 0.5), z - 0.1, z + 0.1, n=7, top=("dome", r.uniform(0.15, 0.4)))
                    else: bx(F, r.choice(M_LITTER + [M_PLY, M_RUST]), a, b, r.uniform(0.2, 1.4), r.uniform(0.2, 0.9), z, z + r.uniform(0.05, 0.4), rot=r.uniform(0, 3))
    NOGRASS.append(Polygon([F.xy(-W_ / 2, -D_ / 2), F.xy(W_ / 2, -D_ / 2), F.xy(W_ / 2, D_ / 2), F.xy(-W_ / 2, D_ / 2)]).intersection(area))
    # gas wells on the cap, joined by header pipes
    wells = []
    for a in range(int(-W_ / 2 + 40), int(W_ / 2 - 30), 45):
        for b in range(int(-D_ / 2 + 40), int(D_ / 2 - 30), 45):
            if raw(a, b): continue
            z = Z(a, b); cyl(F, M_WHITE, a, b, 0.15, z - 0.2, z + 1.3, n=8); bx(F, M_DARK, a, b, 0.5, 0.2, z + 1.0, z + 1.2)
            cyl(F, M_CONC, a, b, 0.6, z - 0.1, z + 0.15, n=10); wells.append((a, b, z))
    for (a0, b0, z0), (a1, b1, z1) in zip(wells, wells[1:]):
        if abs(a0 - a1) > 50 or abs(b0 - b1) > 50: continue
        p0, p1 = F.P(a0, b0, z0 + 0.3), F.P(a1, b1, z1 + 0.3); dx, dy = p1[0] - p0[0], p1[1] - p0[1]; L = math.hypot(dx, dy) or 1
        px, py = -dy / L * 0.12, dx / L * 0.12
        CS.add(M_WHITE, [(p0[0] - px, p0[1] - py, p0[2]), (p0[0] + px, p0[1] + py, p0[2]), (p1[0] + px, p1[1] + py, p1[2]), (p1[0] - px, p1[1] - py, p1[2])], [[0, 1, 2, 3], [3, 2, 1, 0]])
    # machines on the face, litter fences downwind
    a, b = W_ * 0.18, D_ * 0.32; dozer(F, a, b, r.uniform(0, 6.28), z=Z(a, b))
    a2, b2 = W_ * 0.28, D_ * 0.36; Fc = Fr(*F.xy(a2, b2), F_rot(F) + 1.0, F.z + Z(a2, b2))
    bx(Fc, M_YEL, 0, 0, 2.4, 4.0, 0.9, 2.6); bx(Fc, M_GLASS, 0, -0.6, 1.4, 1.3, 2.6, 3.7); bx(Fc, M_YEL, 0, -0.6, 1.7, 1.6, 3.7, 3.85)
    for t in (-1.9, 1.9): hcyl(Fc, M_STEEL, 0, t, 0.85, 0.85, 2.6, 0.0, n=14)   # compactor drums
    for k in range(6):
        a, b = -W_ / 2 + 60 + k * 12, D_ / 2 - 8; z = Z(a, b) if hgt(a, b) else TZ(*F.xy(a, b)) - F.z
        for sg in (-6, 6): bx(F, M_STEEL, a + sg, b, 0.12, 0.12, z, z + 5.0)
        CS.add(M_NET, [F.P(a - 6, b, z + 0.3), F.P(a + 6, b, z + 0.3), F.P(a + 6, b, z + 5.0), F.P(a - 6, b, z + 5.0)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    # haul road, scale house with truck scale, leachate tanks, trucks
    road = LineString([F.xy(-W_ / 2 - 60, -D_ / 2 - 30), F.xy(-W_ / 2 - 10, -D_ / 2 - 15), F.xy(0, -D_ / 2 + 10)]).buffer(5)
    ground(road, M_GRAVEL)
    S_ = Fr(*F.xy(-W_ / 2 - 45, -D_ / 2 - 38), F_rot(F), F.z)
    barn_body(S_, 4.5, 7, 3.0, 0.5, M_RIBWALL["tan"], M_TIN, M_TRIMC["charcoal"], gambrel=False, boards=False, ribs=True, r=r)
    x_, y_ = S_.xy(2.27, 1.5); part("hp_win2", "#4a4a46", x_, y_, S_.z + 1.3, S_.s[0], S_.s[1])
    bx(S_, M_CONC, 7, 0, 3.4, 18, -0.1, 0.25); bx(S_, M_STEEL, 7, 0, 3.0, 17.6, 0.25, 0.3)
    for k in range(2): cyl(F, M_STEEL, -W_ / 2 - 25 + k * 13, D_ / 2 + 12, 5.0, -0.2, 6.0, n=24, top=("cone", 0.8))
    for k in range(3): dump_truck(F, -W_ / 2 - 30 + k * 14, -D_ / 2 - 22, 0.3, r)
    peri = [(-W_ / 2 - 70, -D_ / 2 - 55), (W_ / 2 + 25, -D_ / 2 - 55), (W_ / 2 + 25, D_ / 2 + 30), (-W_ / 2 - 70, D_ / 2 + 30)]
    for (a0, b0), (a1, b1) in zip(peri, peri[1:] + peri[:1]):     # chain-link fence: posts, top rail, fabric
        n = int(math.hypot(a1 - a0, b1 - b0) / 3)
        for k in range(n):
            pa, pb = a0 + (a1 - a0) * k / n, b0 + (b1 - b0) * k / n; qa, qb = a0 + (a1 - a0) * (k + 1) / n, b0 + (b1 - b0) * (k + 1) / n
            za, zb = TZ(*F.xy(pa, pb)) - F.z, TZ(*F.xy(qa, qb)) - F.z
            bx(F, M_STEEL, pa, pb, 0.07, 0.07, za, za + 2.2)
            CS.add(M_CHAIN, [F.P(pa, pb, za), F.P(qa, qb, zb), F.P(qa, qb, zb + 2.1), F.P(pa, pb, za + 2.1)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    CS_FOOT.append(Polygon([F.xy(a, b) for a, b in peri]))


def gravelpit(it):
    """stepped pit: rocky bench faces, gravel benches, a haul ramp down to the floor, water in the bottom with a muddy
    edge, a screening plant feeding a trussed conveyor onto sand and stone stockpiles, a loader and trucks"""
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"]); W_, D_ = it["w"], it["d"]
    base = Polygon([F.xy(-W_ / 2, -D_ / 2), F.xy(W_ / 2, -D_ / 2), F.xy(W_ / 2, D_ / 2), F.xy(-W_ / 2, D_ / 2)]).buffer(20, join_style=1).buffer(-20)
    z0 = TZ(F.x, F.y)
    steps = [(0, 0.0), (14, -4.0), (28, -8.0), (42, -12.0)]
    R = [base.buffer(-ins) for ins, _ in steps]
    for k, (ins, dz) in enumerate(steps):
        if R[k].is_empty: break
        nxt = R[k + 1] if k + 1 < len(R) and not R[k + 1].is_empty else None
        terrace = R[k].difference(nxt) if nxt is not None else R[k].difference(R[k].buffer(-8))   # the floor keeps a hole for the water
        for p in polys(terrace.intersection(area)):
            for t in tris(p): CS.add(M_GRAVEL if k % 2 else M_DIRT2, [(x, y, z0 + dz + 0.05) for x, y in t], [[0, 1, 2]])
        if nxt is not None:
            for ring in polys(nxt):
                cs_ = list(ring.exterior.coords)
                for (ax_, ay_), (bx_, by_) in zip(cs_, cs_[1:]):
                    CS.add(M_PITWALL, [(ax_, ay_, z0 + dz + 0.05), (bx_, by_, z0 + dz + 0.05), (bx_, by_, z0 + steps[k + 1][1] + 0.05), (ax_, ay_, z0 + steps[k + 1][1] + 0.05)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    floor = R[-1]
    if not floor.is_empty:
        wat = floor.buffer(-8)
        if not wat.is_empty:
            for ring in polys(wat):                       # the muddy bank down to the water
                cs_ = list(ring.exterior.coords)
                for (ax_, ay_), (bx_, by_) in zip(cs_, cs_[1:]):
                    CS.add(M_MUD, [(ax_, ay_, z0 - 12.0 + 0.05), (bx_, by_, z0 - 12.0 + 0.05), (bx_, by_, z0 - 13.5), (ax_, ay_, z0 - 13.5)], [[0, 1, 2, 3], [3, 2, 1, 0]])
            drape("cs_pitwater", wat.intersection(area), MAT_WATER, "ground", flat=z0 - 12.4)
            for k in range(r.randint(2, 5)):
                c_ = wat.exterior.interpolate(r.uniform(0, wat.exterior.length)); _reeds(Fr(c_.x, c_.y, 0, z0 - 12.3), 0, 0, r.randint(10, 25), r)
    # haul ramp down the near end
    for k in range(3):
        a0 = -W_ / 2 + 4 + k * 14
        CS.add(M_GRAVEL, [F.P(a0, -6, 0.1 + steps[k][1] + z0 - F.z), F.P(a0, 6, 0.1 + steps[k][1] + z0 - F.z), F.P(a0 + 16, 6, 0.1 + steps[k + 1][1] + z0 - F.z), F.P(a0 + 16, -6, 0.1 + steps[k + 1][1] + z0 - F.z)], [[0, 1, 2, 3]])
    NOGRASS.append(base.intersection(area))
    # plant beside the pit: screening tower, trussed conveyor, stockpiles
    pa = -W_ / 2 - 30
    for k, m in enumerate([M_SAND, M_STONE, M_SAND, M_STONE]):
        cyl(F, m, pa - 6, -D_ / 2 + 18 + k * 22, r.uniform(8, 11), -0.2, 0.0, n=24, top=("cone", r.uniform(6, 8.5)))
    Sc = Fr(*F.xy(pa + 14, -D_ / 2 + 25), F_rot(F), F.z)
    for sa_ in (-1.8, 1.8):
        for sb_ in (-2.5, 2.5): bx(Sc, M_STEEL, sa_, sb_, 0.25, 0.25, 0, 7.0)
    bx(Sc, M_RUST, 0, 0, 4.2, 5.6, 7.0, 9.5); bx(Sc, M_STEEL, 0, 0, 4.6, 6.0, 9.5, 9.7)
    for k in range(3):
        CS.add(M_RUST, [Sc.P(-1.0 + k * 1.0 - 0.4, -2.8, 7.0), Sc.P(-1.0 + k * 1.0 + 0.4, -2.8, 7.0), Sc.P(-1.0 + k * 1.0 + 0.2, -4.5, 5.0), Sc.P(-1.0 + k * 1.0 - 0.2, -4.5, 5.0)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    def conveyor(p0, p1):
        dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]; L = math.hypot(dx, dy); ux, uy = dx / L, dy / L; px, py = -uy * 0.55, ux * 0.55
        for sg in (-1, 1):                                # side trusses: chords and diagonals
            for dz_ in (0.0, 0.9):
                CS.add(M_STEEL, [(p0[0] + px * sg, p0[1] + py * sg, p0[2] + dz_), (p1[0] + px * sg, p1[1] + py * sg, p1[2] + dz_), (p1[0] + px * sg, p1[1] + py * sg, p1[2] + dz_ + 0.08), (p0[0] + px * sg, p0[1] + py * sg, p0[2] + dz_ + 0.08)], [[0, 1, 2, 3], [3, 2, 1, 0]])
            n = int(L / 1.5)
            for k in range(n):
                t0, t1 = k / n, (k + 1) / n
                a_ = (p0[0] + dx * t0 + px * sg, p0[1] + dy * t0 + py * sg, p0[2] + dz * t0); b_ = (p0[0] + dx * t1 + px * sg, p0[1] + dy * t1 + py * sg, p0[2] + dz * t1 + 0.9)
                CS.add(M_STEEL, [a_, (a_[0], a_[1], a_[2] + 0.06), (b_[0], b_[1], b_[2] + 0.06), b_], [[0, 1, 2, 3], [3, 2, 1, 0]])
        CS.add(M_DARK, [(p0[0] - px * 0.8, p0[1] - py * 0.8, p0[2] + 0.95), (p0[0] + px * 0.8, p0[1] + py * 0.8, p0[2] + 0.95), (p1[0] + px * 0.8, p1[1] + py * 0.8, p1[2] + 0.95), (p1[0] - px * 0.8, p1[1] - py * 0.8, p1[2] + 0.95)], [[0, 1, 2, 3], [3, 2, 1, 0]])
        for t in (0.33, 0.66):                            # A-frame supports
            x_, y_, z_ = p0[0] + dx * t, p0[1] + dy * t, p0[2] + dz * t; zg = TZ(x_, y_)
            for sg in (-1, 1): CS.add(M_STEEL, [(x_ + px * sg * 2.2, y_ + py * sg * 2.2, zg), (x_ + px * sg * 2.2 + ux * 0.15, y_ + py * sg * 2.2 + uy * 0.15, zg), (x_ + ux * 0.15, y_ + uy * 0.15, z_), (x_, y_, z_)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    p_top = F.P(pa - 6, -D_ / 2 + 18, 9.0); p_low = Sc.P(0, -3.5, 4.0)
    conveyor(p_low, p_top)
    conveyor(F.P(-W_ / 2 + 50, 0, z0 - F.z - 11.0), Sc.P(0, 3.2, 9.6))
    loader(F, -W_ / 2 + 22, -D_ / 2 + 22, 0.8, z=-4.0 + z0 - F.z)
    dump_truck(F, pa + 30, -D_ / 2 - 12, 0.4, r)
    ground(Polygon([F.xy(-W_ / 2 - 48, -D_ / 2 - 5), F.xy(-W_ / 2 - 2, -D_ / 2 - 5), F.xy(-W_ / 2 - 2, D_ / 2), F.xy(-W_ / 2 - 48, D_ / 2)]), M_GRAVEL)
    CS_FOOT.append(base.buffer(5))
