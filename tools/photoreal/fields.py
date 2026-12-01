"""Sports-field kit for the hand-built campuses (owner, 2026-11-30: high schools built by hand). Executed by
build_downtown.py after campus.py; reads "fields" from each tools/photoreal/landmarks/*_campus.json.
Kinds:
  baseball / softball  {"home": [x, y], "dir": [dx, dy] (home -> 2nd base), "base_ft": 90 | 60, "mound_ft": 60.5 | 43,
                        "arc_ft": 95 | 60 (skinned-infield radius from the mound), "skinned": false | true (all-dirt
                        infield), "foul_ft": 320 | 200, "fence_ft": distance of a chain-link outfield fence or 0,
                        "dugouts": [[x, y, along_dx, along_dy]], "bleachers": [[x, y, along_dx, along_dy, rows]],
                        "tarps": [[x, y, r]] (blue covers on the mound / plate)}
  tennis               {"centre": [x, y], "dir": [dx, dy] (court length axis), "courts": n (side by side), "color"}
  practice             {"centre": [x, y], "dir": [dx, dy], "len": 100, "wid": 50, "goals": "football" | "soccer"}
  basketball           {"centre": [x, y], "dir": [dx, dy] (court length), "len": 28.65, "wid": 15.24, "key": "#rrggbb"}
Playgrounds ("playgrounds": [{"mulch": [[x, y], ...], "items": [{"kind": climber | slide | spring | swings, "at": [x, y],
"dir": [dx, dy], "seats": n}]}]) and picnic / game tables ("tables": [[x, y], ...]) come from the same campus JSONs.
Measured from the 0.12 m aerial (tools/photoreal/aerial_ref.py)."""
FT = 0.3048


def _f_mats():
    fence = plain_mat("fk_fence", "", (0.5, 0.52, 0.53), 0.5, 0.8, 1.0)
    fence.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.3        # chain link: see-through
    return {"dirt": plain_mat("fk_dirt", "brushed_concrete", (0.42, 0.24, 0.13), 0.95, 0.0, 3.0),
            "chalk": plain_mat("fk_chalk", "", (0.9, 0.9, 0.88), 0.8, 0.0, 1.0),
            "base": plain_mat("fk_base", "", (0.92, 0.92, 0.9), 0.6, 0.0, 1.0),
            "fence": fence,
            "post": plain_mat("fk_post", "", (0.45, 0.46, 0.47), 0.4, 0.9, 1.0),
            "block": plain_mat("fk_block", "concrete_wall_008", (0.75, 0.72, 0.66), 0.85, 0.0, 2.0),
            "roof": plain_mat("fk_roof", "", (0.12, 0.12, 0.13), 0.7, 0.3, 1.0),
            "alu": plain_mat("fk_alu", "", (0.62, 0.64, 0.66), 0.35, 0.85, 1.0),
            "tarp": plain_mat("fk_tarp", "", (0.08, 0.2, 0.55), 0.6, 0.0, 1.0),
            "court": plain_mat("fk_court", "", (0.06, 0.18, 0.3), 0.8, 0.0, 1.0),
            "courtout": plain_mat("fk_courtout", "", (0.1, 0.28, 0.14), 0.8, 0.0, 1.0)}


def _f_fence(MT, pts, h, post_every=3.0):
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        za, zb = TZ(ax, ay), TZ(bx, by)
        SP.add(MT["fence"], [(ax, ay, za + 0.05), (bx, by, zb + 0.05), (bx, by, zb + h), (ax, ay, za + h)], [[0, 1, 2, 3]])
        L = math.hypot(bx - ax, by - ay)
        for k in range(int(L / post_every) + 1):
            t = k * post_every / max(L, 1e-6); x, y = ax + (bx - ax) * t, ay + (by - ay) * t
            _cyl(MT["post"], x, y, 0.035, TZ(x, y), TZ(x, y) + h + 0.05, 6)


