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
