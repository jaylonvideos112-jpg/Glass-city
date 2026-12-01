"""Hand-built school campuses (owner, 2026-11-30: "I want all high schools built by hand"). Executed by
build_downtown.py after the sports section. One JSON per school in tools/photoreal/landmarks/*_campus.json, written
from a 0.12 m aerial (tools/photoreal/aerial_ref.py), full-density LiDAR (tools/photoreal/lidar_hag.py) and web
research. The OSM / county footprints a campus replaces are listed in "replaces_buildings" and skipped by the
general building loop.
Block keys: poly (plan metres) or circle [cx, cy, r]; h (wall top above ground); floor (storey height); wall (one of
WALLS' names or {"tex", "tint", "size"}); windows {"style": punched | ribbon | curtain | none, "bay", "u", "v", Block option "arcade" {w,h,spacing,trim,minlen}: arched openings on long walls.
"gf"}; base {"h", "wall"} (a proud split-face / stone plinth); parapet (m) and cap colour; roof {"type": flat |
barrel | gable | hip | shed, "rise", "axis": [ux, uy], "rtu": count, "color"}.
"per_block_ground": true puts each block on its own ground (big sites); "paving": [plan polygons]; "fences": [{"kind": fence|wall|hedge, "pts", "h"}]; "site": optional plan polygon of the school's cleared grounds (general buildings inside are skipped); "replaces_replicas": older hand-made replica keys this campus stands in for (photoreal build only). Other keys: entrances [{"x", "y", "dir": [nx, ny] (outward), "w", "h", "canopy": depth}], signs [{"text", "x", "y",
"dir", "w", "h", "fg", "bg"}], flagpoles [[x, y]], bike_racks, lots handled by the general builder."""
from PIL import Image as _CI, ImageDraw as _CD, ImageFont as _CF

CAMPUSES = []
for _f in sorted(_glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "*_campus.json"))):
    CAMPUSES.append(json.load(open(_f)))


def _c_wall_mat(spec, key):
    if isinstance(spec, dict): return spec.get("tex", "brick_wall_001"), tuple(spec.get("tint", (1, 1, 1))), spec.get("size", 2.0)
    for n_, tex, tint, size in WALLS:
        if n_ == spec: return tex, tint, size
    return "brick_wall_001", (0.8, 0.7, 0.6), 2.0


def _c_poly(b):
    if "circle" in b:
        cx_, cy_, r_ = b["circle"]; return Point(cx_, cy_).buffer(r_, 32)
    return Polygon(b["poly"], b.get("holes", [])).buffer(0)


def _c_box(B, m, cx_, cy_, u, hu, hv, z0, z1):
    v = (-u[1], u[0]); P = lambda a, b_, z: (cx_ + u[0] * a + v[0] * b_, cy_ + u[1] * a + v[1] * b_, z)
    V = [P(-hu, -hv, z0), P(hu, -hv, z0), P(hu, hv, z0), P(-hu, hv, z0), P(-hu, -hv, z1), P(hu, -hv, z1), P(hu, hv, z1), P(-hu, hv, z1)]
    B.add(m, V, [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7], [0, 3, 2, 1]])