def _f_bleacher(MT, x, y, ax, ay, rows=3, length=8.0):
    n = math.hypot(ax, ay); ax, ay = ax / n, ay / n; bx, by = -ay, ax          # rows step back to the left of the along-axis
    z = TZ(x, y)
    for k in range(rows):
        cx, cy = x + bx * (k * 0.6), y + by * (k * 0.6)
        _box(MT["alu"], cx, cy, (ax, ay), (bx, by), length / 2, 0.14, z + 0.4 + k * 0.4, z + 0.45 + k * 0.4)
        _box(MT["alu"], cx + bx * 0.25, cy + by * 0.25, (ax, ay), (bx, by), length / 2, 0.12, z + 0.2 + k * 0.4, z + 0.23 + k * 0.4)
    for e in (-length / 2 + 0.2, 0, length / 2 - 0.2):
        for k in (0, rows - 1):
            px, py = x + ax * e + bx * (k * 0.6), y + ay * e + by * (k * 0.6)
            _box(MT["post"], px, py, (ax, ay), (bx, by), 0.03, 0.03, z, z + 0.45 + k * 0.4)


def _f_dugout(MT, x, y, ax, ay, length=10.0):
    n = math.hypot(ax, ay); ax, ay = ax / n, ay / n; bx, by = -ay, ax; z = TZ(x, y)
    _box(MT["block"], x - bx * 1.0, y - by * 1.0, (ax, ay), (bx, by), length / 2, 0.12, z - 0.3, z + 2.3)       # back wall
    for sg in (-1, 1): _box(MT["block"], x + ax * sg * length / 2, y + ay * sg * length / 2, (ax, ay), (bx, by), 0.12, 1.1, z - 0.3, z + 2.3)
    _box(MT["block"], x + bx * 0.9, y + by * 0.9, (ax, ay), (bx, by), length / 2, 0.1, z - 0.3, z + 0.9)          # front kick wall
    _box(MT["roof"], x, y, (ax, ay), (bx, by), length / 2 + 0.3, 1.4, z + 2.3, z + 2.45)
    _box(MT["alu"], x - bx * 0.6, y - by * 0.6, (ax, ay), (bx, by), length / 2 - 0.4, 0.15, z + 0.42, z + 0.47)  # bench
    _f_fence(MT, [(x + ax * (-length / 2) + bx * 1.0, y + ay * (-length / 2) + by * 1.0), (x + ax * (length / 2) + bx * 1.0, y + ay * (length / 2) + by * 1.0)], 2.3)


def build_diamond(MT, F):
    hx, hy = F["home"]; dx, dy = F["dir"]; n = math.hypot(dx, dy); dx, dy = dx / n, dy / n
    STADIUM_FOOT.append(Point(hx, hy).buffer(F.get("fence_ft", F.get("foul_ft", 300)) * FT * 0.85))
    px_, py_ = -dy, dx
    b = F.get("base_ft", 90) * FT; md = F.get("mound_ft", 60.5) * FT; arc = F.get("arc_ft", 95) * FT
    s2 = math.sqrt(0.5)
    W = lambda a, c: (hx + dx * a + px_ * c, hy + dy * a + py_ * c)          # a along home->2nd, c across (+ = 3rd base side)
    first, second, third = W(b * s2, -b * s2), W(b * math.sqrt(2), 0), W(b * s2, b * s2)
    mx, my = W(md, 0)
    # skinned dirt: arc round the mound between the foul lines, the base paths and the plate circle
    wedge = Polygon([W(0, 0), W(200 * s2, -200 * s2), W(400, 0), W(200 * s2, 200 * s2)])
    skin = Point(mx, my).buffer(arc, 64).intersection(wedge)
    if not F.get("skinned", False):
        grass_sq = Polygon([W(0, 0), first, second, third]).buffer(-0.9 * (1 if b > 20 else 0.6), join_style=2)
        skin = skin.difference(grass_sq).union(Point(mx, my).buffer(2.74, 32))
    skin = skin.union(Point(hx, hy).buffer(13 * FT if b > 20 else 10 * FT, 32))
    _flat(MT["dirt"], skin, 0.06); NOGRASS.append(skin.buffer(0.3))
    for a, c in ((first, None), (second, None), (third, None)):
        z = TZ(*a); _box(MT["base"], a[0], a[1], (dx, dy), (px_, py_), 0.19, 0.19, z + 0.05, z + 0.13)
    zh = TZ(hx, hy)
    SP.add(MT["base"], [(*W(0, 0), zh + 0.08), (*W(0.22, -0.22), zh + 0.08), (*W(0.43, -0.22), zh + 0.08), (*W(0.43, 0.22), zh + 0.08), (*W(0.22, 0.22), zh + 0.08)], [[0, 1, 2, 3, 4]])
    zm = TZ(mx, my); _box(MT["base"], *W(md, 0), (px_, py_), (dx, dy), 0.3, 0.08, zm + 0.12, zm + 0.2)      # pitcher's rubber
    if not F.get("skinned", False): _cyl(MT["dirt"], mx, my, 2.6, zm, zm + 0.12, 24)                          # mound
    foul = F.get("foul_ft", 320) * FT
    for sg in (-1, 1):
        a_ = W(0, 0); e_ = W(foul * s2, sg * foul * s2)
        _flat(MT["chalk"], LineString([a_, e_]).buffer(0.05, cap_style=2), 0.075)
        for bb in (-1, 1):                                                                                   # batter's boxes
            c0 = 0.75 * bb
            _flat(MT["chalk"], Polygon([W(-0.9, c0), W(0.9, c0), W(0.9, c0 + 0.0 + 0.9 * bb), W(-0.9, c0 + 0.9 * bb)]).exterior.buffer(0.035), 0.076)
    # backstop: chain link on a curve behind the plate
    br = F.get("backstop_ft", 50 if b > 20 else 25) * FT
    pts = [W(-br * math.cos(t), br * math.sin(t)) for t in np.linspace(-0.95, 0.95, 14)]
    _f_fence(MT, pts, F.get("backstop_h", 6.0), 2.5)
    if F.get("fence_ft"):
        fr = F["fence_ft"] * FT
        pts = [W(fr * math.cos(t), fr * math.sin(t)) for t in np.linspace(-math.pi / 4, math.pi / 4, 30)]
        _f_fence(MT, pts, 2.4, 3.0)
    for d_ in F.get("dugouts", []): _f_dugout(MT, *d_)
    for bl in F.get("bleachers", []): _f_bleacher(MT, bl[0], bl[1], bl[2], bl[3], bl[4] if len(bl) > 4 else 3)
    for tx, ty, tr in F.get("tarps", []):
        z = TZ(tx, ty); _cyl(MT["tarp"], tx, ty, tr, z + 0.02, z + 0.16 if tr < 4 else z + 0.1, 24)


