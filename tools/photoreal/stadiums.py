"""Hand-measured stadiums for the photoreal map (owner, 2026-11-29: "Study the real arena and make it accurate").
Executed inside build_downtown.py's sports section. One JSON per stadium in tools/photoreal/landmarks/ holds what was
measured off full-density LiDAR (stands, press box, light poles, scoreboard, goal lines) and known facts (colours,
surface). Optional keys: "football": false (track / practice field, no football paint), "surface": "grass",
visitor_stands, extra_stands (wings; "dir": "s"/"n" for end-zone stands, "z_ref": "field" for bowls), visitor_press_box (a second press box), press box "levels" (a press tower) and "z_ref", scoreboard. Builds: turf field with standard high-school markings and yard numbers, a lane-counted track with its kerb,
aluminium bleachers row by row with risers, aisles and rails on their real footprints and heights, the press box,
light towers with lamp banks, a scoreboard in school colours, gooseneck goalposts, a chain-link fence."""
import glob as _glob
STADIUMS = {}
for _f in _glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "*_stadium.json")):
    _s = json.load(open(_f)); STADIUMS[_s.get("osm_stadium") or os.path.basename(_f)] = _s
SKIP_PITCH = {p_ for s in STADIUMS.values() for p_ in ([s["osm_pitch"]] if isinstance(s.get("osm_pitch"), str) else s.get("osm_pitch", []))}


def _st_world(S):
    """centre of a stadium's field in plan metres (a "frame" stadium is written in field-local metres: x across, y along)"""
    if "frame" in S: return tuple(S["frame"]["origin"])
    return tuple(S["field_centre"])


class _XF:
    """geometry sink that turns field-local coordinates into plan metres (for stadiums written in a local frame)"""
    def __init__(self, base, o, ax):
        self.base, self.o = base, o; n = math.hypot(*ax); self.u = (ax[0] / n, ax[1] / n); self.r = (self.u[1], -self.u[0])
    def w(self, x, y): return (self.o[0] + x * self.r[0] + y * self.u[0], self.o[1] + x * self.r[1] + y * self.u[1])
    def add(self, m, V, F, UV=None):
        V2 = [(*self.w(v[0], v[1]), v[2]) for v in V]
        return self.base.add(m, V2, F, UV) if UV is not None else self.base.add(m, V2, F)
    def __getattr__(self, k): return getattr(self.base, k)


STADIUM_FOOT = []          # plan-metre outlines of the hand-built stadiums (no LiDAR trees on stands or track)


def _st_outline(S):
    T = S.get("track") or {}; R = T.get("inner_radius", 27) + T.get("lanes", 6) * T.get("lane_w", 1.22) + 3
    ya = T.get("straight", 100) / 2 + R
    cx_, cy_ = (0.0, 0.0) if "frame" in S else tuple(S["field_centre"])
    xs_ = [cx_ - R, cx_ + R] + [S[k][e] for k in ("home_stands", "visitor_stands") if S.get(k) for e in ("front", "back")] + ([S["press_box"]["x0"], S["press_box"]["x1"]] if S.get("press_box") else [])
    q = sbox(min(xs_) - 1, cy_ - ya, max(xs_) + 1, cy_ + ya)
    if "frame" in S:
        xf = _XF(None, S["frame"]["origin"], S["frame"]["axis"]); return Polygon([xf.w(x, y) for x, y in q.exterior.coords])
    return q


def build_stadium_any(S):
    global SP, TZ
    STADIUM_FOOT.append(_st_outline(S))
    if "frame" not in S: build_stadium(S); return
    xf = _XF(SP, S["frame"]["origin"], S["frame"]["axis"]); sp0, tz0, ng0 = SP, TZ, len(NOGRASS)
    SP = xf; TZ = lambda x, y: tz0(*xf.w(x, y))
    try: build_stadium(S)
    finally:
        SP, TZ = sp0, tz0
        from shapely import affinity as _aff
        a_ = math.degrees(math.atan2(xf.r[1], xf.r[0]))
        for i in range(ng0, len(NOGRASS)):
            NOGRASS[i] = _aff.translate(_aff.rotate(NOGRASS[i], a_, origin=(0, 0)), *xf.o)
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fieldhouse.py")).read())   # restrooms + concession stand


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
    # draped on the ground as an 8 x 8 grid (a single flat quad sinks into gently sloping turf and gets cut off)
    off = sum(p_[2] - TZ(p_[0], p_[1]) for p_ in P4) / 4.0 + 0.004
    n_ = 8; V_, F_, UV_ = [], [], []
    for j_ in range(n_ + 1):
        for i_ in range(n_ + 1):
            s_, t_ = i_ / n_, j_ / n_
            x_ = (1 - s_) * (1 - t_) * P4[0][0] + s_ * (1 - t_) * P4[1][0] + s_ * t_ * P4[2][0] + (1 - s_) * t_ * P4[3][0]
            y_ = (1 - s_) * (1 - t_) * P4[0][1] + s_ * (1 - t_) * P4[1][1] + s_ * t_ * P4[2][1] + (1 - s_) * t_ * P4[3][1]
            V_.append((x_, y_, TZ(x_, y_) + off))
    for j_ in range(n_):
        for i_ in range(n_):
            a_ = j_ * (n_ + 1) + i_; F_.append([a_, a_ + 1, a_ + n_ + 2, a_ + n_ + 1])
            UV_.append([(i_ / n_, j_ / n_), ((i_ + 1) / n_, j_ / n_), ((i_ + 1) / n_, (j_ + 1) / n_), (i_ / n_, (j_ + 1) / n_)])
    SP.add(m, V_, F_, UV_)