def build_campus(C):
    B = MB(); key = C["key"]; r = random.Random(shash(key) & 0xffffffff)
    G = min(TZ(*_c_poly(b).centroid.coords[0]) for b in C["blocks"])     # one floor level for the whole school
    M_GLASSD = plain_mat("cp_glass", "", (0.03, 0.04, 0.05), 0.05, 0.0, 1.0)
    M_METAL = plain_mat("cp_metal", "", (0.55, 0.57, 0.6), 0.35, 0.8, 1.0)
    M_DARKM = plain_mat("cp_darkmetal", "", (0.05, 0.05, 0.055), 0.4, 0.6, 1.0)
    for i, b in enumerate(C["blocks"]):
        pg = shapely.geometry.polygon.orient(_c_poly(b), 1.0)
        if C.get("per_block_ground"): G = TZ(*pg.centroid.coords[0])        # big sites on uneven ground (the zoo): each block sits on its own ground
        h = b["h"]; W_ = b.get("windows", {"style": "punched"}); st = W_.get("style", "punched")
        tex, tint, size = _c_wall_mat(b.get("wall", "brick_red"), key)
        if st == "none":
            fm = plain_mat("cp_%s_%d" % (key, i), tex, tint, 0.85, 0.0, size)
        else:
            u_ = tuple(W_.get("u", (0.02, 0.98) if st == "ribbon" else (0.25, 0.75))); v_ = tuple(W_.get("v", (0.38, 0.78) if st == "ribbon" else (0.3, 0.8)))
            fm = facade_mat("cp_%s_%d" % (key, i), tex, tint, size, W_.get("bay", 3.0), b.get("floor", 4.2), W_.get("gf", 0.0),
                            curtain=(st == "curtain"), shop=False, win_u=u_, win_v=v_)
        for p in polys(pg):
            for ring in [p.exterior] + list(p.interiors):
                wall_uv_quads(B, fm, ring, G - 0.4, G + h, G)
            AR = b.get("arcade")                              # Moorish / WPA arched openings: dark arched panels with a pale surround, spaced along the long walls
            if AR:
                am_ = plain_mat("cp_arc_%s_%d" % (key, i), "", (0.04, 0.05, 0.06), 0.25, 0.0, 2.0); sm_ = plain_mat("cp_arcs_%s_%d" % (key, i), "", _hexlin(AR.get("trim", "#e8dcc0")), 0.9, 0.0, 2.0)
                aw, ah, asp = AR.get("w", 2.2), min(AR.get("h", 3.4), h - 0.8), AR.get("spacing", 4.4)
                def _arch(m_, cx, cy, ux, uy, nx, ny, w_, h_, off):
                    pts = [(-w_ / 2, 0.0)] + [(-w_ / 2, h_ - w_ / 2)] + [(math.cos(math.pi - math.pi * k / 8) * w_ / 2, h_ - w_ / 2 + math.sin(math.pi * k / 8) * w_ / 2) for k in range(1, 8)] + [(w_ / 2, h_ - w_ / 2), (w_ / 2, 0.0)]
                    P3 = [(cx + ux * a + nx * off, cy + uy * a + ny * off, G + 0.15 + z) for a, z in pts]
                    for k in range(1, len(P3) - 1): B.add(m_, [P3[0], P3[k], P3[k + 1]], [[0, 1, 2]])
                def _quatre(m_, cx, cy, nx, ny, ux, uy, zc, off):      # four-lobed (quatrefoil) medallion
                    for da, dz in ((0.34, 0), (-0.34, 0), (0, 0.34), (0, -0.34)):
                        for k in range(10):
                            a0, a1 = 2 * math.pi * k / 10, 2 * math.pi * (k + 1) / 10; r_ = 0.36
                            P3 = [(cx + ux * (da + r_ * math.cos(a)) + nx * off, cy + uy * (da + r_ * math.cos(a)) + ny * off, G + zc + dz + r_ * math.sin(a)) for a in (None,)] if False else None
                            c3 = (cx + ux * da + nx * off, cy + uy * da + ny * off, G + zc + dz)
                            pa = (c3[0] + ux * r_ * math.cos(a0), c3[1] + uy * r_ * math.cos(a0), c3[2] + r_ * math.sin(a0)); pb = (c3[0] + ux * r_ * math.cos(a1), c3[1] + uy * r_ * math.cos(a1), c3[2] + r_ * math.sin(a1))
                            B.add(m_, [c3, pa, pb], [[0, 1, 2]])
                for ring in [pg.exterior]:
                    cs = list(ring.coords)
                    for (ax_, ay_), (bx_, by_) in zip(cs, cs[1:]):
                        L_ = math.hypot(bx_ - ax_, by_ - ay_)
                        if L_ < AR.get("minlen", 7.0): continue
                        ux, uy = (bx_ - ax_) / L_, (by_ - ay_) / L_; nx, ny = uy, -ux       # ring is CCW so (uy,-ux) points outward
                        nb = int((L_ - 1.0) // asp)
                        for k in range(nb):
                            t_ = (L_ - (nb - 1) * asp) / 2 + k * asp
                            _arch(sm_, ax_ + ux * t_, ay_ + uy * t_, ux, uy, nx, ny, aw + 0.7, ah + 0.35, 0.04)
                            _arch(am_, ax_ + ux * t_, ay_ + uy * t_, ux, uy, nx, ny, aw, ah, 0.07)
                            if AR.get("quatrefoil", True) and h - (ah + 0.15) >= 1.9: _quatre(am_, ax_ + ux * t_, ay_ + uy * t_, nx, ny, ux, uy, 0.15 + ah + (h - ah - 0.15) / 2, 0.07)
            bs = b.get("base")
            if bs:                                   # proud plinth (split-face block / limestone)
                bt, bti, bsz = _c_wall_mat(bs.get("wall", "precast"), key); bm_ = plain_mat("cp_base_%s_%d" % (key, i), bt, bti, 0.9, 0.0, bsz)
                for q in polys(p.buffer(0.04, join_style=2)):
                    wall_uv_quads(B, bm_, q.exterior, G - 0.4, G + bs["h"], G)
                    rim_ = q.difference(p)
                    for t in tris(rim_): B.add(bm_, [(x, y, G + bs["h"]) for x, y in t], [[0, 1, 2]])
            NOGRASS.append(p.buffer(0.5)); GWALL.extend((a[0], a[1], c[0], c[1], G) for a, c in zip(list(p.exterior.coords), list(p.exterior.coords)[1:]) if math.hypot(c[0] - a[0], c[1] - a[1]) > 5)
            RF = b.get("roof", {"type": "flat"}); rt = RF.get("type", "flat")
            rcol = plain_mat("cp_roof_%s_%d" % (key, i), RF.get("tex", ""), _hexlin(RF["color"]) if RF.get("color") else (0.55, 0.55, 0.53), 0.9, RF.get("metal", 0.0), 2.0) if (RF.get("color") or RF.get("tex")) else ROOF
            pp = b.get("parapet", 0.6 if rt == "flat" else 0.0)
            if rt == "flat":
                for t in tris(p): B.add(rcol, [(x, y, G + h - 0.05) for x, y in t], [[0, 1, 2]])
            elif rt == "hipgrid":                             # sloped roof of any plan (courtyards too): rises from every eave at "pitch" up to "rise"
                rise = RF.get("rise", 3.0); pitch = RF.get("pitch", 0.5); bnd = p.boundary; o_ = RF.get("overhang", 0.35)
                if RF.get("profile") == "dome":            # round drums: a dome cap of the drum's radius
                    rr_ = RF.get("radius", 10.0)
                    zr = lambda x, y: G + h + rise * math.sqrt(max(0.0, 1 - (1 - min(1.0, bnd.distance(Point(x, y)) / rr_)) ** 2))
                else:
                    zr = lambda x, y: G + h + min(rise, pitch * bnd.distance(Point(x, y)))
                cell = RF.get("cell", 1.5); x0_, y0_, x1_, y1_ = p.bounds
                for gx in range(int(math.floor(x0_ / cell)), int(math.ceil(x1_ / cell))):
                    for gy in range(int(math.floor(y0_ / cell)), int(math.ceil(y1_ / cell))):
                        c_ = sbox(gx * cell, gy * cell, (gx + 1) * cell, (gy + 1) * cell)
                        if not c_.intersects(p): continue
                        for q_ in polys(p.intersection(c_)):
                            for t in tris(q_): B.add(rcol, [(x, y, zr(x, y)) for x, y in t], [[0, 1, 2]])
                for ring in [p.exterior] + list(p.interiors):      # eaves: a short overhang skirt
                    cs = list(ring.coords)
                    for (ax_, ay_), (bx_, by_) in zip(cs, cs[1:]):
                        L_ = math.hypot(bx_ - ax_, by_ - ay_)
                        if L_ < 0.05: continue
                        nx_, ny_ = (by_ - ay_) / L_, -(bx_ - ax_) / L_
                        B.add(rcol, [(ax_, ay_, G + h), (bx_, by_, G + h), (bx_ + nx_ * o_, by_ + ny_ * o_, G + h - pitch * o_), (ax_ + nx_ * o_, ay_ + ny_ * o_, G + h - pitch * o_)], [[0, 1, 2, 3], [3, 2, 1, 0]])
            elif rt in ("barrel", "gable", "shed", "hip"):
                ax = RF.get("axis", (1, 0)); n_ = math.hypot(*ax); ax = (ax[0] / n_, ax[1] / n_); nv = (-ax[1], ax[0])
                c_ = p.centroid; pts = list(p.exterior.coords)
                ss = [((x - c_.x) * ax[0] + (y - c_.y) * ax[1]) for x, y in pts]; tt = [((x - c_.x) * nv[0] + (y - c_.y) * nv[1]) for x, y in pts]
                s0, s1, t0, t1 = min(ss), max(ss), min(tt), max(tt); hw = (t1 - t0) / 2; tm = (t0 + t1) / 2; rise = RF.get("rise", 2.0)
                def zf(t):
                    q_ = (t - tm) / hw
                    if rt == "barrel": return G + h + rise * math.sqrt(max(0.0, 1 - q_ * q_))
                    if rt == "shed": return G + h + rise * (q_ + 1) / 2
                    return G + h + rise * (1 - abs(q_))
                N_ = 16 if rt == "barrel" else 2
                ts = [t0 + (t1 - t0) * k / N_ for k in range(N_ + 1)] if rt != "gable" and rt != "hip" else [t0, tm, t1]
                PT = lambda s, t, z: (c_.x + ax[0] * s + nv[0] * t, c_.y + ax[1] * s + nv[1] * t, z)
                o_ = RF.get("overhang", 0.3 if rt != "barrel" else 0.15)
                for ta, tb in zip(ts, ts[1:]):
                    ea = -o_ if ta == t0 else 0; eb = o_ if tb == t1 else 0
                    if rt == "hip":
                        ins = hw * 0.9
                        B.add(rcol, [PT(s0 - o_, ta + ea, zf(ta) - (0.15 if ea else 0)), PT(s1 + o_, ta + ea, zf(ta) - (0.15 if ea else 0)), PT(s1 + o_ - (ins if tb == tm else 0), tb + eb, zf(tb)), PT(s0 - o_ + (ins if tb == tm else 0), tb + eb, zf(tb))], [[0, 1, 2, 3]])
                    else:
                        B.add(rcol, [PT(s0 - o_, ta + ea, zf(ta) - (0.15 if ea else 0)), PT(s1 + o_, ta + ea, zf(ta) - (0.15 if ea else 0)), PT(s1 + o_, tb + eb, zf(tb) - (0.15 if eb else 0)), PT(s0 - o_, tb + eb, zf(tb) - (0.15 if eb else 0))], [[0, 1, 2, 3]])
                if rt == "hip":
                    for se, sg_ in ((s0 - o_, 1), (s1 + o_, -1)):
                        B.add(rcol, [PT(se, t0 - o_, G + h - 0.15), PT(se, t1 + o_, G + h - 0.15), PT(se + sg_ * hw * 0.9, tm, G + h + rise)], [[0, 1, 2]])
                else:                                         # end walls up to the roof line
                    for se in (s0, s1):
                        prof = [PT(se, t, zf(t)) for t in ts]
                        for k in range(len(prof) - 1):
                            ua, ub = ts[k] - t0, ts[k + 1] - t0          # UVs in metres so the window grid carries on into the gable / arch
                            B.add(fm, [PT(se, ts[k], G + h), PT(se, ts[k + 1], G + h), prof[k + 1], prof[k]], [[0, 1, 2, 3]], [[(ua, h), (ub, h), (ub, prof[k + 1][2] - G), (ua, prof[k][2] - G)]])
            if pp > 0:                                        # parapet with a cap
                capm = plain_mat("cp_cap_%s_%d" % (key, i), "concrete_wall_008", _hexlin(b["cap"]) if b.get("cap") else (0.62, 0.6, 0.57), 0.8, 0.0, 3.0) if b.get("cap") else CAP
                rim = p.difference(p.buffer(-0.3))
                for q in polys(rim):
                    for t in tris(q): B.add(capm, [(x, y, G + h + pp) for x, y in t], [[0, 1, 2]])
                    for ring in [q.exterior] + list(q.interiors):
                        cs = list(ring.coords)
                        for (ax_, ay_), (bx_, by_) in zip(cs, cs[1:]):
                            B.add(fm if ring is q.exterior else capm, [(ax_, ay_, G + h), (bx_, by_, G + h), (bx_, by_, G + h + pp), (ax_, ay_, G + h + pp)], [[0, 1, 2, 3]], [[(0, h), (1, h), (1, h + pp), (0, h + pp)]])
            for _ in range(RF.get("rtu", 0)):                 # rooftop units
                inner = p.buffer(-3.0)
                if inner.is_empty: break
                for _try in range(20):
                    minx, miny, maxx, maxy = inner.bounds; cx_, cy_ = r.uniform(minx, maxx), r.uniform(miny, maxy)
                    if Point(cx_, cy_).within(inner): break
                w_, d_, hh = r.uniform(1.8, 4.0), r.uniform(1.4, 2.6), r.uniform(1.0, 1.9)
                _c_box(B, M_METAL, cx_, cy_, (1, 0), w_ / 2, d_ / 2, G + h - 0.05, G + h + hh)
    for e in C.get("entrances", []):                          # glass doors, a canopy on two posts
        nx_, ny_ = e["dir"]; n_ = math.hypot(nx_, ny_); nx_, ny_ = nx_ / n_, ny_ / n_; tu = (-ny_, nx_); w_ = e.get("w", 4.0); hd = e.get("h", 2.4)
        _c_box(B, M_GLASSD, e["x"] + nx_ * 0.02, e["y"] + ny_ * 0.02, tu, w_ / 2, 0.03, G, G + hd + 0.6)
        for k in range(int(w_ / 1.0) + 1):
            xx = e["x"] + tu[0] * (-w_ / 2 + k * w_ / int(w_ / 1.0)) + nx_ * 0.05; yy = e["y"] + tu[1] * (-w_ / 2 + k * w_ / int(w_ / 1.0)) + ny_ * 0.05
            _c_box(B, M_DARKM, xx, yy, tu, 0.03, 0.03, G, G + hd + 0.6)
        _c_box(B, M_DARKM, e["x"] + nx_ * 0.05, e["y"] + ny_ * 0.05, tu, w_ / 2, 0.04, G + hd - 0.05, G + hd + 0.05)
        cd = e.get("canopy", 0)
        if cd:
            cx_, cy_ = e["x"] + nx_ * cd / 2, e["y"] + ny_ * cd / 2
            _c_box(B, M_METAL, cx_, cy_, tu, w_ / 2 + 0.8, cd / 2, G + hd + 0.9, G + hd + 1.25)
            for sg in (-1, 1):
                px_, py_ = cx_ + nx_ * (cd / 2 - 0.3) + tu[0] * sg * (w_ / 2 + 0.5), cy_ + ny_ * (cd / 2 - 0.3) + tu[1] * sg * (w_ / 2 + 0.5)
                _cyl(M_METAL, px_, py_, 0.13, G, G + hd + 0.9, 10)
    if C.get("per_block_ground"): G = min(TZ(*_c_poly(b).centroid.coords[0]) for b in C["blocks"])
    for s in C.get("signs", []):                              # building lettering / monument signs (in-game names only)
        f_ = os.path.join(WORK, "photoreal", "assets", "field_numbers", "sign_%s_%d.png" % (key, shash(s["text"]) % 100000))
        if not os.path.exists(f_):
            im = _CI.new("RGBA", (2048, 256), (0, 0, 0, 0)); dr = _CD.Draw(im)
            try: fnt = _CF.truetype("/usr/share/fonts/truetype/dejavu/" + ("DejaVuSerif-Bold.ttf" if s.get("serif") else "DejaVuSans-Bold.ttf"), 150)
            except Exception: fnt = _CF.load_default()
            while dr.textlength(s["text"], font=fnt) > 1980 and fnt.size > 40: fnt = fnt.font_variant(size=fnt.size - 8)
            if s.get("bg"): dr.rectangle([0, 0, 2047, 255], fill=tuple(int(s["bg"][i:i + 2], 16) for i in (1, 3, 5)) + (255,))
            dr.text((1024, 128), s["text"], font=fnt, fill=tuple(int(s.get("fg", "#e8e8e8")[i:i + 2], 16) for i in (1, 3, 5)) + (255,), anchor="mm")
            im.save(f_)
        nx_, ny_ = s["dir"]; n_ = math.hypot(nx_, ny_); nx_, ny_ = nx_ / n_, ny_ / n_; tu = (-ny_, nx_)       # left-to-right for someone facing the wall
        hw, z0_ = s["w"] / 2, (TZ(s["x"], s["y"]) if C.get("per_block_ground") else G) + s.get("z", 3.0); x_, y_ = s["x"] + nx_ * 0.06, s["y"] + ny_ * 0.06; hh = s["w"] / 8
        m = bpy.data.materials.new("cp_sign_%s" % key); m.use_nodes = True; nt_ = m.node_tree
        tx = nt_.nodes.new("ShaderNodeTexImage"); tx.image = img(f_); b_ = nt_.nodes["Principled BSDF"]
        nt_.links.new(tx.outputs["Color"], b_.inputs["Base Color"]); nt_.links.new(tx.outputs["Alpha"], b_.inputs["Alpha"])
        SP.add(m, [(x_ - tu[0] * hw, y_ - tu[1] * hw, z0_), (x_ + tu[0] * hw, y_ + tu[1] * hw, z0_), (x_ + tu[0] * hw, y_ + tu[1] * hw, z0_ + hh), (x_ - tu[0] * hw, y_ - tu[1] * hw, z0_ + hh)],
               [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]])
    for pv in C.get("paving", []):                        # paved plazas and paths (plan polygons) draped on the ground
        _pp = Polygon(pv).buffer(0)
        if not _pp.is_empty: _flat(MAT_PLAZA, _pp, 0.11); NOGRASS.append(_pp)
    for fe in C.get("fences", []):                           # fences / walls / hedges: {"kind": fence | wall | hedge, "pts": [[x, y]...], "h"}
        kd = fe.get("kind", "fence"); hh_ = fe.get("h", {"fence": 2.2, "wall": 1.2, "hedge": 1.1}[kd]); pts_ = fe["pts"]
        mf = {"fence": plain_mat("cp_fence", "", (0.45, 0.47, 0.48), 0.5, 0.8, 1.0), "wall": plain_mat("cp_fwall", "concrete_wall_008", (0.7, 0.68, 0.64), 0.9, 0.0, 2.0),
              "hedge": plain_mat("cp_hedge", "grass_ground", (0.18, 0.4, 0.14), 0.95, 0.0, 1.5)}[kd]
        if kd == "fence": mf.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.35
        for (ax, ay), (bx, by) in zip(pts_, pts_[1:]):
            L_ = math.hypot(bx - ax, by - ay)
            if L_ < 0.2: continue
            if kd == "fence":
                nseg = max(1, int(L_ / 4)); 
                for k in range(nseg):
                    x0_, y0_ = ax + (bx - ax) * k / nseg, ay + (by - ay) * k / nseg; x1_, y1_ = ax + (bx - ax) * (k + 1) / nseg, ay + (by - ay) * (k + 1) / nseg
                    za, zb = TZ(x0_, y0_), TZ(x1_, y1_)
                    SP.add(mf, [(x0_, y0_, za + 0.05), (x1_, y1_, zb + 0.05), (x1_, y1_, zb + hh_), (x0_, y0_, za + hh_)], [[0, 1, 2, 3], [3, 2, 1, 0]])
                    _cyl(M_METAL, x0_, y0_, 0.04, za, za + hh_ + 0.05, 6)
            else:
                nseg = max(1, int(L_ / 6)); u_ = ((bx - ax) / L_, (by - ay) / L_); th = 0.15 if kd == "wall" else 0.4
                for k in range(nseg):
                    t0, t1 = k / nseg, (k + 1) / nseg; cxm, cym = ax + (bx - ax) * (t0 + t1) / 2, ay + (by - ay) * (t0 + t1) / 2; zz = TZ(cxm, cym)
                    _c_box(B, mf, cxm, cym, u_, L_ * (t1 - t0) / 2 + 0.02, th, zz - 0.3, zz + hh_)
    for fx, fy in C.get("flagpoles", []):
        z_ = TZ(fx, fy); _cyl(M_METAL, fx, fy, 0.06, z_, z_ + 10.5, 8); _cyl(CAP, fx, fy, 0.5, z_ - 0.1, z_ + 0.2, 12)
    B.done("campus_" + key, "buildings")


for C_ in CAMPUSES:
    if area.contains(Point(*C_["centre"])): build_campus(C_); print("campus", C_["key"], len(C_["blocks"]), "blocks")
