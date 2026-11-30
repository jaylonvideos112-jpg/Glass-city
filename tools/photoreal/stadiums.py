"""Hand-measured stadiums for the photoreal map (owner, 2026-11-29: "Study the real arena and make it accurate").
Executed inside build_downtown.py's sports section. One JSON per stadium in tools/photoreal/landmarks/ holds what was
measured off full-density LiDAR (stands, press box, light poles, scoreboard, goal lines) and known facts (colours,
surface). Builds: turf field with standard high-school markings and yard numbers, a lane-counted track with its kerb,
aluminium bleachers row by row with risers, aisles and rails on their real footprints and heights, the press box,
light towers with lamp banks, a scoreboard in school colours, gooseneck goalposts, a chain-link fence."""
import glob as _glob
STADIUMS = {}
for _f in _glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "*_stadium.json")):
    _s = json.load(open(_f)); STADIUMS[_s["osm_stadium"]] = _s
SKIP_PITCH = {s["osm_pitch"] for s in STADIUMS.values()}


def _hexlin(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def _box(m, cx, cy, u, v, hu, hv, z0, z1):
    P = lambda a, b, z: (cx + u[0] * a + v[0] * b, cy + u[1] * a + v[1] * b, z)
    V = [P(-hu, -hv, z0), P(hu, -hv, z0), P(hu, hv, z0), P(-hu, hv, z0), P(-hu, -hv, z1), P(hu, -hv, z1), P(hu, hv, z1), P(-hu, hv, z1)]
    SP.add(m, V, [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7], [0, 3, 2, 1]])


def _cyl(m, x, y, r, z0, z1, n=10):
    V = [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n), z) for z in (z0, z1) for i in range(n)]
    SP.add(m, V, [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)] + [list(range(2 * n - 1, n - 1, -1))])


def _decal(img_path, name, P4):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt_ = m.node_tree
    tx = nt_.nodes.new("ShaderNodeTexImage"); tx.image = img(img_path); b_ = nt_.nodes["Principled BSDF"]
    nt_.links.new(tx.outputs["Color"], b_.inputs["Base Color"]); nt_.links.new(tx.outputs["Alpha"], b_.inputs["Alpha"])
    b_.inputs["Roughness"].default_value = 0.95
    SP.add(m, P4, [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]])


