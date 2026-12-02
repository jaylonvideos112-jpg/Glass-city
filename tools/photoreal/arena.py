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
            "tread": plain_mat("ar_tread", "concrete_pavement", (0.42, 0.42, 0.41), 0.7, 0.0, 1.5),
            "seat": plain_mat("ar_seat", "leather_white", tuple(min(1.0, c_ * 1.9) for c_ in _hexlin(seat)), 0.45, 0.0, 0.5, bump=0.35),
            "rail": plain_mat("ar_rail", "", (0.6, 0.62, 0.64), 0.3, 0.9, 1.0),
            "dark": plain_mat("ar_dark", "", (0.04, 0.04, 0.045), 0.6, 0.3, 1.0),
            "suite": plain_mat("ar_suite", "", (0.55, 0.5, 0.44), 0.8, 0.0, 1.0),
            "led": _led_mat(),
            "maple": _uv_mat("ar_maple", "laminate_floor", (1.02, 0.93, 0.8), 0.35, 0.45, coat=0.55),
            "paint": _uv_mat("ar_paint", "laminate_floor", (0.05, 0.14, 0.75), 0.4, 0.45, coat=0.55),
            "liner": plain_mat("ar_liner", "concrete_block_wall", (0.62, 0.62, 0.6), 0.85, 0.0, 2.0),
            "ceiling": plain_mat("ar_ceiling", "", (0.015, 0.015, 0.017), 0.8, 0.2, 1.0),
            "line": plain_mat("ar_line", "", (0.93, 0.93, 0.92), 0.35, 0.0, 1.0),
            "pad": plain_mat("ar_pad", "", (0.01, 0.04, 0.2), 0.7, 0.0, 1.0),
            "rim": plain_mat("ar_rim", "", (0.85, 0.28, 0.04), 0.35, 0.6, 1.0),
            "bglass": glass("ar_backboard", (0.75, 0.8, 0.82), 0.01),
            "std": plain_mat("ar_std", "", (0.03, 0.03, 0.035), 0.4, 0.7, 1.0),
            "chair": plain_mat("ar_chair", "leather_white", (0.03, 0.06, 0.18), 0.6, 0.0, 0.35, bump=0.6)}


def _uv_mat(name, tex, tint, rough_k, bump=0.6, coat=0.0):
    """textured material read through the mesh UVs (planks follow the court), roughness map scaled by rough_k"""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt_ = m.node_tree; b = nt_.nodes["Principled BSDF"]
    col, rs, nrm = surface(nt_, tex, tint, 1.0, 0.5, 0.0, uv=True, bump=bump)
    mul = nt_.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = rough_k
    nt_.links.new(rs, mul.inputs[0]); nt_.links.new(mul.outputs[0], b.inputs["Roughness"])
    nt_.links.new(col, b.inputs["Base Color"])
    if nrm: nt_.links.new(nrm, b.inputs["Normal"])
    if coat: b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = 0.05
    return m


