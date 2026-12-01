"""Hand-built minor-league ballpark for the photoreal map (owner, 2026-11-30: Fifth Third Field, in game "Half and Half
Field"). Executed by build_downtown.py after fields.py; reads tools/photoreal/landmarks/*_ballpark.json (see
fifththird_ballpark.json for every key and the measurements behind it). Builds: the grass field with its dirt warning
track and the skinned infield (fields.py build_diamond), the padded outfield wall, the grandstand as a cross-section
swept along the front edge (lower bowl, concourse under the club deck, club seats, suite block with glass and
fascia, back wall, the Roost over right field), a press box, light towers and the left-field scoreboard."""
BALLPARKS = [json.load(open(_f)) for _f in sorted(_glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "*_ballpark.json")))]


def build_ballpark(K):
    col = K["colors"]; hexc = lambda h: _hexlin(h)
    M_SEAT = plain_mat("bp_seat", "", hexc(col["seat"]), 0.7, 0.0, 1.0); M_TRIM = plain_mat("bp_trim", "", hexc(col["trim"]), 0.5, 0.2, 1.0)
    M_WALL = plain_mat("bp_wall", "", hexc(col["wall"]), 0.8, 0.0, 1.0)
    M_CONC = plain_mat("bp_conc", "concrete_pavement", (0.72, 0.7, 0.66), 0.85, 0.0, 2.0)
    M_BRICK = plain_mat("bp_brick", "brick_wall_001", (0.62, 0.42, 0.34), 0.9, 0.0, 2.0)
    M_ROOF = plain_mat("bp_roof", "", (0.2, 0.2, 0.21), 0.8, 0.0, 1.0)
    M_GLS = glass("bp_glass", (0.04, 0.06, 0.07), 0.05); M_DK = plain_mat("bp_dark", "", (0.02, 0.02, 0.022), 0.7, 0.1, 1.0)
    M_LAMP = plain_mat("bp_lamp", "", (0.9, 0.9, 0.86), 0.4, 0.0, 1.0)
    M_STL = plain_mat("bp_steel", "", (0.42, 0.43, 0.45), 0.45, 0.85, 1.0)
    M_TRK = plain_mat("bp_track", "brushed_concrete", (0.4, 0.23, 0.13), 0.95, 0.0, 3.0)
    pitch = Polygon(K["pitch"]).buffer(0); STADIUM_FOOT.append(pitch.buffer(48))
    # field: grass over the whole pitch, dirt warning track (4.5 m) round the edge, then the skinned infield
    M_G = plain_mat("bp_grass", "grass_ground", (0.5, 0.7, 0.36), 0.9, 0.0, 2.5)
    _flat(M_G, pitch, 0.03); NOGRASS.append(pitch)
    _flat(M_TRK, pitch.difference(pitch.buffer(-4.5)), 0.045)
    F = {"home": K["home"], "dir": K["dir"], "base_ft": 90, "mound_ft": 60.5, "arc_ft": 95, "foul_ft": 322, "backstop_ft": 38, "backstop_h": 7.5,
         "tarps": [[K["home"][0], K["home"][1], 3.3], [K["home"][0] + 18.44 * K["dir"][0], K["home"][1] + 18.44 * K["dir"][1], 2.7]]}
    build_diamond(_f_mats(), F)
    # outfield wall: padded, 2.4 m, with a yellow top rail
    pts = [tuple(p) for p in K["wall"]]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        za, zb = TZ(ax, ay), TZ(bx, by)
        SP.add(M_WALL, [(ax, ay, za), (bx, by, zb), (bx, by, zb + 2.4), (ax, ay, za + 2.4)], [[0, 1, 2, 3], [3, 2, 1, 0]])
        SP.add(M_TRIM, [(ax, ay, za + 2.4), (bx, by, zb + 2.4), (bx, by, zb + 2.5), (ax, ay, za + 2.5)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    # grandstand: stations along the front edge, outward normals
    from shapely.geometry import LineString as _LS
    L = _LS(K["front"]); ns = []
    def stations(s0, s1, step=2.2):
        out = []; k = int(math.ceil((s1 - s0) / step))
        for i in range(k + 1):
            s = min(s0 + i * step, s1); p = L.interpolate(s); a = L.interpolate(max(s - 1.0, 0)); b = L.interpolate(min(s + 1.0, L.length))
            tx, ty = b.x - a.x, b.y - a.y; n = math.hypot(tx, ty) or 1; nx, ny = ty / n, -tx / n
            if pitch.contains(Point(p.x + nx * 3, p.y + ny * 3)): nx, ny = -nx, -ny
            out.append((p.x, p.y, nx, ny))
        return out
    def sweep(st, mat, a, b, caps=False):
        """surface between cross-section points a=(o,z), b=(o,z) swept along the stations (both sides drawn)"""
        for s0, s1 in zip(st, st[1:]):
            P = lambda s_, o, z: (s_[0] + s_[2] * o, s_[1] + s_[3] * o, z)
            V = [P(s0, *a), P(s1, *a), P(s1, *b), P(s0, *b)]
            SP.add(mat, V, [[0, 1, 2, 3], [3, 2, 1, 0]])
    def cap(st_end, mat, poly):
        P = lambda o, z: (st_end[0] + st_end[2] * o, st_end[1] + st_end[3] * o, z)
        SP.add(mat, [P(*q) for q in poly], [list(range(len(poly))), list(range(len(poly) - 1, -1, -1))])
    G0 = -1.1; ST = 2.2; BK = 38.0                                # field level, street level, depth of the stands
    st = stations(*K["stand_s"]); sr = stations(*K["roost_s"], step=2.0)
    for S_, roost in ((st, False), (sr, True)):
        sweep(S_, M_WALL, (8, G0), (8, -0.5))                       # padded rail wall
        sweep(S_, M_SEAT, (8, -0.5), (19, 1.3) if not roost else (16, 1.3))    # lower bowl seats
        if not roost:
            sweep(S_, M_CONC, (19, 1.3), (19, ST + 0.4)); sweep(S_, M_CONC, (19, ST + 0.4), (27, ST + 0.4))   # concourse
            sweep(S_, M_CONC, (19.5, 5.4), (27, 5.4)); sweep(S_, M_CONC, (19.5, 5.4), (19.5, 5.8))           # club deck soffit and edge
            sweep(S_, M_TRIM, (19.5, 5.75), (19.5, 6.0))
            for k in range(6):                                                                                 # club seats, six rows
                o0 = 20 + k * 7 / 6; z0 = 5.8 + k * 1.9 / 6
                sweep(S_, M_SEAT, (o0, z0 + 0.32), (o0 + 7 / 6, z0 + 0.32)); sweep(S_, M_CONC, (o0, z0), (o0, z0 + 0.32))
            sweep(S_, M_DK, (27, ST + 0.4), (27, 5.4))                                                         # concourse back wall
            sweep(S_, M_CONC, (27, 5.4), (27, 7.7))
            sweep(S_, M_CONC, (27, 7.7), (27, 8.6)); sweep(S_, M_GLS, (27, 8.6), (27, 12.6)); sweep(S_, M_SEAT, (27, 12.6), (27, 15.3))   # suites: parapet, glass, fascia
            sweep(S_, M_TRIM, (27, 12.55), (27, 12.75))
            sweep(S_, M_ROOF, (27, 15.3), (BK, 15.3)); sweep(S_, M_BRICK, (BK, 15.3), (BK, ST))               # suite roof, back wall
        else:                                                                                                  # the Roost: steep seats over the RF corner
            sweep(S_, M_CONC, (16, 1.3), (16, 5.6)); sweep(S_, M_SEAT, (16, 5.6), (30, 12.5))
            sweep(S_, M_ROOF, (30, 12.5), (BK, 12.5)); sweep(S_, M_BRICK, (BK, 12.5), (BK, ST)); sweep(S_, M_CONC, (30, 12.5), (30, 13.0))
        for e in (S_[0], S_[-1]):                                                                             # end caps
            if not roost: cap(e, M_BRICK, [(8, G0), (19, G0), (19, 1.3), (8, -0.5)]); cap(e, M_BRICK, [(27, ST), (BK, ST), (BK, 15.3), (27, 15.3)])
            else: cap(e, M_BRICK, [(16, G0), (BK, ST), (BK, 12.5), (30, 12.5), (16, 5.6), (16, 1.3)])
    if not K.get("no_columns"):
        for s_ in st[::3]:
            for o in (20.5, 26.0): _box(M_CONC, s_[0] + s_[2] * o, s_[1] + s_[3] * o, (1, 0), (0, 1), 0.3, 0.3, ST, 5.4)
    # press box on the suite roof behind home plate
    ph = stations(100, 126, step=2.6)
    for a_, b_ in zip(ph, ph[1:]):
        P = lambda s_, o, z: (s_[0] + s_[2] * o, s_[1] + s_[3] * o, z)
        for (o0, z0, o1, z1, m) in ((29, 15.3, 29, 18.6, M_CONC), (29, 16.1, 29, 17.7, M_GLS), (29, 18.6, 36, 18.6, M_ROOF)):
            SP.add(m, [P(a_, o0, z0), P(b_, o0, z0), P(b_, o1, z1), P(a_, o1, z1)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    cap(ph[0], M_CONC, [(29, 15.3), (36, 15.3), (36, 18.6), (29, 18.6)]); cap(ph[-1], M_CONC, [(29, 15.3), (36, 15.3), (36, 18.6), (29, 18.6)])
    for o in (36,): sweep(ph, M_CONC, (o, 15.3), (o, 18.6))
    # sign on the back wall behind home plate, and Ratville (the concert lawn across St Clair)
    def sign(text, x, y, nx, ny, w, z0, fg, bg):
        f_ = os.path.join(WORK, "photoreal", "assets", "field_numbers", "bp_sign_%d.png" % (shash(text) % 100000))
        if not os.path.exists(f_):
            im = _CI.new("RGBA", (2048, 256), (0, 0, 0, 0)); dr = _CD.Draw(im)
            try: fnt = _CF.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 150)
            except Exception: fnt = _CF.load_default()
            while dr.textlength(text, font=fnt) > 1980 and fnt.size > 40: fnt = fnt.font_variant(size=fnt.size - 8)
            dr.rectangle([0, 0, 2047, 255], fill=tuple(int(bg[i:i + 2], 16) for i in (1, 3, 5)) + (255,))
            dr.text((1024, 128), text, font=fnt, fill=tuple(int(fg[i:i + 2], 16) for i in (1, 3, 5)) + (255,), anchor="mm"); im.save(f_)
        n_ = math.hypot(nx, ny); nx, ny = nx / n_, ny / n_; tu = (-ny, nx); hw = w / 2; x_, y_ = x + nx * 0.08, y + ny * 0.08
        m = bpy.data.materials.new("bp_sign"); m.use_nodes = True; nt_ = m.node_tree
        tx = nt_.nodes.new("ShaderNodeTexImage"); tx.image = img(f_); b_ = nt_.nodes["Principled BSDF"]
        nt_.links.new(tx.outputs["Color"], b_.inputs["Base Color"])
        SP.add(m, [(x_ - tu[0] * hw, y_ - tu[1] * hw, z0), (x_ + tu[0] * hw, y_ + tu[1] * hw, z0), (x_ + tu[0] * hw, y_ + tu[1] * hw, z0 + w / 8), (x_ - tu[0] * hw, y_ - tu[1] * hw, z0 + w / 8)],
               [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]])
    for sg_ in K.get("signs", []):
        e = ph[len(ph) // 2]; sign(sg_["text"], e[0] + e[2] * BK, e[1] + e[3] * BK, e[2], e[3], sg_["w"], sg_["z"], sg_["fg"], sg_["bg"])
    R = K.get("ratville")
    if R:
        sx, sy = R["stage"]; fx, fy = R["face"]; n_ = math.hypot(fx, fy); fx, fy = fx / n_, fy / n_; ux, uy = -fy, fx; z = TZ(sx, sy)
        _box(M_CONC, sx, sy, (ux, uy), (fx, fy), R["w"] / 2, R["d"] / 2, z, z + 1.2)                                 # deck
        _box(M_DK, sx - fx * (R["d"] / 2 - 0.3), sy - fy * (R["d"] / 2 - 0.3), (ux, uy), (fx, fy), R["w"] / 2, 0.3, z + 1.2, z + 7.0)       # back wall
        for sg in (-1, 1): _box(M_STL, sx + ux * sg * (R["w"] / 2 - 0.2), sy + uy * sg * (R["w"] / 2 - 0.2), (ux, uy), (fx, fy), 0.2, R["d"] / 2, z + 1.2, z + 7.0)
        _box(M_ROOF, sx, sy, (ux, uy), (fx, fy), R["w"] / 2 + 0.6, R["d"] / 2 + 0.8, z + 7.0, z + 7.4)             # roof
        _box(M_TRIM, sx + fx * (R["d"] / 2 + 0.8), sy + fy * (R["d"] / 2 + 0.8), (ux, uy), (fx, fy), R["w"] / 2 + 0.6, 0.1, z + 6.4, z + 7.4)
        for sg in (-1, 1):                                                                                          # speaker stacks
            _box(M_DK, sx + ux * sg * (R["w"] / 2 + 1.6) + fx * 2, sy + uy * sg * (R["w"] / 2 + 1.6) + fy * 2, (ux, uy), (fx, fy), 0.6, 0.5, z + 1.2, z + 4.2)
        sign("RATVILLE", sx - fx * (R["d"] / 2 - 0.55), sy - fy * (R["d"] / 2 - 0.55), -fx * -1, -fy * -1, 9, z + 3.4, "#f2d37a", "#244a39")
        park = Polygon(R["park"]); NOGRASS.append(park)
        for k in range(8):                                                                                           # string-light poles round the lawn
            p_ = park.exterior.interpolate(park.exterior.length * k / 8); zz = TZ(p_.x, p_.y); _cyl(M_STL, p_.x, p_.y, 0.1, zz, zz + 5.5, 6); _box(M_LAMP, p_.x, p_.y, (1, 0), (0, 1), 0.2, 0.2, zz + 5.5, zz + 5.8)
    # light towers: a mast and a bank of lamps facing the field
    fc = (-40.0, -466.0)
    for x, y, top in K["lights"]:
        z = TZ(x, y); _cyl(M_STL, x, y, 0.28, z, top - 0.8, 8)
        d = (fc[0] - x, fc[1] - y); n = math.hypot(*d); d = (d[0] / n, d[1] / n); v = (-d[1], d[0])
        _box(M_STL, x, y, d, v, 0.3, 3.2, top - 2.4, top); _box(M_LAMP, x + d[0] * 0.35, y + d[1] * 0.35, d, v, 0.05, 3.0, top - 2.3, top - 0.1)
    # left-field scoreboard (hung on the wall, facing the infield)
    sb = K["scoreboard"]; ax, ay = sb["at"]; w0 = pts[0]; w1 = pts[1]; tx, ty = w1[0] - w0[0], w1[1] - w0[1]; n_ = math.hypot(tx, ty); tx, ty = tx / n_, ty / n_
    inx, iny = -ty, tx
    if not pitch.contains(Point(ax + inx * 3, ay + iny * 3)): inx, iny = -inx, -iny
    zb = TZ(ax, ay) + sb["z0"]
    _box(M_DK, ax - inx * 0.5, ay - iny * 0.5, (tx, ty), (inx, iny), sb["w"] / 2, 0.45, zb, zb + sb["h"])
    _box(M_TRIM, ax - inx * 0.5, ay - iny * 0.5, (tx, ty), (inx, iny), sb["w"] / 2 + 0.25, 0.4, zb + sb["h"], zb + sb["h"] + 0.35)
    for sg in (-1, 1): _box(M_STL, ax + tx * sg * (sb["w"] / 2 - 1), ay + ty * sg * (sb["w"] / 2 - 1), (tx, ty), (inx, iny), 0.2, 0.25, TZ(ax, ay), zb)


for _K in BALLPARKS:
    if area.contains(Point(*_K["home"])): build_ballpark(_K); print("ballpark", _K["key"])