def build_tennis(MT, F):
    cx, cy = F["centre"]; dx, dy = F["dir"]; n = math.hypot(dx, dy); dx, dy = dx / n, dy / n; px_, py_ = -dy, dx
    nC = F.get("courts", 1); L, Wd, gap = 23.77, 10.97, 3.7
    tot = nC * Wd + (nC - 1) * gap
    W = lambda a, c: (cx + dx * a + px_ * c, cy + dy * a + py_ * c)
    outer = Polygon([W(-L / 2 - 6.4, -tot / 2 - 3.7), W(L / 2 + 6.4, -tot / 2 - 3.7), W(L / 2 + 6.4, tot / 2 + 3.7), W(-L / 2 - 6.4, tot / 2 + 3.7)])
    _flat(MT["courtout"], outer, 0.06); NOGRASS.append(outer.buffer(0.5))
    for k in range(nC):
        c0 = -tot / 2 + Wd / 2 + k * (Wd + gap)
        court = Polygon([W(-L / 2, c0 - Wd / 2), W(L / 2, c0 - Wd / 2), W(L / 2, c0 + Wd / 2), W(-L / 2, c0 + Wd / 2)])
        _flat(MT["court"], court, 0.065)
        lines = [court.exterior, LineString([W(-L / 2, c0 - 4.115), W(L / 2, c0 - 4.115)]), LineString([W(-L / 2, c0 + 4.115), W(L / 2, c0 + 4.115)]),
                 LineString([W(-6.4, c0 - 4.115), W(-6.4, c0 + 4.115)]), LineString([W(6.4, c0 - 4.115), W(6.4, c0 + 4.115)]), LineString([W(-6.4, c0), W(6.4, c0)])]
        for ln_ in lines: _flat(MT["chalk"], ln_.buffer(0.025), 0.07)
        a0, a1 = W(0, c0 - Wd / 2 - 0.9), W(0, c0 + Wd / 2 + 0.9); z = TZ(*W(0, c0))
        SP.add(MT["fence"], [(*a0, z + 0.05), (*a1, z + 0.05), (*a1, z + 0.97), (*a0, z + 0.97)], [[0, 1, 2, 3]])
        for p_ in (a0, a1): _cyl(MT["post"], p_[0], p_[1], 0.04, z, z + 1.07, 8)
    oc = list(outer.exterior.coords); _f_fence(MT, oc, 3.0, 3.0)