def _img_emit(name, path, strength=1.2):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt_ = m.node_tree; b = nt_.nodes["Principled BSDF"]
    tx = nt_.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(path)
    nt_.links.new(tx.outputs["Color"], b.inputs["Base Color"]); nt_.links.new(tx.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = strength; b.inputs["Roughness"].default_value = 0.4
    return m


def _flat_poly_uv(m, geom, z, c, u, v, scale):
    for p in polys(geom):
        for t in tris(p):
            (ax, ay), (bx, by), (cx_, cy_) = t
            if (bx - ax) * (cy_ - ay) - (by - ay) * (cx_ - ax) < 0: t = [t[0], t[2], t[1]]
            UV = [(((x - c[0]) * u[0] + (y - c[1]) * u[1]) / scale, ((x - c[0]) * v[0] + (y - c[1]) * v[1]) / scale) for x, y in t]
            SP.add(m, [(x, y, z) for x, y in t], [[0, 1, 2]], [UV])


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
    if A.get("mode", "hockey") == "basketball":
        build_court(A, MA, c, u, v, G, W_)
        # basketball set-up: the retractable lower rows roll out over the rink, so the bowl starts at the court
        A2 = dict(A); A2["rows"] = A.get("rows", 20) + 4; A2["aisle"] = 1.2
        _seating(A2, MA, c, u, v, G, W_, _rrect(c, u, v, 38.0, 24.5, 3.0), inner, 38.0, 24.5)
    else:
        build_rink(A, MA, c, u, v, G, W_, rink, L, W, R)
        _seating(A, MA, c, u, v, G, W_, rink, inner, L, W)


def _line_geom(g, w=0.05):
    return g.buffer(w / 2, cap_style="flat") if g.geom_type in ("LineString", "MultiLineString", "LinearRing") else (g.exterior.buffer(w / 2) if hasattr(g, "exterior") else g.buffer(w / 2))


def _seat_back(m, x, y, s, f, z0, z1, hw=0.225, rake=0.09, bow=0.03, th=0.035):
    """molded seat back: leans back by rake at the top, bowed (curved) across its width, rounded top corners"""
    n = 7; V = []; F = []
    for k in range(n + 1):
        t = -1 + 2 * k / n; a = t * hw * (0.92 if k in (0, n) else 1.0); cb = bow * (1 - t * t)
        for zz, back in ((z0, 0.0), (z1 - (0.03 if k in (0, n) else 0.0), rake)):
            for d in (0.0, -th):
                V.append((x + s[0] * a + f[0] * (d - back + cb), y + s[1] * a + f[1] * (d - back + cb), zz))
    for k in range(n):
        o, q = k * 4, (k + 1) * 4
        F += [[o, q, q + 1, o + 1], [o + 2, o + 3, q + 3, q + 2], [o + 1, q + 1, q + 3, o + 3], [o, o + 2, q + 2, q]]
    F += [[0, 1, 3, 2], [n * 4, n * 4 + 2, n * 4 + 3, n * 4 + 1]]
    SP.add(m, V, F)


def _quad_uv(m, p, n, hw, z0, z1):
    """a picture quad centred on p facing outward normal n (reads the right way round from the front)"""
    r = (-n[1], n[0]); a = (p[0] - r[0] * hw, p[1] - r[1] * hw); b = (p[0] + r[0] * hw, p[1] + r[1] * hw)
    SP.add(m, [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)], [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]])


_BOARD = {}