def build_stadium(S):
    cx, cy = S["field_centre"]; u = tuple(S["field_axis"]); v = (u[1], -u[0])          # u: along the field, v: across
    g = TZ(cx, cy)
    P = lambda a, b, z: (cx + u[0] * a + v[0] * b, cy + u[1] * a + v[1] * b, z)
    royal, gold = _hexlin(S["colors"]["royal"]), _hexlin(S["colors"]["gold"])
    M_ROY = plain_mat("st_royal", "", royal, 0.5, 0.2, 1.0); M_GOLD = plain_mat("st_gold", "", gold, 0.3, 0.85, 1.0)   # accent: silver in game
    _rgb = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5)) + (255,)
    C_ACC, C_DARK = _rgb(S["colors"]["gold"]), _rgb(S["colors"]["navy"])
    pb_ = S["press_box"]
    M_PBW = plain_mat("st_pbwall", "", _hexlin(pb_.get("walls", "#d9dad6")), 0.6, 0.0, 1.0)
    M_PBR = plain_mat("st_pbroof", "grey_roof_01", tuple(min(1, v * 2.4) for v in _hexlin(pb_.get("roof", "#5c5d60"))), 0.9, 0.0, 2.0)
    M_STEEL = plain_mat("st_steel", "", (0.45, 0.46, 0.47), 0.4, 0.9, 1.0); M_DARK = plain_mat("st_dark", "", (0.01, 0.01, 0.012), 0.6, 0.2, 1.0)
    M_LAMP = bpy.data.materials.new("st_lamp"); M_LAMP.use_nodes = True
    M_LAMP.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.9, 0.9, 0.86, 1)
    M_LINEW = plain_mat("st_white", "", (0.85, 0.85, 0.83), 0.5, 0.0, 1.0)
    M_FENCE = plain_mat("st_fence", "", (0.5, 0.52, 0.53), 0.5, 0.8, 1.0)
    fb = M_FENCE.node_tree.nodes["Principled BSDF"]; ck = M_FENCE.node_tree.nodes.new("ShaderNodeTexChecker"); ck.inputs["Scale"].default_value = 60
    M_FENCE.node_tree.links.new(ck.outputs["Fac"], fb.inputs["Alpha"])
    # ---- field: turf, then lines (sidelines, end lines, goal lines, every 5 yd, 1 yd ticks, hash marks), numbers
    L, W = 54.86, 24.38                       # 120 yd x 53.3 yd incl. end zones
    turf = Polygon([P(-L - 3, -W - 4, 0)[:2], P(L + 3, -W - 4, 0)[:2], P(L + 3, W + 4, 0)[:2], P(-L - 3, W + 4, 0)[:2]])
    M_FIELD = MAT_TURF if S.get("surface", "turf") == "turf" else MAT_GRASS   # "surface": "grass" for a natural-grass field
    _flat(M_FIELD, turf, 0.125); NOGRASS.append(turf)
    if S.get("turf_border"):                 # coloured border round the playing field (team areas, behind the end lines)
        bw = S["turf_border"]["width"]; M_BRD = plain_mat("st_border", "", _hexlin(S["turf_border"]["color"]), 0.95, 0.0, 1.0)
        outer = Polygon([P(-L - bw, -W - bw, 0)[:2], P(L + bw, -W - bw, 0)[:2], P(L + bw, W + bw, 0)[:2], P(-L - bw, W + bw, 0)[:2]])
        inner = Polygon([P(-L, -W, 0)[:2], P(L, -W, 0)[:2], P(L, W, 0)[:2], P(-L, W, 0)[:2]])
        _flat(M_BRD, outer.difference(inner), 0.14)
    if S.get("endzone_fill") and S.get("football", True):
        M_EZ = plain_mat("st_endzone", "", _hexlin(S["endzone_fill"]), 0.95, 0.0, 1.0)
        for sg_ in (-1, 1):
            ez = Polygon([P(sg_ * (L - 9.144), -W, 0)[:2], P(sg_ * L, -W, 0)[:2], P(sg_ * L, W, 0)[:2], P(sg_ * (L - 9.144), W, 0)[:2]])
            _flat(M_EZ, ez, 0.141)
    if S.get("soccer_lines"):                # soccer markings in gold: centre circle, penalty areas, goal areas
        M_SOC = plain_mat("st_soccer", "", _hexlin(S["soccer_lines"]), 0.8, 0.0, 1.0)
        c0 = Point(*P(0, 0, 0)[:2])
        _flat(M_SOC, c0.buffer(9.15, 48).exterior.buffer(0.05), 0.143)
        for sg_ in (-1, 1):
            for depth, half in ((16.5, 20.15), (5.5, 9.16)):
                a0 = sg_ * (L - 9.144); a1 = a0 - sg_ * depth
                for seg in (((a0, -half), (a1, -half)), ((a1, -half), (a1, half)), ((a1, half), (a0, half))):
                    _flat(M_SOC, LineString([P(seg[0][0], seg[0][1], 0)[:2], P(seg[1][0], seg[1][1], 0)[:2]]).buffer(0.05), 0.143)
    if S.get("football", True):              # football paint, numbers, end-zone words, logo, goalposts ("football": false for a track / practice field)
        ln = lambda a0, b0, a1, b1, w: _flat(MAT_LINE, LineString([P(a0, b0, 0)[:2], P(a1, b1, 0)[:2]]).buffer(w / 2, cap_style="flat"), 0.145)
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
                    Q = [(x, y, TZ(x, y) + 0.146) for x, y, _ in Q]
                    _decal(f_, "yard_%d" % yd, Q)
        # end-zone lettering: town in the north end zone, team in the south (in game: GATESBORO / GEMINIS, owner 2026-11-30),
        # white slab-serif letters on navy end zones (as in the 2026 aerial photo), read from midfield; nothing else painted on the field
        for a_c, word in zip((-(L - 4.572), L - 4.572), S.get("endzones", ["NORTHWOOD", "RANGERS"])):
            if not word: continue                 # no in-game word for that end zone yet
            f_ = os.path.join(ND, "ez_%s_%s.png" % (word, S["colors"]["navy"][1:]))
            if not os.path.exists(f_):
                im = _I.new("RGBA", (1600, 300), (0, 0, 0, 0)); dr = _D.Draw(im)
                try: fz = _F.truetype(next((f for f in ("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf") if os.path.exists(f))), 230)
                except Exception: fz = _F.load_default()
                fs_ = 230
                while fs_ > 60 and dr.textlength(word, font=fz) > 1520:
                    fs_ -= 10; fz = fz.font_variant(size=fs_)
                dr.text((800, 150), word, font=fz, fill=(236, 233, 222, 255), anchor="mm", stroke_width=6, stroke_fill=C_DARK)
                im.save(f_)
            hl_, hw_ = 21.0, 3.3                 # letters run across the field, 40 m wide, 6.8 m tall
            sg = 1 if a_c > 0 else -1             # read from midfield looking at that end line: letters' tops toward the end line
            Q = [P(a_c - sg * hw_, -sg * hl_, 0), P(a_c - sg * hw_, sg * hl_, 0), P(a_c + sg * hw_, sg * hl_, 0), P(a_c + sg * hw_, -sg * hl_, 0)]
            Q = [(x, y, TZ(x, y) + 0.148) for x, y, _ in Q]
            _decal(f_, "endzone_" + word, Q)
        if S.get("midfield_logo"):
            f_ = os.path.join(ND, "midfield_logo_%s_%s.png" % (S.get("logo_letter", "N"), S["colors"]["royal"][1:]))
            if not os.path.exists(f_):
                im = _I.new("RGBA", (512, 512), (0, 0, 0, 0)); dr = _D.Draw(im)
                shield = [(256, 486), (70, 330), (56, 120), (150, 60), (256, 40), (362, 60), (456, 120), (442, 330)]
                dr.polygon(shield, fill=C_ACC); inner = [(256 + (x - 256) * 0.88, 270 + (y - 270) * 0.88) for x, y in shield]
                dr.polygon(inner, fill=_rgb(S["colors"]["royal"]))
                try: fN = _F.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf", 230)
                except Exception: fN = _F.load_default()
                dr.text((256, 255), S.get("logo_letter", "N"), font=fN, fill=(240, 240, 236, 255), anchor="mm", stroke_width=8, stroke_fill=C_DARK)
                im.save(f_)
            if S.get("logo"):                   # the team's own logo (assets/logos/, made by make_team_logo.py)
                f_ = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), S["logo"])
            r_ = S.get("logo_half", 5.0)
            if S.get("logo_faces") == "home":      # upright for the home stands / press box (the Geminis logo has words on it)
                Q = [P(r_, -r_, 0), P(-r_, -r_, 0), P(-r_, r_, 0), P(r_, r_, 0)] if S["home_stands"]["side"] < 0 else [P(-r_, r_, 0), P(r_, r_, 0), P(r_, -r_, 0), P(-r_, -r_, 0)]
            else:
                Q = [P(-r_, -r_, 0), P(-r_, r_, 0), P(r_, r_, 0), P(r_, -r_, 0)]   # top of the shield toward the north end (real field's aerial)
            _decal(f_, "midfield_logo", [(x, y, TZ(x, y) + 0.149) for x, y, _ in Q])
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
    if S.get("track"):                        # schools without a track: turf only
        # ---- track: lanes, kerb, white lane lines, around the field
        T = S["track"]; R0 = T["inner_radius"]; Sg = T["straight"] / 2; nl = T["lanes"]; lw = T["lane_w"]
        M_TRK = plain_mat("st_track", "", _hexlin(T.get("color", "#6a2a1c")), 0.95, 0.0, 1.0)
        _tb = M_TRK.node_tree.nodes["Principled BSDF"]
        if "Specular IOR Level" in _tb.inputs: _tb.inputs["Specular IOR Level"].default_value = 0.15

        SgN = Sg - T.get("north_short", 0.0)      # the north curve sits closer to the field than the south one (aerial)
        def oval(R):
            pts = [(SgN + R * math.cos(t), R * math.sin(t)) for t in np.linspace(-math.pi / 2, math.pi / 2, 40)]
            pts += [(-Sg + R * math.cos(t), R * math.sin(t)) for t in np.linspace(math.pi / 2, 3 * math.pi / 2, 40)]
            return Polygon([P(a, b, 0)[:2] for a, b in pts])
        tr = oval(R0 + nl * lw + 0.6)
        ext = S["track"].get("sprint_ext")
        if ext:                                   # the home straight runs on past the north curve (100 m dash start)
            b_in, b_out = ext["side"] * R0, ext["side"] * (R0 + nl * lw + 0.6)
            a_end = ext.get("to", SgN + ext.get("north", 0))      # north end of the sprint lanes, metres from midfield
            tr = tr.union(Polygon([P(SgN, min(b_in, b_out), 0)[:2], P(a_end, min(b_in, b_out), 0)[:2],
                                   P(a_end, max(b_in, b_out), 0)[:2], P(SgN, max(b_in, b_out), 0)[:2]]))
        apron = tr.buffer(T.get("apron", 0)).difference(tr) if T.get("apron") else Polygon()
        _flat(MAT_PLAZA, apron, 0.128); NOGRASS.append(tr.buffer(T.get("apron", 0)))
        tr = tr.difference(oval(R0))
        wl = T.get("north_wall")
        if wl:                                     # "the wall" (owner): a low concrete wall curving round the north end
            Rw = R0 + nl * lw + 0.6 + wl.get("offset", 1.0); M_WALL = plain_mat("st_wall", "concrete_wall_008", (0.78, 0.77, 0.74), 0.85, 0.0, 2.0)
            ts = np.linspace(-math.pi / 2, math.pi / 2, 181)
            for t0, t1 in zip(ts[:-1], ts[1:]):
                tm = (t0 + t1) / 2; bm = Rw * math.sin(tm)
                if not (wl["from_b"] <= bm <= wl["to_b"]) or any(g0 <= bm <= g1 for g0, g1 in wl.get("gaps", [])): continue
                a0_, b0_ = SgN + Rw * math.cos(t0), Rw * math.sin(t0); a1_, b1_ = SgN + Rw * math.cos(t1), Rw * math.sin(t1)
                x0_, y0_, _ = P(a0_, b0_, 0); x1_, y1_, _ = P(a1_, b1_, 0)
                wln = math.hypot(x1_ - x0_, y1_ - y0_); dxu, dyu = (x1_ - x0_) / wln, (y1_ - y0_) / wln
                zz = TZ((x0_ + x1_) / 2, (y0_ + y1_) / 2)
                _box(M_WALL, (x0_ + x1_) / 2, (y0_ + y1_) / 2, (dxu, dyu), (-dyu, dxu), wln / 2 + 0.02, wl.get("thick", 0.3) / 2, zz - 0.2, zz + wl.get("h", 1.0))
            NOGRASS.append(oval(Rw + 0.5))
        _flat(M_TRK, tr, 0.13)
        infield = oval(R0).difference(turf)
        dz_ = S.get("d_zones", {})
        south = dz_.get("south")
        if isinstance(south, dict):               # south D: rubber field-event apron with landing pads
            rf_ = south.get("from", L + 4)          # distance from midfield where the rubber starts (aerial: about 70 m)
            sd = infield.intersection(Polygon([P(-rf_, -60, 0)[:2], P(-200, -60, 0)[:2], P(-200, 60, 0)[:2], P(-rf_, 60, 0)[:2]]))
            _flat(plain_mat("st_dzone", "", _hexlin(south["color"]), 0.95, 0.0, 1.0), sd, 0.126)
            infield = infield.difference(sd)
            for x_, y_, w_, l_ in south.get("pads", []):
                zz = TZ(x_, y_); _box(plain_mat("st_pad", "", _hexlin("#2f6bd1"), 0.7, 0.0, 1.0), x_, y_, (1, 0), (0, 1), w_ / 2, l_ / 2, zz + 0.13, zz + 0.6)
        _flat(M_FIELD, infield, 0.124)                        # the field surface runs out to the track kerb
        lane_lines = oval(R0)
        for k in range(1, nl + 1): _flat(MAT_LINE, oval(R0 + k * lw).exterior.buffer(0.025).intersection(tr.buffer(0.05)), 0.146)
        if ext:
            for k in range(0, nl + 1):
                bb = ext["side"] * (R0 + k * lw)
                ln_ = LineString([P(SgN, bb, 0)[:2], P(a_end, bb, 0)[:2]]).buffer(0.025)
                _flat(MAT_LINE, ln_, 0.146)
        _flat(M_STEEL, oval(R0).exterior.buffer(0.06), 0.18)                        # aluminium kerb
        # fence round the outside of the track (chain-link, 1.2 m)
        ring = oval(R0 + nl * lw + 0.6 + T.get("apron", 1.4) + 0.3).exterior
        cs = list(ring.coords)
        open_n = lambda x_, y_: wl and (x_ - cx) * u[0] + (y_ - cy) * u[1] > SgN - 2     # no fence where the wall closes the north end
        for (ax, ay), (bx2, by2) in zip(cs, cs[1:]):
            if open_n(ax, ay) or open_n(bx2, by2): continue
            za, zb2 = TZ(ax, ay), TZ(bx2, by2)
            SP.add(M_FENCE, [(ax, ay, za + 0.1), (bx2, by2, zb2 + 0.1), (bx2, by2, zb2 + 1.25), (ax, ay, za + 1.25)], [[0, 1, 2, 3]])
        for d in np.arange(0, ring.length, 3.0):
            q = ring.interpolate(d)
            if open_n(q.x, q.y): continue
            _cyl(M_STEEL, q.x, q.y, 0.03, TZ(q.x, q.y), TZ(q.x, q.y) + 1.3, 6)
    # ---- fine details (owner, 2026-11-30: "go over fine details of stadium"), read off the 0.12 m aerial
    DT = S.get("details", {})
    if DT.get("team_boxes"):                 # team-area limit lines, 25 yd line to 25 yd line, 6 ft outside each sideline
        for sd_ in (-1, 1):
            bb = sd_ * (W + 1.83); ln(-22.86, bb, 22.86, bb, 0.1)
            for aa in (-22.86, 22.86): ln(aa, sd_ * W, aa, bb, 0.1)
    for sd_, a0_, a1_ in DT.get("benches", []):   # aluminium team benches between the team box and the track
        b_ = sd_ * DT.get("bench_b", 28.6)
        for a_ in np.arange(a0_, a1_, 4.2):
            x_, y_, _ = P(a_ + 1.8, b_, 0); zz = TZ(x_, y_)
            _box(M_STEEL, x_, y_, u, v, 1.8, 0.16, zz + 0.42, zz + 0.47)                           # seat plank
            for e_ in (-1.5, 0, 1.5):
                xx, yy, _ = P(a_ + 1.8 + e_, b_, 0); _box(M_STEEL, xx, yy, u, v, 0.03, 0.2, zz, zz + 0.42)
    if DT.get("finish"):                     # finish line at the south end of the home straight, 100 m start line, lane numbers
        sd_ = S["track"].get("sprint_ext", {}).get("side", -1)
        for a_ in (-Sg, -Sg + 100.0):
            b0_, b1_ = sd_ * R0, sd_ * (R0 + nl * lw)
            _flat(MAT_LINE, LineString([P(a_, b0_, 0)[:2], P(a_, b1_, 0)[:2]]).buffer(0.025 if a_ > 0 else 0.05, cap_style="flat"), 0.147)
        for k in range(nl):
            f_ = os.path.join(ND, "lane_%d.png" % (k + 1))
            if not os.path.exists(f_):
                im = _I.new("RGBA", (128, 160), (0, 0, 0, 0)); dr = _D.Draw(im)
                try: fl = _F.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 140)
                except Exception: fl = _F.load_default()
                dr.text((64, 80), str(k + 1), font=fl, fill=(240, 240, 238, 255), anchor="mm"); im.save(f_)
            bm = sd_ * (R0 + (k + 0.5) * lw); hw_, hh_ = 0.3, 0.38
            for a_, up in ((-Sg - 1.2, -1), (-Sg + 100.0 + 0.9, 1)):    # numbers read by a runner facing the line
                Q = [P(a_ - up * hh_, bm + sd_ * hw_ * up, 0), P(a_ - up * hh_, bm - sd_ * hw_ * up, 0), P(a_ + up * hh_, bm - sd_ * hw_ * up, 0), P(a_ + up * hh_, bm + sd_ * hw_ * up, 0)]
                _decal(f_, "lane_%d" % (k + 1), [(x, y, TZ(x, y) + 0.149) for x, y, _ in Q])
    rnd_ = random.Random(77)
    for sd_, a0_, a1_, n_ in DT.get("hurdles", []):   # practice hurdles left out in a few lanes (white bars in the aerial)
        for i_ in range(n_):
            k = rnd_.randrange(nl); a_ = a0_ + (a1_ - a0_) * (i_ + rnd_.random() * 0.5) / n_; bm = sd_ * (R0 + (k + 0.5) * lw)
            x_, y_, _ = P(a_, bm, 0); zz = TZ(x_, y_); h_ = rnd_.choice((0.762, 0.838, 0.914))
            _box(M_LINEW, x_, y_, v, u, 0.6, 0.012, zz + h_ - 0.07, zz + h_)                          # top board
            for e_ in (-0.58, 0.58):
                xx, yy, _ = P(a_, bm + e_, 0)
                _box(M_STEEL, xx, yy, u, v, 0.02, 0.02, zz, zz + h_ - 0.07); _box(M_STEEL, *P(a_ - 0.3, bm + e_, 0)[:2], u, v, 0.32, 0.02, zz, zz + 0.04)
    for x_, y_, w_, l_ in DT.get("mats", []):        # covered landing mats (high jump / pole vault)
        zz = TZ(x_, y_); M_MAT = plain_mat("st_pad", "", _hexlin("#2f6bd1"), 0.7, 0.0, 1.0)
        _box(M_MAT, x_, y_, (1, 0), (0, 1), w_ / 2, l_ / 2, zz, zz + 0.7)
    for th in DT.get("throws", []):          # discus cage on a concrete pad, shot-put circle with its stop board
        x_, y_ = th["x"], th["y"]; zz = TZ(x_, y_)
        _flat(MAT_PLAZA, Point(x_, y_).buffer(th.get("pad", 2.2), 24), 0.06)
        _flat(MAT_LINE, Point(x_, y_).buffer(th["r"], 32).exterior.buffer(0.03), 0.065)
        if th["kind"] == "discus":
            for t_ in np.linspace(math.radians(th["open"] + 25), math.radians(th["open"] + 335), 9):
                xx, yy = x_ + 3.5 * math.cos(t_), y_ + 3.5 * math.sin(t_); _cyl(M_STEEL, xx, yy, 0.05, zz, zz + 4.0, 6)
            net = [(x_ + 3.5 * math.cos(t_), y_ + 3.5 * math.sin(t_)) for t_ in np.linspace(math.radians(th["open"] + 25), math.radians(th["open"] + 335), 25)]
            M_NET = plain_mat("st_net", "", (0.05, 0.05, 0.05), 0.8, 0.0, 1.0); M_NET.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.28   # see-through netting
            for (ax, ay), (bx2, by2) in zip(net, net[1:]):
                SP.add(M_NET, [(ax, ay, zz + 0.2), (bx2, by2, zz + 0.2), (bx2, by2, zz + 3.9), (ax, ay, zz + 3.9)], [[0, 1, 2, 3]])
        else:
            t_ = math.radians(th["open"]); xx, yy = x_ + (th["r"] + 0.06) * math.cos(t_), y_ + (th["r"] + 0.06) * math.sin(t_)
            _box(M_LINEW, xx, yy, (-math.sin(t_), math.cos(t_)), (math.cos(t_), math.sin(t_)), 0.6, 0.06, zz, zz + 0.1)
        for sg_ in (-1, 1):                  # sector lines on the grass
            t_ = math.radians(th["open"] + sg_ * th.get("sector", 17.46))
            _flat(MAT_LINE, LineString([(x_ + th["r"] * math.cos(t_), y_ + th["r"] * math.sin(t_)), (x_ + th["len"] * math.cos(t_), y_ + th["len"] * math.sin(t_))]).buffer(0.025), 0.06)
    # ---- grandstands: aluminium planks row by row from the measured front / back edges and heights
    def stands(st, label):
        """one stand; "dir": "s" / "n" turns it to face along the field (end-zone stands: front / back are then
        distances out from midfield past that end, y0 / y1 run across the field); "z_ref": "field" measures
        front_z / back_z from the field level (bowl stadiums whose seats sit on the slope of the ground)"""
        global SP, TZ
        gzf = TZ(cx, cy)
        if st.get("dir") in ("s", "n"):
            sp_, tz_ = SP, TZ; sg_ = 1 if st["dir"] == "s" else -1
            rot = lambda x, y: (sg_ * y, -sg_ * x)        # s: front 62 -> y -62; rows across the field
            class _Rot:
                def add(self, m, V, F, UV=None):
                    V2 = [(*rot(v_[0], v_[1]), v_[2]) for v_ in V]
                    return sp_.add(m, V2, F, UV) if UV is not None else sp_.add(m, V2, F)
                def __getattr__(self, k): return getattr(sp_, k)
            SP = _Rot(); TZ = lambda x, y: tz_(*rot(x, y))
            try: _stands(st, label, gzf)
            finally: SP, TZ = sp_, tz_
        else: _stands(st, label, gzf)

    def _stands(st, label, gzf):
        rows = st["rows"]; xf, xb = st["front"], st["back"]; y0, y1 = st["y0"], st["y1"]
        RISER = plain_mat("st_riser_" + label, "", _hexlin(st["riser_color"]), 0.5, 0.3, 1.0) if st.get("riser_color") else M_STEEL
        zf, zbk = st["front_z"], st["back_z"]; dx = (xb - xf) / rows; dz = (zbk - zf) / max(rows - 1, 1)
        gz = gzf if st.get("z_ref") == "field" else TZ((xf + xb) / 2, (y0 + y1) / 2)
        ym = (y0 + y1) / 2; hl = (y1 - y0) / 2
        aisles = [y0 + (y1 - y0) * k / 5 for k in range(1, 5)]
        for r in range(rows):
            x = xf + dx * (r + 0.5); z = gz + zf + dz * r
            # seat plank and the foot plank in front of it
            for yy0, yy1 in zip([y0] + [a + 0.6 for a in aisles], [a - 0.6 for a in aisles] + [y1]):
                _box(M_STEEL, x, (yy0 + yy1) / 2, (1, 0), (0, 1), abs(dx) * 0.22, (yy1 - yy0) / 2, z + 0.4, z + 0.45)
            _box(M_STEEL, x - dx * 0.25, ym, (1, 0), (0, 1), abs(dx) * 0.26, hl, z - 0.03, z)       # tread
            _box(RISER, x - dx * 0.5, ym, (1, 0), (0, 1), 0.015, hl, z - 0.3, z)                    # riser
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
    stands(S["home_stands"], "home")
    if S.get("visitor_stands"): stands(S["visitor_stands"], "visitor")   # some fields have one stand only
    for i_, st_ in enumerate(S.get("extra_stands", [])): stands(st_, "extra%d" % i_)   # wings / extra sections of a grandstand
    vb = S.get("visitor_booth")
    if vb:                                     # small booth at the back of the visitor stands
        gz_ = TZ((vb["x0"] + vb["x1"]) / 2, (vb["y0"] + vb["y1"]) / 2)
        _box(M_PBW, (vb["x0"] + vb["x1"]) / 2, (vb["y0"] + vb["y1"]) / 2, (1, 0), (0, 1), (vb["x1"] - vb["x0"]) / 2, (vb["y1"] - vb["y0"]) / 2, gz_ + vb["z1"] - 2.6, gz_ + vb["z1"] - 0.2)
        _box(M_DARK, vb["x0"] - 0.01, (vb["y0"] + vb["y1"]) / 2, (1, 0), (0, 1), 0.02, (vb["y1"] - vb["y0"]) / 2 - 0.5, gz_ + vb["z1"] - 1.9, gz_ + vb["z1"] - 0.8)
        _box(M_PBR, (vb["x0"] + vb["x1"]) / 2, (vb["y0"] + vb["y1"]) / 2, (1, 0), (0, 1), (vb["x1"] - vb["x0"]) / 2 + 0.3, (vb["y1"] - vb["y0"]) / 2 + 0.3, gz_ + vb["z1"] - 0.2, gz_ + vb["z1"])
        for xx in (vb["x0"] + 0.3, vb["x1"] - 0.3):
            for yy in (vb["y0"] + 0.3, vb["y1"] - 0.3): _cyl(M_STEEL, xx, yy, 0.08, gz_, gz_ + vb["z1"] - 2.6, 6)
    for bd in S.get("buildings", []):        # small buildings round the stadium: each part a box with an east-west gable
        M_BW = plain_mat("st_bld", "concrete_wall_008", _hexlin(bd.get("walls", "#c8c0b0")), 0.85, 0.0, 2.0)
        rm_ = plain_mat("st_bldroof_" + bd.get("roof", "#555555")[1:], "grey_roof_01", tuple(min(1, v * 2.4) for v in _hexlin(bd.get("roof", "#555555"))), 0.9, 0.0, 2.0)
        for pt in bd.get("parts", [bd]):
            cxb, cyb = (pt["x0"] + pt["x1"]) / 2, (pt["y0"] + pt["y1"]) / 2
            gz_ = TZ(cxb, cyb); eave = bd.get("eave", bd["h"] - 0.9)
            if not bd.get("hollow"):              # hollow buildings get real walls, rooms and fittings from fieldhouse.py
                _box(M_BW, cxb, cyb, (1, 0), (0, 1), (pt["x1"] - pt["x0"]) / 2, (pt["y1"] - pt["y0"]) / 2, gz_ - 0.3, gz_ + eave)
            hxb, hyb = (pt["x1"] - pt["x0"]) / 2, (pt["y1"] - pt["y0"]) / 2
            z0b, z1b = gz_ + eave, gz_ + bd["h"]
            for sgx in (-1, 1):                                   # gable-end triangles
                xx = cxb + sgx * hxb
                SP.add(M_BW, [(xx, cyb - hyb, z0b), (xx, cyb + hyb, z0b), (xx, cyb, z1b)], [[0, 1, 2]])
            o_ = 0.45
            SP.add(rm_, [(cxb - hxb - o_, cyb - hyb - o_, z0b - 0.15), (cxb + hxb + o_, cyb - hyb - o_, z0b - 0.15), (cxb + hxb + o_, cyb, z1b), (cxb - hxb - o_, cyb, z1b),
                         (cxb - hxb - o_, cyb + hyb + o_, z0b - 0.15), (cxb + hxb + o_, cyb + hyb + o_, z0b - 0.15)],
                   [[0, 1, 2, 3], [3, 2, 5, 4]])
        for pd in bd.get("pads", []):
            _flat(MAT_PLAZA, Polygon(pd), 0.12)
    if S.get("fieldhouse"): build_fieldhouse(S["fieldhouse"], S["colors"])
    # ---- press box on top of the home stands (measured: 16 x 6 m, 5.8 -> 9.3 m), glass toward the field, school colours
    for pb in [S["press_box"]] + ([S["visitor_press_box"]] if S.get("visitor_press_box") else []):   # an older second press box on the visitors' side
        gz = TZ(cx, cy) if pb.get("z_ref") == "field" else TZ((pb["x0"] + pb["x1"]) / 2, (pb["y0"] + pb["y1"]) / 2)
        pcx, pcy = (pb["x0"] + pb["x1"]) / 2, (pb["y0"] + pb["y1"]) / 2; phx, phy = (pb["x1"] - pb["x0"]) / 2, (pb["y1"] - pb["y0"]) / 2
        fs = 1 if pcx < cx else -1              # the glass faces the field: +x for a west press box, -x for an east one
        _box(M_PBW, pcx, pcy, (1, 0), (0, 1), phx, phy, gz + pb["z0"], gz + pb["z1"] - 0.35)
        nlv = int(pb.get("levels", 1)); lh_ = (pb["z1"] - 0.35 - pb["z0"]) / nlv          # a press tower: one glass band per storey
        for lv in range(nlv):
            zb_ = gz + pb["z0"] + lv * lh_
            _box(M_DARK, pcx + fs * (phx + 0.01), pcy, (1, 0), (0, 1), 0.02, phy - 0.4, zb_ + (1.0 if nlv == 1 else lh_ * 0.3), zb_ + lh_ - (0.4 if nlv == 1 else lh_ * 0.12))   # window band
        _box(M_PBR, pcx + fs * 0.15, pcy, (1, 0), (0, 1), phx + 0.45, phy + 0.3, gz + pb["z1"] - 0.35, gz + pb["z1"])          # roof
        _box(M_GOLD, pcx + fs * (phx + 0.03), pcy, (1, 0), (0, 1), 0.02, phy, gz + pb["z1"] - 0.7, gz + pb["z1"] - 0.4)        # gold fascia band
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
    if S.get("scoreboard"):                  # fields without one leave it out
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
for k_, S_ in STADIUMS.items():
    if area.contains(Point(*_st_world(S_))):
        build_stadium_any(S_); DONE_STADIUMS.add(k_); print("stadium", S_.get("name", k_))