def build_practice(MT, F):
    cx, cy = F["centre"]; dx, dy = F["dir"]; n = math.hypot(dx, dy); dx, dy = dx / n, dy / n; px_, py_ = -dy, dx
    L, Wd = F.get("len", 100.0), F.get("wid", 50.0)
    W = lambda a, c: (cx + dx * a + px_ * c, cy + dy * a + py_ * c)
    outer = Polygon([W(-L / 2 - 4, -Wd / 2 - 4), W(L / 2 + 4, -Wd / 2 - 4), W(L / 2 + 4, Wd / 2 + 4), W(-L / 2 - 4, Wd / 2 + 4)])
    STADIUM_FOOT.append(outer)                                           # no LiDAR trees on the pitch (many fields are newer than the survey)
    if F.get("surface") == "turf":
        _flat(MAT_TURF, outer, 0.04); NOGRASS.append(outer)
    for ln_ in (LineString([W(-L / 2, -Wd / 2), W(L / 2, -Wd / 2), W(L / 2, Wd / 2), W(-L / 2, Wd / 2), W(-L / 2, -Wd / 2)]),):
        _flat(MT["chalk"], ln_.buffer(0.05), 0.05)
    for sg in (-1, 1):
        gx, gy = W(sg * L / 2, 0); z = TZ(gx, gy)
        if F.get("goals") == "soccer":
            for e in (-3.66, 3.66):
                xx, yy = W(sg * L / 2, e); _cyl(MT["base"], xx, yy, 0.06, z, z + 2.44, 8)
            _box(MT["base"], gx, gy, (px_, py_), (dx, dy), 3.72, 0.06, z + 2.38, z + 2.5)
        else:
            _cyl(MT["base"], gx, gy, 0.1, z, z + 3.05, 8); _box(MT["base"], gx, gy, (px_, py_), (dx, dy), 2.82, 0.05, z + 3.0, z + 3.1)
            for e in (-2.82, 2.82):
                xx, yy = W(sg * L / 2, e); _cyl(MT["base"], xx, yy, 0.05, z + 3.05, z + 9.1, 8)