def _board_images(A):
    """the video board and ribbon pictures: team logo, a pre-game score line, game-night messages (no sponsors:
    real or made-up brand names are the owner's to pick)"""
    if _BOARD: return _BOARD
    from PIL import Image as _I, ImageDraw as _D, ImageFont as _F
    out = os.path.join(WORK, "photoreal", "signs"); os.makedirs(out, exist_ok=True)
    fb = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    lp = os.path.join(REPO, "assets", "logos", A.get("logo", "glasscity_fishmen.png"))
    logo = _I.open(lp).convert("RGBA") if os.path.exists(lp) else None
    def board(w, h, path):
        im = _I.new("RGB", (w, h), (4, 10, 30)); d = _D.Draw(im)
        for y in range(h): d.line([(0, y), (w, y)], fill=(4 + y * 14 // h, 12 + y * 30 // h, 40 + y * 60 // h))
        if logo:
            L_ = logo.resize((int(h * 0.55), int(h * 0.55))); im.paste(L_, ((w - L_.width) // 2, int(h * 0.06)), L_)
        f1 = _F.truetype(fb, int(h * 0.11)); f2 = _F.truetype(fb, int(h * 0.16))
        d.rectangle([0, int(h * 0.66), w, h], fill=(2, 6, 18))
        d.text((w * 0.22, h * 0.7), "FISHMEN", font=f1, fill=(235, 240, 250), anchor="ma")
        d.text((w * 0.78, h * 0.7), "VISITORS", font=f1, fill=(235, 240, 250), anchor="ma")
        d.text((w * 0.22, h * 0.82), "0", font=f2, fill=(255, 200, 40), anchor="ma")
        d.text((w * 0.78, h * 0.82), "0", font=f2, fill=(255, 200, 40), anchor="ma")
        d.text((w * 0.5, h * 0.74), "1ST", font=f1, fill=(200, 210, 230), anchor="ma")
        d.text((w * 0.5, h * 0.86), "12:00", font=f1, fill=(255, 80, 60), anchor="ma")
        im.save(path); return path
    def ribbon(path):
        w, h = 1800, 200; im = _I.new("RGB", (w, h), (8, 30, 110)); d = _D.Draw(im); f = _F.truetype(fb, 96)
        d.text((40, h / 2), "LET'S GO FISH", font=f, fill=(240, 244, 255), anchor="lm")
        d.text((w - 40, h / 2), "GLASS CITY", font=f, fill=(190, 200, 215), anchor="rm")
        im.save(path); return path
    _BOARD["side"] = _img_emit("ar_board_side", board(1320, 800, os.path.join(out, "arena_board_side.png")), 1.6)
    _BOARD["end"] = _img_emit("ar_board_end", board(920, 800, os.path.join(out, "arena_board_end.png")), 1.6)
    _BOARD["ribbon"] = _img_emit("ar_ribbon", ribbon(os.path.join(out, "arena_ribbon.png")), 1.4)
    return _BOARD


def build_court(A, MA, c, u, v, G, W_):
    """basketball floor (the Fishmen's): maple hardwood with a royal-blue apron and keys, white lines (NBA sizes: 94 x 50 ft,
    16 ft lane, 23 ft 9 in arc, 22 ft corners), the team logo at centre court, stanchion baskets with glass backboards,
    the scorer's table and team chairs on one side, two rows of courtside chairs round the rest"""
    CL, CW = 28.65, 15.24; hl, hw = CL / 2, CW / 2
    P_ = lambda pts: _AP([W_(a, b) for a, b in pts])
    rect = lambda x0, y0, x1, y1: P_([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    floor = rect(-hl - 4.0, -hw - 4.0, hl + 4.0, hw + 4.0)
    _flat_poly_uv(MA["maple"], floor, G + 0.08, c, u, v, 2.4)
    apron = floor.difference(rect(-hl, -hw, hl, hw))
    _flat_poly_uv(MA["paint"], apron, G + 0.085, c, u, v, 2.4)
    lines = [rect(-hl, -hw, hl, hw).exterior, _AL([W_(0, -hw), W_(0, hw)]), _APt(*W_(0, 0)).buffer(1.83, quad_segs=24).exterior,
             _APt(*W_(0, 0)).buffer(0.61, quad_segs=16).exterior]
    for s_ in (-1, 1):
        bx = s_ * (hl - 1.575)                                   # basket centre 5 ft 3 in from the baseline
        key = rect(s_ * hl, -2.44, s_ * (hl - 5.79), 2.44)
        _flat_poly_uv(MA["paint"], key, G + 0.087, c, u, v, 2.4)
        lines.append(key.exterior)
        lines.append(_APt(*W_(s_ * (hl - 5.79), 0)).buffer(1.83, quad_segs=24).exterior.intersection(rect(s_ * (hl - 5.79), -3, s_ * (hl - 5.79 - 2), 3)))
        arc = _APt(*W_(bx, 0)).buffer(7.24, quad_segs=48).exterior.intersection(rect(s_ * (hl - 4.27), -6.71, -s_ * 2, 6.71))
        lines.append(arc)
        for t in (-1, 1): lines.append(_AL([W_(s_ * hl, t * 6.71), W_(s_ * (hl - 4.27), t * 6.71)]))
        lines.append(_APt(*W_(bx, 0)).buffer(1.22, quad_segs=24).exterior.intersection(rect(bx, -1.3, bx - s_ * 1.3, 1.3)))
        for k in (2.13, 3.05, 3.96, 4.88):                           # lane-space marks
            for t in (-1, 1): lines.append(_AL([W_(s_ * (hl - k), t * 2.44), W_(s_ * (hl - k), t * 2.6)]))
        # basket: stanchion base behind the baseline, padded arm, glass backboard, orange rim, white net
        sbx = s_ * (hl + 2.6)
        _box(MA["pad"], *W_(sbx, 0), u, v, 1.0, 0.75, G + 0.08, G + 1.1)
        _box(MA["pad"], *W_(sbx - s_ * 0.2, 0), u, v, 0.35, 0.3, G + 1.1, G + 3.6)
        _box(MA["pad"], *W_(s_ * (hl + 0.55), 0), u, v, 2.05, 0.18, G + 3.45, G + 3.75)
        _box(MA["dark"], *W_(s_ * (hl - 1.17), 0), u, v, 0.05, 0.12, G + 2.85, G + 3.7)
        _box(MA["bglass"], *W_(s_ * (hl - 1.22), 0), u, v, 0.02, 0.915, G + 2.9, G + 3.97)
        _box(MA["pad"], *W_(s_ * (hl - 1.22), 0), u, v, 0.05, 0.93, G + 2.84, G + 2.9)
        rim = [W_(bx + 0.23 * math.cos(2 * math.pi * k / 20), 0.23 * math.sin(2 * math.pi * k / 20)) for k in range(21)]
        for (ax_, ay_), (bx_, by_) in zip(rim, rim[1:]):
            mx, my = (ax_ + bx_) / 2, (ay_ + by_) / 2; dx, dy = bx_ - ax_, by_ - ay_; dl = math.hypot(dx, dy)
            _box(MA["rim"], mx, my, (dx / dl, dy / dl), (-dy / dl, dx / dl), dl / 2, 0.01, G + 3.04, G + 3.06)
        net = [W_(bx + r_ * math.cos(2 * math.pi * k / 12), r_ * math.sin(2 * math.pi * k / 12)) for r_ in (0.23, 0.15) for k in range(12)]
        V = [(x, y, G + 3.04) for x, y in net[:12]] + [(x, y, G + 2.6) for x, y in net[12:]]
        SP.add(MA["net"], V, [[k, (k + 1) % 12, 12 + (k + 1) % 12, 12 + k] for k in range(12)])
    for g in lines:
        if not g.is_empty: _flat_poly(MA["line"], _line_geom(g), G + 0.09)
    # centre-court logo
    lp = os.path.join(REPO, "assets", "logos", A.get("logo", "glasscity_fishmen.png"))
    if os.path.exists(lp):
        m = bpy.data.materials.new("ar_logo"); m.use_nodes = True; nt_ = m.node_tree
        tx = nt_.nodes.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(lp); b_ = nt_.nodes["Principled BSDF"]
        nt_.links.new(tx.outputs["Color"], b_.inputs["Base Color"]); nt_.links.new(tx.outputs["Alpha"], b_.inputs["Alpha"])
        b_.inputs["Roughness"].default_value = 0.3
        r_ = 2.3; Q = [W_(-r_, -r_), W_(r_, -r_), W_(r_, r_), W_(-r_, r_)]
        SP.add(m, [(x, y, G + 0.095) for x, y in Q], [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]])
    # scorer's table and team chairs on the -v side, courtside chairs round the rest
    _box(MA["dark"], *W_(0, -hw - 2.2), u, v, 5.0, 0.45, G + 0.08, G + 0.85)
    a_, b_ = W_(-5.0, -hw - 1.74), W_(5.0, -hw - 1.74)
    SP.add(MA["led"], [(b_[0], b_[1], G + 0.15), (a_[0], a_[1], G + 0.15), (a_[0], a_[1], G + 0.8), (b_[0], b_[1], G + 0.8)], [[0, 1, 2, 3]])
    def chair(x, y, face):
        """padded courtside chair: four chrome legs, a cushioned seat and back"""
        fx, fy = face; sx, sy = -fy, fx
        for a in (-0.2, 0.2):
            for b in (-0.18, 0.18): _cyl(MA["rail"], x + sx * a + fx * b, y + sy * a + fy * b, 0.012, G + 0.08, G + 0.45, 5)
        _box(MA["chair"], x, y, (sx, sy), (fx, fy), 0.24, 0.23, G + 0.45, G + 0.55)
        _box(MA["chair"], x - fx * 0.21, y - fy * 0.21, (sx, sy), (fx, fy), 0.24, 0.035, G + 0.55, G + 1.0)
    for s_ in (-1, 1):
        for k in range(14):                                       # team chairs
            x = s_ * (6.0 + k * 0.6); ch = W_(x, -hw - 3.2); chair(*ch, (v[0], v[1]))
    for row, off in ((0, 1.4), (1, 2.3)):
        for k in range(int(CL / 0.6)):
            x = -hl + 0.3 + k * 0.6; ch = W_(x, hw + off); chair(*ch, (-v[0], -v[1]))
        for s_ in (-1, 1):
            for k in range(-7, 8):
                if abs(k) < 2: continue                             # gap behind the stanchion
                ch = W_(s_ * (hl + 1.2 + row * 0.9), k * 0.6); chair(*ch, (-s_ * u[0], -s_ * u[1]))


def build_rink(A, MA, c, u, v, G, W_, rink, L, W, R):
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


def _seating(A, MA, c, u, v, G, W_, rink, inner, L, W):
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
        aisles = unary_union([_AL([W_(k_ * 6.5, -80), W_(k_ * 6.5, 80)]).buffer(0.55, cap_style="flat") for k_ in range(-8, 9)] +
                             [_AL([W_(-80, k_ * 6.5), W_(80, k_ * 6.5)]).buffer(0.55, cap_style="flat") for k_ in (-1, 0, 1)])
        sl = seat_line.difference(aisles) if not seat_line.is_empty else seat_line
        for ln in getattr(sl, "geoms", [sl]):
            if ln.geom_type != "LineString" or ln.length < 0.6: continue
            ns_ = int(ln.length / 0.51)
            for q_ in range(ns_):                                            # one seat every 0.51 m: back and pan, facing the floor
                p_ = ln.interpolate((q_ + 0.5) * ln.length / ns_)
                t_ = rink.exterior.interpolate(rink.exterior.project(p_))
                fx, fy = t_.x - p_.x, t_.y - p_.y; fl = math.hypot(fx, fy) or 1; fx, fy = fx / fl, fy / fl
                sx, sy = -fy, fx
                _seat_back(MA["seat"], p_.x - fx * 0.05, p_.y - fy * 0.05, (sx, sy), (fx, fy), zk + 0.22, zk + 0.8)            # back (raked, curved)
                _box(MA["seat"], p_.x + fx * 0.12, p_.y + fy * 0.12, (sx, sy), (fx, fy), 0.21, 0.03, zk + 0.3, zk + 0.72)       # pan, folded up (empty house)
                _box(MA["dark"], p_.x + fx * 0.06, p_.y + fy * 0.06, (sx, sy), (fx, fy), 0.2, 0.015, zk + 0.06, zk + 0.3)       # bracket / shadow under the seat
                _box(MA["std"], p_.x + sx * 0.25 + fx * 0.1, p_.y + sy * 0.25 + fy * 0.1, (sx, sy), (fx, fy), 0.018, 0.04, zk, zk + 0.58)    # standard
                _box(MA["std"], p_.x + sx * 0.25 + fx * 0.14, p_.y + sy * 0.25 + fy * 0.14, (sx, sy), (fx, fy), 0.025, 0.2, zk + 0.58, zk + 0.62)  # armrest
        z_prev = zk
    z_top = zk
    for k_ in range(-8, 9):                                   # handrails: one pipe rail per aisle, posts every few rows
        ln = _AL([W_(k_ * 6.5, -80), W_(k_ * 6.5, 80)])
        for sgn in (-1, 1):
            pts = []
            for kk in range(0, rows, 1):
                g_ = ln.intersection(rink.buffer(gap + kk * rd + rd * 0.5, quad_segs=10).exterior)
                for q in getattr(g_, "geoms", [g_]):
                    if q.geom_type == "Point" and inner.contains(q) and ((q.x - c[0]) * v[0] + (q.y - c[1]) * v[1]) * sgn > 0:
                        pts.append((q.x, q.y, G + 1.2 + (kk + 1) * rh))
            for (ax, ay, az), (bx, by, bz_) in zip(pts, pts[1:]):
                dx, dy = bx - ax, by - ay; dl = math.hypot(dx, dy)
                if dl < 0.3 or dl > 1.6: continue
                mx, my = (ax + bx) / 2, (ay + by) / 2
                SP.add(MA["rail"], [(ax, ay, az + 0.9), (bx, by, bz_ + 0.9), (bx, by, bz_ + 0.95), (ax, ay, az + 0.95)], [[0, 1, 2, 3]])
            for (ax, ay, az) in pts[::3]: _cyl(MA["rail"], ax, ay, 0.025, az, az + 0.95, 6)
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
    imgs = _board_images(A)
    for s_ in (-1, 1):
        _quad_uv(imgs["side"], W_(0, s_ * 2.63), (s_ * v[0], s_ * v[1]), 3.3, bz, bz + 4.0)
        _quad_uv(imgs["end"], W_(s_ * 3.63, 0), (s_ * u[0], s_ * u[1]), 2.3, bz, bz + 4.0)
    _box(MA["dark"], *W_(0, 0), u, v, 3.4, 2.4, bz - 1.0, bz - 0.3)                                      # under-ring
    for s_ in (-1, 1):                                                                                     # its LED band
        _quad_uv(imgs["ribbon"], W_(0, s_ * 2.42), (s_ * v[0], s_ * v[1]), 3.35, bz - 0.95, bz - 0.35)
        _quad_uv(imgs["ribbon"], W_(s_ * 3.42, 0), (s_ * u[0], s_ * u[1]), 2.35, bz - 0.95, bz - 0.35)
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
        ld = bpy.data.lights.new("arena_light_%d" % i, "AREA"); ld.energy = 2600; ld.size = 4.0; ld.color = (1.0, 0.97, 0.92)
        lo = bpy.data.objects.new("arena_light_%d" % i, ld); lo.location = (lx, ly, roof_z - 2.0); bpy.context.scene.collection.objects.link(lo)
    for s in (-1, 1):
        for t in (-1, 1):
            lx, ly = W_(s * (L / 2 + 6), t * (W / 2 + 8))
            ld = bpy.data.lights.new("arena_fill", "AREA"); ld.energy = 700; ld.size = 8.0
            lo = bpy.data.objects.new("arena_fill", ld); lo.location = (lx, ly, roof_z - 2.5); bpy.context.scene.collection.objects.link(lo)
    # LED ribbon board along the fascia below the suites
    rb = rink.buffer(gap + rows * rd + 0.15, quad_segs=10).exterior.intersection(inner)
    rib = _board_images(A)["ribbon"]
    for ln in getattr(rb, "geoms", [rb]):
        if ln.geom_type == "LineString" and ln.length > 2:
            P_ = list(ln.coords)[::-1]; acc = 0.0
            for (ax, ay), (bx, by) in zip(P_, P_[1:]):
                dl = math.hypot(bx - ax, by - ay)
                SP.add(rib, [(ax, ay, z_top + 2.0), (bx, by, z_top + 2.0), (bx, by, z_top + 2.9), (ax, ay, z_top + 2.9)], [[0, 1, 2, 3]],
                       [[(acc / 7.2, 0), ((acc + dl) / 7.2, 0), ((acc + dl) / 7.2, 1), (acc / 7.2, 1)]])
                acc += dl
    # inner liner wall (painted block) all round, and the black ceiling deck under the roofs
    for p in polys(inner): _wall_line(MA["liner"], list(p.exterior.coords), G - 0.1, G + A.get("liner_h", 18.8))
    for cl in A.get("ceiling", []):
        g = _AP(cl["poly"]).buffer(0)
        if cl.get("minus"): g = g.difference(_AP(cl["minus"]).buffer(0))
        _flat_poly(MA["ceiling"], g, G + cl["z"])
    print("arena bowl rows", rows, "top", round(z_top - G, 1))


for C_ in CAMPUSES:
    if C_.get("arena") and not area.buffer(60).disjoint(_APt(*C_["centre"])):
        build_arena(C_)