def build_stadium(S):
    cx, cy = S["field_centre"]; u = tuple(S["field_axis"]); v = (u[1], -u[0])          # u: along the field, v: across
    g = TZ(cx, cy)
    P = lambda a, b, z: (cx + u[0] * a + v[0] * b, cy + u[1] * a + v[1] * b, z)
    royal, gold = _hexlin(S["colors"]["royal"]), _hexlin(S["colors"]["gold"])
    M_ROY = plain_mat("st_royal", "", royal, 0.5, 0.2, 1.0); M_GOLD = plain_mat("st_gold", "", gold, 0.45, 0.3, 1.0)
    M_STEEL = plain_mat("st_steel", "", (0.45, 0.46, 0.47), 0.4, 0.9, 1.0); M_DARK = plain_mat("st_dark", "", (0.01, 0.01, 0.012), 0.6, 0.2, 1.0)
    M_LAMP = bpy.data.materials.new("st_lamp"); M_LAMP.use_nodes = True
    M_LAMP.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.9, 0.9, 0.86, 1)
    M_FENCE = plain_mat("st_fence", "", (0.5, 0.52, 0.53), 0.5, 0.8, 1.0)
    fb = M_FENCE.node_tree.nodes["Principled BSDF"]; ck = M_FENCE.node_tree.nodes.new("ShaderNodeTexChecker"); ck.inputs["Scale"].default_value = 60
    M_FENCE.node_tree.links.new(ck.outputs["Fac"], fb.inputs["Alpha"])
    # ---- field: turf, then lines (sidelines, end lines, goal lines, every 5 yd, 1 yd ticks, hash marks), numbers
    L, W = 54.86, 24.38                       # 120 yd x 53.3 yd incl. end zones
    turf = Polygon([P(-L - 3, -W - 4, 0)[:2], P(L + 3, -W - 4, 0)[:2], P(L + 3, W + 4, 0)[:2], P(-L - 3, W + 4, 0)[:2]])
    _flat(MAT_TURF, turf, 0.125); NOGRASS.append(turf)
    ln = lambda a0, b0, a1, b1, w: _flat(MAT_LINE, LineString([P(a0, b0, 0)[:2], P(a1, b1, 0)[:2]]).buffer(w / 2, cap_style="flat"), 0.135)
    for b0 in (-W, W): ln(-L, b0, L, b0, 0.1524)
    for a0 in (-L, L): ln(a0, -W, a0, W, 0.1524)
    for k in range(-10, 11):
        a0 = k * 4.572
        ln(a0, -W, a0, W, 0.1016 if k not in (-10, 10) else 0.2032)
    for k in range(-50, 51):
        a0 = k * 0.9144
        if k % 5 == 0: continue
        for b0 in (-W + 0.3, -W + 16.0 - 0.3, W - 16.0 + 0.3, W - 0.3):     # sideline ticks and HS hash marks (53'4" in)
            ln(a0, b0 - 0.3, a0, b0 + 0.3, 0.1016)
    # yard numbers (white, 6 ft tall, tops 9 yd in from the sidelines)
    from PIL import Image as _I, ImageDraw as _D, ImageFont as _F
    ND = os.path.join(WORK, "photoreal", "assets", "field_numbers"); os.makedirs(ND, exist_ok=True)
    try: fnt = _F.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 230)
    except Exception: fnt = _F.load_default()
    for yd in (10, 20, 30, 40, 50):
        f_ = os.path.join(ND, "n%d.png" % yd)
        if not os.path.exists(f_):
            im = _I.new("RGBA", (400, 256), (0, 0, 0, 0)); dr = _D.Draw(im)
            dr.text((200, 128), str(yd), font=fnt, fill=(240, 240, 236, 255), anchor="mm"); im.save(f_)
        for sgn in ((-1, 1) if yd != 50 else (1,)):
            a0 = sgn * (50 - yd) * 0.9144
            for side in (-1, 1):
                bc = side * (W - 8.23 - 0.9)            # number centre across the field
                hw, hh = 1.6, 0.91
                # numbers read from the sideline they sit beside: their "up" points toward the field centre
                Q = [P(a0 - hw * side, bc + hh * side, 0), P(a0 + hw * side, bc + hh * side, 0), P(a0 + hw * side, bc - hh * side, 0), P(a0 - hw * side, bc - hh * side, 0)]
                Q = [(x, y, TZ(x, y) + 0.136) for x, y, _ in Q]
                _decal(f_, "yard_%d" % yd, Q)
    # end-zone lettering (owner, 2026-11-29: "Northwood rangers only"): NORTHWOOD in one end zone, RANGERS in the other,
    # royal blue letters with a gold outline, read from midfield; nothing else painted on the field
    for a_c, word in zip((-(L - 4.572), L - 4.572), S.get("endzones", ["NORTHWOOD", "RANGERS"])):
        f_ = os.path.join(ND, "ez_%s.png" % word)
        if not os.path.exists(f_):
            im = _I.new("RGBA", (1600, 300), (0, 0, 0, 0)); dr = _D.Draw(im)
            try: fz = _F.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 230)
            except Exception: fz = _F.load_default()
            dr.text((800, 150), word, font=fz, fill=(31, 63, 158, 255), anchor="mm", stroke_width=14, stroke_fill=(242, 181, 28, 255))
            im.save(f_)
        hl_, hw_ = 20.0, 3.4                 # letters run across the field, 40 m wide, 6.8 m tall
        sg = 1 if a_c > 0 else -1             # read from midfield looking at that end line: letters' tops toward the end line
        Q = [P(a_c - sg * hw_, -sg * hl_, 0), P(a_c - sg * hw_, sg * hl_, 0), P(a_c + sg * hw_, sg * hl_, 0), P(a_c + sg * hw_, -sg * hl_, 0)]
        Q = [(x, y, TZ(x, y) + 0.137) for x, y, _ in Q]
        _decal(f_, "endzone_" + word, Q)
    # ---- goalposts: high-school gooseneck, 23'4" wide crossbar at 10 ft, uprights to 30 ft, gold
    for a_e in (-L, L):
        sg = 1 if a_e > 0 else -1
        bx, by, _ = P(a_e + sg * 1.8, 0, 0); zb = TZ(bx, by)
        _cyl(M_GOLD, bx, by, 0.11, zb, zb + 2.6)
        gx, gy, _ = P(a_e, 0, 0)
        _box(M_GOLD, (bx + gx) / 2, (by + gy) / 2, u, v, 0.9, 0.07, zb + 2.55, zb + 2.75)
        _cyl(M_GOLD, gx, gy, 0.07, zb + 2.6, zb + 3.05)
        _box(M_GOLD, gx, gy, v, u, 3.56, 0.06, zb + 3.0, zb + 3.12)
        for s_ in (-1, 1):
            ux_, uy_, _ = P(a_e, s_ * 3.56, 0); _cyl(M_GOLD, ux_, uy_, 0.05, zb + 3.05, zb + 9.14, 8)
        _box(M_ROY, bx, by, u, v, 0.25, 0.25, zb, zb + 1.9)          # padding on the base post
    # ---- track: lanes, kerb, white lane lines, around the field
    T = S["track"]; R0 = T["inner_radius"]; Sg = T["straight"] / 2; nl = T["lanes"]; lw = T["lane_w"]

    def oval(R):
        pts = [(Sg + R * math.cos(t), R * math.sin(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 40)]
        pts += [(-Sg + R * math.cos(t), R * math.sin(t)) for t in np.linspace(math.pi / 2, 3 * math.pi / 2, 40)]
        return Polygon([P(a, b, 0)[:2] for a, b in pts])
    tr = oval(R0 + nl * lw + 0.6).difference(oval(R0))
    _flat(MAT_TRACK, tr, 0.13); NOGRASS.append(oval(R0 + nl * lw + 0.6))
    infield = oval(R0).difference(turf)
    _flat(MAT_TURF, infield, 0.124)                       # the synthetic turf runs out to the track kerb
    for k in range(1, nl + 1): _flat(MAT_LINE, oval(R0 + k * lw).exterior.buffer(0.025), 0.136)
    _flat(M_STEEL, oval(R0).exterior.buffer(0.06), 0.18)                        # aluminium kerb
    # fence round the outside of the track (chain-link, 1.2 m)
    ring = oval(R0 + nl * lw + 2.0).exterior
    cs = list(ring.coords)
    for (ax, ay), (bx2, by2) in zip(cs, cs[1:]):
        za, zb2 = TZ(ax, ay), TZ(bx2, by2)
        SP.add(M_FENCE, [(ax, ay, za + 0.1), (bx2, by2, zb2 + 0.1), (bx2, by2, zb2 + 1.25), (ax, ay, za + 1.25)], [[0, 1, 2, 3]])
    for d in np.arange(0, ring.length, 3.0):
        q = ring.interpolate(d); _cyl(M_STEEL, q.x, q.y, 0.03, TZ(q.x, q.y), TZ(q.x, q.y) + 1.3, 6)
    # ---- grandstands: aluminium planks row by row from the measured front / back edges and heights
    def stands(st, label):
        rows = st["rows"]; xf, xb = st["front"], st["back"]; y0, y1 = st["y0"], st["y1"]
        zf, zbk = st["front_z"], st["back_z"]; dx = (xb - xf) / rows; dz = (zbk - zf) / max(rows - 1, 1)
        gz = TZ((xf + xb) / 2, (y0 + y1) / 2)
        ym = (y0 + y1) / 2; hl = (y1 - y0) / 2
        aisles = [y0 + (y1 - y0) * k / 5 for k in range(1, 5)]
        for r in range(rows):
            x = xf + dx * (r + 0.5); z = gz + zf + dz * r
            # seat plank and the foot plank in front of it
            for yy0, yy1 in zip([y0] + [a + 0.6 for a in aisles], [a - 0.6 for a in aisles] + [y1]):
                _box(M_STEEL, x, (yy0 + yy1) / 2, (1, 0), (0, 1), abs(dx) * 0.22, (yy1 - yy0) / 2, z + 0.4, z + 0.45)
            _box(M_STEEL, x - dx * 0.25, ym, (1, 0), (0, 1), abs(dx) * 0.26, hl, z - 0.03, z)       # tread
            _box(M_STEEL, x - dx * 0.5, ym, (1, 0), (0, 1), 0.015, hl, z - 0.3, z)                  # riser
            for a in aisles:                                                                          # aisle steps
                _box(M_STEEL, x, a, (1, 0), (0, 1), abs(dx) * 0.5, 0.55, z - dz * 0.5, z - dz * 0.5 + 0.02)
        # understructure: frames every 3.6 m
        for yy in np.arange(y0, y1 + 0.1, 3.6):
            for r in range(0, rows, 3):
                x = xf + dx * (r + 0.5); z = gz + zf + dz * r
                _cyl(M_STEEL, x, yy, 0.05, gz, z, 6)
        # front wall with a royal-blue facing, back and end rails
        _box(M_ROY, xf - dx * 0.05, ym, (1, 0), (0, 1), 0.06, hl, gz, gz + zf + 0.05)
        zt = gz + zbk
        _box(M_STEEL, xb + dx * 0.02, ym, (1, 0), (0, 1), 0.03, hl, zt, zt + 1.07)
        for yy in (y0, y1):
            SP.add(M_STEEL, [(xf, yy, gz + zf + 1.0), (xb, yy, zt + 1.07), (xb, yy, zt + 1.0), (xf, yy, gz + zf + 0.93)], [[0, 1, 2, 3]])
    stands(S["home_stands"], "home"); stands(S["visitor_stands"], "visitor")
    # ---- press box on top of the home stands (measured: 16 x 6 m, 5.8 -> 9.3 m), glass toward the field, school colours
    pb = S["press_box"]; gz = TZ((pb["x0"] + pb["x1"]) / 2, (pb["y0"] + pb["y1"]) / 2)
    pcx, pcy = (pb["x0"] + pb["x1"]) / 2, (pb["y0"] + pb["y1"]) / 2; phx, phy = (pb["x1"] - pb["x0"]) / 2, (pb["y1"] - pb["y0"]) / 2
    _box(M_ROY, pcx, pcy, (1, 0), (0, 1), phx, phy, gz + pb["z0"], gz + pb["z1"] - 0.35)
    _box(M_DARK, pcx + phx + 0.01, pcy, (1, 0), (0, 1), 0.02, phy - 0.4, gz + pb["z0"] + 1.0, gz + pb["z1"] - 0.75)   # window band
    _box(TRIM, pcx + 0.15, pcy, (1, 0), (0, 1), phx + 0.45, phy + 0.3, gz + pb["z1"] - 0.35, gz + pb["z1"])          # roof
    _box(M_GOLD, pcx + phx + 0.03, pcy, (1, 0), (0, 1), 0.02, phy, gz + pb["z1"] - 0.7, gz + pb["z1"] - 0.4)        # gold fascia band
    # ---- light towers: steel pole to the measured height, a crossarm head of lamps aimed at the field
    for x, y, h in S["light_poles"]:
        zg = TZ(x, y); _cyl(M_STEEL, x, y, 0.28, zg, zg + h - 1.5, 12)
        fx, fy = cx - x, cy - y; n = math.hypot(fx, fy); fx, fy = fx / n, fy / n
        tx, ty = -fy, fx
        for row, zz in enumerate((h - 1.2, h - 0.3)):
            _box(M_STEEL, x + fx * 0.3, y + fy * 0.3, (tx, ty), (fx, fy), 1.6, 0.06, zg + zz - 0.06, zg + zz + 0.06)
            for k in range(-3, 4):
                lx, ly = x + tx * k * 0.45 + fx * 0.45, y + ty * k * 0.45 + fy * 0.45
                _box(M_DARK, lx, ly, (tx, ty), (fx, fy), 0.2, 0.18, zg + zz, zg + zz + 0.5)
                _box(M_LAMP, lx + fx * 0.19, ly + fy * 0.19, (tx, ty), (fx, fy), 0.17, 0.005, zg + zz + 0.04, zg + zz + 0.46)
    # ---- scoreboard: two posts, royal cabinet with a gold band, black LED faces (HOME / GUESTS / clock)
    sb = S["scoreboard"]; zg = TZ(sb["x"], sb["y"]); fx_, fy_ = sb["faces"]
    tx, ty = -fy_, fx_
    for s_ in (-1, 1): _cyl(M_STEEL, sb["x"] + tx * s_ * sb["w"] * 0.3, sb["y"] + ty * s_ * sb["w"] * 0.3, 0.15, zg, zg + sb["top"] - sb["h"] + 0.2)
    _box(M_ROY, sb["x"], sb["y"], (tx, ty), (fx_, fy_), sb["w"] / 2, 0.35, zg + sb["top"] - sb["h"], zg + sb["top"])
    _box(M_GOLD, sb["x"], sb["y"], (tx, ty), (fx_, fy_), sb["w"] / 2 + 0.02, 0.36, zg + sb["top"] - 0.45, zg + sb["top"] - 0.2)
    SBD = os.path.join(WORK, "photoreal", "assets", "field_numbers", "scoreboard.png")
    if not os.path.exists(SBD):
        im = _I.new("RGBA", (730, 230), (8, 8, 10, 255)); dr = _D.Draw(im)
        try: f1 = _F.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34); f2 = _F.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf", 70)
        except Exception: f1 = f2 = _F.load_default()
        dr.text((130, 30), "HOME", font=f1, fill=(240, 240, 235, 255), anchor="mm"); dr.text((600, 30), "GUESTS", font=f1, fill=(240, 240, 235, 255), anchor="mm")
        dr.text((130, 100), "00", font=f2, fill=(255, 60, 40, 255), anchor="mm"); dr.text((600, 100), "00", font=f2, fill=(255, 60, 40, 255), anchor="mm")
        dr.text((365, 75), "12:00", font=f2, fill=(255, 190, 40, 255), anchor="mm")
        for k, t_ in enumerate(("DOWN 1", "TO GO 10", "QTR 1", "BALL ON 35")):
            dr.text((95 + k * 180, 185), t_, font=f1, fill=(255, 190, 40, 255), anchor="mm")
        im.save(SBD)
    zb0 = zg + sb["top"] - sb["h"] + 0.25; zb1 = zg + sb["top"] - 0.5; hw_ = sb["w"] / 2 - 0.25
    ox, oy = sb["x"] + fx_ * 0.36, sb["y"] + fy_ * 0.36
    _decal(SBD, "scoreboard_face", [(ox - tx * hw_, oy - ty * hw_, zb0), (ox + tx * hw_, oy + ty * hw_, zb0), (ox + tx * hw_, oy + ty * hw_, zb1), (ox - tx * hw_, oy - ty * hw_, zb1)])


DONE_STADIUMS = set()
for a_ in D["areas"]:
    if a_["id"] in STADIUMS and a_["id"] not in DONE_STADIUMS and area.contains(Point(*STADIUMS[a_["id"]]["field_centre"])):
        build_stadium(STADIUMS[a_["id"]]); DONE_STADIUMS.add(a_["id"])