def _hexrgb(h):
    h = h.lstrip("#"); return tuple((int(h[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4))


def build_basketball(MT, F):
    """outdoor asphalt court: lines, painted keys, centre circle, two hoops on gooseneck poles with backboards and chain nets"""
    cx, cy = F["centre"]; dx, dy = F["dir"]; n = math.hypot(dx, dy); dx, dy = dx / n, dy / n; px_, py_ = -dy, dx
    L, Wd = F.get("len", 28.65), F.get("wid", 15.24)
    W = lambda a, c: (cx + dx * a + px_ * c, cy + dy * a + py_ * c)
    slab = Polygon([W(-L / 2 - 1.5, -Wd / 2 - 1.5), W(L / 2 + 1.5, -Wd / 2 - 1.5), W(L / 2 + 1.5, Wd / 2 + 1.5), W(-L / 2 - 1.5, Wd / 2 + 1.5)])
    _flat(MAT_ASPH, slab, 0.06); NOGRASS.append(slab.buffer(0.3)); STADIUM_FOOT.append(slab)
    keym = plain_mat("bk_key_%s" % F.get("key", "#2f5fa0").strip("#"), "", _hexrgb(F.get("key", "#2f5fa0")), 0.8, 0.0, 1.0)
    court = Polygon([W(-L / 2, -Wd / 2), W(L / 2, -Wd / 2), W(L / 2, Wd / 2), W(-L / 2, Wd / 2)])
    lines = [court.exterior, LineString([W(0, -Wd / 2), W(0, Wd / 2)]), Point(*W(0, 0)).buffer(1.8).exterior]
    for sg in (-1, 1):
        key = Polygon([W(sg * L / 2, -2.45), W(sg * (L / 2 - 5.8), -2.45), W(sg * (L / 2 - 5.8), 2.45), W(sg * L / 2, 2.45)])
        _flat(keym, key, 0.065); lines.append(key.exterior)
        lines.append(Point(*W(sg * (L / 2 - 5.8), 0)).buffer(1.8).exterior)
        arc = [W(sg * (L / 2 - 1.575) - sg * 6.75 * math.cos(a), 6.75 * math.sin(a)) for a in [(-math.pi / 2) + math.pi * k / 24 for k in range(25)]]
        arc = [(x, y) for x, y in arc]
        lines.append(LineString([W(sg * L / 2, -6.75)] + arc[1:-1] + [W(sg * L / 2, 6.75)]))
        # hoop: gooseneck pole behind the end line, backboard, orange rim, chain net
        bx_, by_ = W(sg * (L / 2 + 1.2), 0); z = TZ(bx_, by_)
        _cyl(MT["post"], bx_, by_, 0.09, z - 0.3, z + 3.5, 10)
        ex, ey = W(sg * (L / 2 - 0.3), 0)
        SP.add(MT["post"], [(bx_ - px_ * 0.05, by_ - py_ * 0.05, z + 3.4), (bx_ + px_ * 0.05, by_ + py_ * 0.05, z + 3.4),
                            (ex + px_ * 0.05, ey + py_ * 0.05, z + 3.55), (ex - px_ * 0.05, ey - py_ * 0.05, z + 3.55)], [[0, 1, 2, 3]])
        _box(MT["base"], ex, ey, (px_, py_), (dx, dy), 0.9, 0.03, z + 2.9, z + 3.95)
        _box(MT["post"], ex, ey, (px_, py_), (dx, dy), 0.92, 0.035, z + 2.88, z + 2.9)
        rx, ry = W(sg * (L / 2 - 1.575), 0)
        ring = [(rx + 0.23 * math.cos(2 * math.pi * k / 16), ry + 0.23 * math.sin(2 * math.pi * k / 16)) for k in range(17)]
        for (ax, ay), (cx2, cy2) in zip(ring, ring[1:]):
            sl_ = math.hypot(cx2 - ax, cy2 - ay) or 1; ux_, uy_ = (cx2 - ax) / sl_, (cy2 - ay) / sl_
            _box(MAT_RIM, (ax + cx2) / 2, (ay + cy2) / 2, (ux_, uy_), (-uy_, ux_), sl_ / 2, 0.012, z + 3.04, z + 3.06)
            SP.add(MT["post"], [(ax, ay, z + 3.04), (cx2, cy2, z + 3.04), ((cx2 - rx) * 0.6 + rx, (cy2 - ry) * 0.6 + ry, z + 2.6), ((ax - rx) * 0.6 + rx, (ay - ry) * 0.6 + ry, z + 2.6)], [[0, 1, 2, 3]])
    for ln_ in lines: _flat(MT["chalk"], ln_.buffer(0.025), 0.07)


def build_playground(MT, PG):
    mulch = Polygon(PG["mulch"]).buffer(0)
    _flat(MAT_MULCH, mulch, 0.05); NOGRASS.append(mulch.buffer(0.2)); STADIUM_FOOT.append(mulch)
    cs = list(mulch.exterior.coords)                      # black plastic edging
    for (ax, ay), (bx, by) in zip(cs, cs[1:]):
        za, zb = TZ(ax, ay), TZ(bx, by)
        SP.add(MT["roof"], [(ax, ay, za), (bx, by, zb), (bx, by, zb + 0.15), (ax, ay, za + 0.15)], [[0, 1, 2, 3]])
    for it in PG.get("items", []):
        x, y = it["at"]; dx, dy = it.get("dir", [1, 0]); n = math.hypot(dx, dy); dx, dy = dx / n, dy / n; px_, py_ = -dy, dx
        z = TZ(x, y) + 0.05
        Wp = lambda a, c: (x + dx * a + px_ * c, y + dy * a + py_ * c)
        k = it["kind"]
        if k == "climber":
            # two decks on green posts, a red roof over the tall deck, a yellow tube slide, a ladder, blue panels
            for (a0, c0, hdeck) in ((-1.3, 0.0, 1.5), (1.3, 0.0, 1.0)):
                for ea, ec in ((-0.75, -0.75), (0.75, -0.75), (0.75, 0.75), (-0.75, 0.75)):
                    qx, qy = Wp(a0 + ea, c0 + ec); _cyl(MAT_PLAYG, qx, qy, 0.06, z - 0.3, z + hdeck + 1.0 + (0.9 if hdeck > 1.2 else 0), 8)
                qx, qy = Wp(a0, c0); _box(MAT_PLAYM, qx, qy, (dx, dy), (px_, py_), 0.8, 0.8, z + hdeck - 0.05, z + hdeck)
                for sgp in (-1, 1):
                    rx_, ry_ = Wp(a0, c0 + sgp * 0.78); _box(MAT_PLAYB, rx_, ry_, (dx, dy), (px_, py_), 0.7, 0.03, z + hdeck + 0.1, z + hdeck + 0.85)
            qx, qy = Wp(-1.3, 0.0)
            V = [(*Wp(-2.15, -0.85), z + 2.85), (*Wp(-0.45, -0.85), z + 2.85), (*Wp(-0.45, 0.85), z + 2.85), (*Wp(-2.15, 0.85), z + 2.85), (qx, qy, z + 3.6)]
            SP.add(MAT_PLAYR, V, [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
            tube = [Wp(-2.1 - 0.6 * k_, 0.0) for k_ in range(6)]
            for k_ in range(5):
                (ax, ay), (bx, by) = tube[k_], tube[k_ + 1]
                za_, zb_ = z + 1.45 - 0.28 * k_, z + 1.45 - 0.28 * (k_ + 1)
                SP.add(MAT_PLAYY, [(ax - px_ * 0.32, ay - py_ * 0.32, za_), (bx - px_ * 0.32, by - py_ * 0.32, zb_), (bx + px_ * 0.32, by + py_ * 0.32, zb_), (ax + px_ * 0.32, ay + py_ * 0.32, za_)], [[0, 1, 2, 3]])
                for sgp in (-1, 1):
                    SP.add(MAT_PLAYY, [(ax + px_ * 0.32 * sgp, ay + py_ * 0.32 * sgp, za_), (bx + px_ * 0.32 * sgp, by + py_ * 0.32 * sgp, zb_),
                                       (bx + px_ * 0.32 * sgp, by + py_ * 0.32 * sgp, zb_ + 0.35), (ax + px_ * 0.32 * sgp, ay + py_ * 0.32 * sgp, za_ + 0.35)], [[0, 1, 2, 3]])
            for r_ in range(5):                                   # ladder rungs up to the low deck
                lx, ly = Wp(2.15, 0.0); _box(MAT_PLAYG, lx + dx * 0.15 * r_, ly + dy * 0.15 * r_, (px_, py_), (dx, dy), 0.35, 0.03, z + 0.2 * (r_ + 1), z + 0.2 * (r_ + 1) + 0.04)
        elif k == "slide":
            for ea in (-0.4, 0.4):
                qx, qy = Wp(0, ea); _cyl(MAT_PLAYG, qx, qy, 0.04, z, z + 1.3, 8)
            qx, qy = Wp(0, 0); _box(MAT_PLAYM, qx, qy, (dx, dy), (px_, py_), 0.4, 0.45, z + 1.2, z + 1.25)
            a0x, a0y = Wp(0.4, 0); a1x, a1y = Wp(2.6, 0)
            SP.add(MAT_PLAYY, [(a0x - px_ * 0.3, a0y - py_ * 0.3, z + 1.2), (a1x - px_ * 0.3, a1y - py_ * 0.3, z + 0.3), (a1x + px_ * 0.3, a1y + py_ * 0.3, z + 0.3), (a0x + px_ * 0.3, a0y + py_ * 0.3, z + 1.2)], [[0, 1, 2, 3]])
        elif k == "spring":
            _cyl(MAT_PLAYG, x, y, 0.07, z, z + 0.45, 8)
            _box(MAT_PLAYY, x, y, (dx, dy), (px_, py_), 0.4, 0.13, z + 0.45, z + 0.75)
            _box(MAT_PLAYY, x + dx * 0.35, y + dy * 0.35, (dx, dy), (px_, py_), 0.12, 0.1, z + 0.75, z + 1.05)
            _box(MAT_PLAYM, x + dx * 0.25, y + dy * 0.25, (px_, py_), (dx, dy), 0.18, 0.02, z + 0.9, z + 0.93)
        elif k == "swings":
            nS = it.get("seats", 4); half = 0.8 * nS / 2 + 0.6
            for sgp in (-1, 1):                                   # A-frame legs at each end
                for e in (-0.9, 0.9):
                    fx, fy = Wp(sgp * half, e); tx, ty = Wp(sgp * half, 0)
                    SP.add(MAT_PLAYG, [(fx - dx * 0.05, fy - dy * 0.05, z - 0.3), (fx + dx * 0.05, fy + dy * 0.05, z - 0.3), (tx + dx * 0.05, ty + dy * 0.05, z + 2.45), (tx - dx * 0.05, ty - dy * 0.05, z + 2.45)], [[0, 1, 2, 3]])
            tx0, ty0 = Wp(-half, 0); tx1, ty1 = Wp(half, 0)
            _box(MAT_PLAYG, (tx0 + tx1) / 2, (ty0 + ty1) / 2, (dx, dy), (px_, py_), half, 0.06, z + 2.4, z + 2.52)
            for i in range(nS):
                a = -half + 0.6 + 0.4 + 0.8 * i
                sx_, sy_ = Wp(a, 0)
                for e in (-0.22, 0.22):
                    cx2, cy2 = Wp(a + e, 0); SP.add(MT["post"], [(cx2, cy2, z + 2.4), (cx2 + px_ * 0.01, cy2 + py_ * 0.01, z + 2.4), (cx2 + px_ * 0.01, cy2 + py_ * 0.01, z + 0.5), (cx2, cy2, z + 0.5)], [[0, 1, 2, 3]])
                _box(MAT_PLAYM, sx_, sy_, (dx, dy), (px_, py_), 0.25, 0.1, z + 0.46, z + 0.5)


def build_table(MT, x, y):
    """round blue steel game table with three stools"""
    z = TZ(x, y)
    _cyl(MAT_PLAYB, x, y, 0.1, z, z + 0.72, 8); _cyl(MAT_PLAYB, x, y, 0.5, z + 0.72, z + 0.76, 16)
    for k in range(3):
        a = 2 * math.pi * k / 3
        sx, sy = x + 0.85 * math.cos(a), y + 0.85 * math.sin(a)
        _cyl(MAT_PLAYB, sx, sy, 0.06, z, z + 0.44, 8); _cyl(MAT_PLAYB, sx, sy, 0.2, z + 0.44, z + 0.47, 12)


MAT_MULCH = plain_mat("pg_mulch", "forest_leaves_02", (0.5, 0.33, 0.2), 0.95, 0.0, 1.2)
MAT_PLAYG = plain_mat("pg_green", "", (0.05, 0.25, 0.1), 0.45, 0.4, 1.0)
MAT_PLAYR = plain_mat("pg_red", "", (0.5, 0.04, 0.03), 0.5, 0.0, 1.0)
MAT_PLAYY = plain_mat("pg_yellow", "", (0.75, 0.55, 0.03), 0.45, 0.0, 1.0)
MAT_PLAYB = plain_mat("pg_blue", "", (0.04, 0.12, 0.45), 0.5, 0.2, 1.0)
MAT_PLAYM = plain_mat("pg_deck", "", (0.03, 0.03, 0.035), 0.6, 0.2, 1.0)
MAT_RIM = plain_mat("pg_rim", "", (0.6, 0.12, 0.02), 0.4, 0.6, 1.0)
_MT = None
for C_ in CAMPUSES:
    if not C_.get("fields"): continue
    for F_ in C_["fields"]:
        anchor = F_.get("home") or F_.get("centre")
        if not area.contains(Point(*anchor)): continue
        if _MT is None: _MT = _f_mats()
        {"baseball": build_diamond, "softball": build_diamond, "tennis": build_tennis, "practice": build_practice,
         "basketball": build_basketball}[F_["kind"]](_MT, F_)
        print("field", C_["key"], F_["kind"])
for C_ in CAMPUSES:                                        # playgrounds and tables
    PGS_ = [pg_ for pg_ in C_.get("playgrounds", []) if area.contains(Point(*pg_["mulch"][0]))]
    TBS_ = [t_ for t_ in C_.get("tables", []) if area.contains(Point(*t_))]
    if not PGS_ and not TBS_: continue
    if _MT is None: _MT = _f_mats()
    for pg_ in PGS_: build_playground(_MT, pg_)
    for t_ in TBS_: build_table(_MT, *t_)
    print("playgrounds", C_["key"], len(PGS_), "tables", len(TBS_))
