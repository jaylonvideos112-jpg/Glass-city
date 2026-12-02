"""Hand-built school campuses (owner, 2026-11-30: "I want all high schools built by hand"). Executed by
build_downtown.py after the sports section. One JSON per school in tools/photoreal/landmarks/*_campus.json, written
from a 0.12 m aerial (tools/photoreal/aerial_ref.py), full-density LiDAR (tools/photoreal/lidar_hag.py) and web
research. The OSM / county footprints a campus replaces are listed in "replaces_buildings" and skipped by the
general building loop.
Block keys: poly (plan metres) or circle [cx, cy, r]; holes; z0 (walls start this high: a raised roof drum);
open_holes (no walls round the holes, e.g. a ring roof over an arena bowl); h (wall top above ground); floor (storey height); wall (one of
WALLS' names or {"tex", "tint", "size"}); windows {"style": punched | ribbon | curtain | none, "bay", "u", "v", "shop" (glazed shopfront below gf), Block option "arcade" {w,h,spacing,trim,minlen}: arched openings on long walls.
"gf"}; base {"h", "wall"} (a proud split-face / stone plinth); parapet (m) and cap colour; roof {"type": flat |
barrel | gable | hip | shed, "rise", "axis": [ux, uy], "rtu": count, "color"}.
"per_block_ground": true puts each block on its own ground (big sites); "paving": [plan polygons or {"poly", "color"}]; "grounds": [{"poly", "kind": dirt|mulch|gravel}]; "rocks": [{"poly", "n", "size", "seed"}]; "pools": [{"poly"|"ellipse", "rim", "drop"}]; "cages": [{"centre", "r_out", "r_in", "sides", "h_out", "h_in"}]; "netyards": [{"poly", "h", "poles", "seed"}]; "vehicle_lots": [{"poly", "kind": overmark|fleet|trailer, "fill", "dir", "seed"}]; "lot_lights": [{"poly", "spacing"}]; block "joints": spacing (panel joints); block "merlons": {"h", "w", "gap", "wall"} battlements; block "docks": {"w", "h", "spacing", "minlen", "trailers", "z0" (sill height, default 1.2), "bumpers", "color"} on walls along "outline" (plan polygons); "gateways": [{"a", "b", "h"}]; "props": {"lamp", "bench", "can": spacing m} along paved walks; block "bands": [z, ...] limestone belt courses (negative = down from the top); roof "glazed": true, "ribs": spacing (glasshouse); roof "mottle": [hex colours], "tile": m (multicolour glazed tile); arcade "z": base height; "roses": [{"x", "y", "dir", "z", "r"}] rose windows; "porticos": [{"x", "y", "dir", "w", "depth", "h", "n", "rise"}] columned entrance porticos; "statues": [{"x", "y", "dir", "kind": cat|bear, "scale"}] (original generic forms only); "fences": [{"kind": fence|wall|hedge, "pts", "h"}]; "site": optional plan polygon of the school's cleared grounds (general buildings inside are skipped); "replaces_replicas": older hand-made replica keys this campus stands in for (photoreal build only). Other keys: entrances [{"x", "y", "dir": [nx, ny] (outward), "w", "h", "canopy": depth}], signs [{"text", "x", "y",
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


CAMPUS_PROPS = []


def _mottle_mat(name, cols, tile=0.35):
    """glazed clay tile roof in a random mix of colours (Plateresque tile): Voronoi cells about one tile across, each picks a colour"""
    m = bpy.data.materials.new(name); m.use_nodes = True; N, Lk = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 1.0 / tile
    Lk.new(tc.outputs["Object"], vo.inputs["Vector"]); sep = N.new("ShaderNodeSeparateColor"); Lk.new(vo.outputs["Color"], sep.inputs["Color"])
    cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.interpolation = "CONSTANT"; E = cr.color_ramp.elements
    while len(E) < len(cols): E.new(0.5)
    for k, c in enumerate(cols): E[k].position = k / len(cols); E[k].color = (*_hexlin(c), 1)
    Lk.new(sep.outputs[0], cr.inputs["Fac"]); Lk.new(cr.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.45
    return m


def _trailer(B, cx, cy, d, rng_):
    """a 53 ft semi trailer standing on its landing legs; d = unit vector from the dock door out along the trailer"""
    m_ = plain_mat("cp_trailer_%d" % rng_.randint(0, 3), "", [(0.9, 0.9, 0.88), (0.85, 0.86, 0.87), (0.78, 0.8, 0.82), (0.9, 0.88, 0.84)][rng_.randint(0, 3)], 0.5, 0.2, 2.0)
    mw = plain_mat("cp_tyre", "", (0.02, 0.02, 0.02), 0.9, 0.0, 1.0); zg = TZ(cx, cy); u = (d[0], d[1]); v = (-d[1], d[0])
    _c_box(B, m_, cx, cy, u, 8.0, 1.3, zg + 1.25, zg + 4.05)
    _c_box(B, mw, cx - u[0] * 3.0, cy - u[1] * 3.0, u, 1.6, 1.25, zg, zg + 1.25)          # tandem wheels near the dock
    _c_box(B, mw, cx + u[0] * 4.5, cy + u[1] * 4.5, u, 0.15, 1.0, zg, zg + 1.25)          # landing legs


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
                            curtain=(st == "curtain"), shop=bool(W_.get("shop")), win_u=u_, win_v=v_)
        for p in polys(pg):
            zb_ = G + b["z0"] if b.get("z0") else G - 0.4          # "z0": walls start above the ground (a raised roof drum)
            for ring in [p.exterior] + ([] if b.get("open_holes") else list(p.interiors)):   # "open_holes": no walls round the holes
                wall_uv_quads(B, fm, ring, zb_, G + h, G)
            for bz in b.get("bands", []):                      # limestone belt courses / water table round the walls
                mbd = plain_mat("cp_band", "concrete_wall_008", tuple(b.get("band_tint", (0.92, 0.86, 0.74))), 0.85, 0.0, 1.5)
                csb = list(pg.exterior.coords); z0b = G + (bz if bz >= 0 else h + bz); z1b = z0b + 0.32
                for (ax_, ay_), (bx_, by_) in zip(csb, csb[1:]):
                    L_ = math.hypot(bx_ - ax_, by_ - ay_)
                    if L_ < 0.05: continue
                    nx_, ny_ = (by_ - ay_) / L_ * 0.06, -(bx_ - ax_) / L_ * 0.06
                    B.add(mbd, [(ax_ + nx_, ay_ + ny_, z0b), (bx_ + nx_, by_ + ny_, z0b), (bx_ + nx_, by_ + ny_, z1b), (ax_ + nx_, ay_ + ny_, z1b)], [[3, 2, 1, 0]])
                    B.add(mbd, [(ax_, ay_, z1b), (bx_, by_, z1b), (bx_ + nx_, by_ + ny_, z1b), (ax_ + nx_, ay_ + ny_, z1b)], [[0, 1, 2, 3]])
            MR = b.get("merlons")                             # battlemented parapet: merlons along the wall head, raised above the parapet
            if MR:
                mmr = plain_mat("cp_merlon_%s_%d" % (key, i), *(_c_wall_mat(MR.get("wall", b.get("wall")), key)[:2]), 0.9, 0.0, 2.0)
                ztop = G + h + b.get("parapet", 0.0)
                for (ax_, ay_), (bx_, by_) in zip(list(pg.exterior.coords), list(pg.exterior.coords)[1:]):
                    L_ = math.hypot(bx_ - ax_, by_ - ay_)
                    if L_ < 1.5: continue
                    ux, uy = (bx_ - ax_) / L_, (by_ - ay_) / L_; pit = MR.get("w", 0.6) + MR.get("gap", 0.6); n_ = int(L_ / pit)
                    for k in range(n_):
                        t_ = (L_ - n_ * pit) / 2 + k * pit + MR.get("w", 0.6) / 2
                        _c_box(B, mmr, ax_ + ux * t_ + uy * 0.15, ay_ + uy * t_ - ux * 0.15, (ux, uy), MR.get("w", 0.6) / 2, 0.2, ztop - 0.05, ztop + MR.get("h", 0.9))
            JS = b.get("joints")                              # precast / panel joints: thin dark vertical lines every JS metres
            if JS:
                mj = plain_mat("cp_joint", "", (0.25, 0.24, 0.22), 0.9, 0.0, 1.0)
                for (ax_, ay_), (bx_, by_) in zip(list(pg.exterior.coords), list(pg.exterior.coords)[1:]):
                    L_ = math.hypot(bx_ - ax_, by_ - ay_)
                    if L_ < JS: continue
                    ux, uy = (bx_ - ax_) / L_, (by_ - ay_) / L_; nx, ny = uy * 0.03, -ux * 0.03
                    for k in range(1, int(L_ / JS)):
                        cx, cy = ax_ + ux * k * JS + nx, ay_ + uy * k * JS + ny
                        B.add(mj, [(cx - ux * 0.03, cy - uy * 0.03, G + 3.0), (cx + ux * 0.03, cy + uy * 0.03, G + 3.0), (cx + ux * 0.03, cy + uy * 0.03, G + h), (cx - ux * 0.03, cy - uy * 0.03, G + h)], [[3, 2, 1, 0]])
            DK = b.get("docks")                               # truck docks on the outer walls: dark roll-up doors with bumpers, a trailer backed into some
            if DK:
                if "_OUTL" not in C: C["_OUTL"] = unary_union([Polygon(o).buffer(0) for o in C.get("outline", [])]).boundary if C.get("outline") else None
                mdoor = plain_mat("cp_dock", "", _hexlin(DK.get("color", "#4a5058")), 0.6, 0.3, 1.0); mbump = plain_mat("cp_bump", "", (0.02, 0.02, 0.02), 0.9, 0.0, 1.0)
                rngd = random.Random(i * 7 + 3)
                for (ax_, ay_), (bx_, by_) in zip(list(pg.exterior.coords), list(pg.exterior.coords)[1:]):
                    L_ = math.hypot(bx_ - ax_, by_ - ay_)
                    if L_ < DK.get("minlen", 20): continue
                    if C["_OUTL"] is not None and C["_OUTL"].distance(Point((ax_ + bx_) / 2, (ay_ + by_) / 2)) > 1.5: continue
                    ux, uy = (bx_ - ax_) / L_, (by_ - ay_) / L_; nx, ny = uy, -ux
                    nd = int((L_ - 6) // DK.get("spacing", 4.2))
                    for k in range(nd):
                        t_ = (L_ - (nd - 1) * DK.get("spacing", 4.2)) / 2 + k * DK.get("spacing", 4.2); cx, cy = ax_ + ux * t_, ay_ + uy * t_; hw_ = DK.get("w", 3.0) / 2; z0d = G + DK.get("z0", 1.2)
                        B.add(mdoor, [(cx - ux * hw_ + nx * 0.05, cy - uy * hw_ + ny * 0.05, z0d), (cx + ux * hw_ + nx * 0.05, cy + uy * hw_ + ny * 0.05, z0d), (cx + ux * hw_ + nx * 0.05, cy + uy * hw_ + ny * 0.05, z0d + DK.get("h", 3.0)), (cx - ux * hw_ + nx * 0.05, cy - uy * hw_ + ny * 0.05, z0d + DK.get("h", 3.0))], [[3, 2, 1, 0]])
                        if DK.get("bumpers", True):
                            for sg in (-1, 1): _c_box(B, mbump, cx + ux * sg * (hw_ + 0.25) + nx * 0.2, cy + uy * sg * (hw_ + 0.25) + ny * 0.2, (ux, uy), 0.15, 0.2, z0d - 0.3, z0d + 0.4)
                        if rngd.random() < DK.get("trailers", 0.35): _trailer(B, cx + nx * 8.4, cy + ny * 8.4, (nx, ny), rngd)
            AR = b.get("arcade")                              # Moorish / WPA arched openings: dark arched panels with a pale surround, spaced along the long walls
            if AR:
                am_ = plain_mat("cp_arc_%s_%d" % (key, i), "", _hexlin(AR["fill"]) if AR.get("fill") else (0.04, 0.05, 0.06), 0.25 if not AR.get("fill") else 0.5, 0.0, 2.0); sm_ = plain_mat("cp_arcs_%s_%d" % (key, i), "", _hexlin(AR.get("trim", "#e8dcc0")), 0.9, 0.0, 2.0)
                aw, ah, asp = AR.get("w", 2.2), min(AR.get("h", 3.4), h - 0.8 - AR.get("z", 0.0)), AR.get("spacing", 4.4); az_ = AR.get("z", 0.0)
                def _arch(m_, cx, cy, ux, uy, nx, ny, w_, h_, off):
                    pts = [(-w_ / 2, 0.0)] + [(-w_ / 2, h_ - w_ / 2)] + [(math.cos(math.pi - math.pi * k / 8) * w_ / 2, h_ - w_ / 2 + math.sin(math.pi * k / 8) * w_ / 2) for k in range(1, 8)] + [(w_ / 2, h_ - w_ / 2), (w_ / 2, 0.0)]
                    P3 = [(cx + ux * a + nx * off, cy + uy * a + ny * off, G + 0.15 + az_ + z) for a, z in pts]
                    for k in range(1, len(P3) - 1): B.add(m_, [P3[0], P3[k], P3[k + 1]], [[0, 1, 2]])
                QS = AR.get("qs", 1.0)
                def _quatre(m_, cx, cy, nx, ny, ux, uy, zc, off):      # four-lobed (quatrefoil) medallion; "qs" scales it (a rose window at qs 4+)
                    for da, dz in ((0.34 * QS, 0), (-0.34 * QS, 0), (0, 0.34 * QS), (0, -0.34 * QS)):
                        for k in range(10):
                            a0, a1 = 2 * math.pi * k / 10, 2 * math.pi * (k + 1) / 10; r_ = 0.36 * QS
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
                            if AR.get("quatrefoil", True) and h - (az_ + ah + 0.15) >= 1.9: _quatre(sm_, ax_ + ux * t_, ay_ + uy * t_, nx, ny, ux, uy, az_ + 0.15 + ah + (h - az_ - ah - 0.15) / 2, 0.07)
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
            if RF.get("mottle"): rcol = _mottle_mat("cp_mottle_%s_%d" % (key, i), RF["mottle"], RF.get("tile", 0.35))
            if RF.get("glazed"): rcol = glass("cp_rglass_%s_%d" % (key, i), (0.08, 0.11, 0.11), 0.05)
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
                band = p                                         # the slope band; the flat top inside the rise contour is one exact polygon (no zigzag where the slope stops)
                if RF.get("profile") != "dome" and pitch > 0:
                    top_ = p.buffer(-rise / pitch, join_style=2)
                    if not top_.is_empty:
                        band = p.difference(top_)
                        def _bz(x, y, _b=bnd): return G + h if _b.distance(Point(x, y)) < 0.02 else G + h + rise
                        for q_ in polys(band):                   # the band between the eave and the mitred rise contour: planar facets, no grid
                            for t in tris(q_):
                                t = list(t)[:3]
                                if (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0]) < 0: t = [t[0], t[2], t[1]]
                                B.add(rcol, [(x, y, _bz(x, y)) for x, y in t], [[0, 1, 2]])
                        band = None
                        for q_ in polys(top_):
                            for t in tris(q_):
                                t = list(t)[:3]
                                if (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0]) < 0: t = [t[0], t[2], t[1]]
                                B.add(rcol, [(x, y, G + h + rise) for x, y in t], [[0, 1, 2]])
                for gx in (range(int(math.floor(x0_ / cell)), int(math.ceil(x1_ / cell))) if band is not None else ()):
                    for gy in range(int(math.floor(y0_ / cell)), int(math.ceil(y1_ / cell))):
                        c_ = sbox(gx * cell, gy * cell, (gx + 1) * cell, (gy + 1) * cell)
                        if not c_.intersects(band): continue
                        for q_ in polys(band.intersection(c_)):
                            for t in tris(q_):
                                t = list(t)[:3]
                                if (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0]) < 0: t = [t[0], t[2], t[1]]   # every facet faces up (mixed winding made dark teeth at the eaves)
                                B.add(rcol, [(x, y, zr(x, y)) for x, y in t], [[0, 1, 2]])
                from shapely.geometry.polygon import orient as _orient
                for ring in [_orient(p, 1.0).exterior]:      # eaves: a short overhang skirt (CCW, so the skirt leans outward)
                    cs = list(ring.coords)
                    for (ax_, ay_), (bx_, by_) in zip(cs, cs[1:]):
                        L_ = math.hypot(bx_ - ax_, by_ - ay_)
                        if L_ < 0.05: continue
                        nx_, ny_ = (by_ - ay_) / L_, -(bx_ - ax_) / L_
                        B.add(rcol, [(ax_, ay_, G + h), (bx_, by_, G + h), (bx_ + nx_ * o_, by_ + ny_ * o_, G + h - min(pitch, 0.6) * o_), (ax_ + nx_ * o_, ay_ + ny_ * o_, G + h - min(pitch, 0.6) * o_)], [[0, 1, 2, 3], [3, 2, 1, 0]])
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
                if RF.get("ribs"):                            # glasshouse frame: white ribs over the roof, and along the eaves
                    mrib = plain_mat("cp_rib", "", _hexlin(RF.get("rib_color", "#f0f0ea")), 0.5, 0.2, 1.0); spn = RF["ribs"]
                    nr = max(2, int((s1 - s0) / spn))
                    for k in range(nr + 1):
                        sr = s0 + (s1 - s0) * k / nr
                        for ta, tb in zip(ts, ts[1:]):
                            B.add(mrib, [PT(sr - 0.05, ta, zf(ta) + 0.04), PT(sr + 0.05, ta, zf(ta) + 0.04), PT(sr + 0.05, tb, zf(tb) + 0.04), PT(sr - 0.05, tb, zf(tb) + 0.04)], [[0, 1, 2, 3]])
                    for tr in (ts[0], ts[len(ts) // 2], ts[-1]):
                        B.add(mrib, [PT(s0, tr - 0.06, zf(tr) + 0.05), PT(s1, tr - 0.06, zf(tr) + 0.05), PT(s1, tr + 0.06, zf(tr) + 0.05), PT(s0, tr + 0.06, zf(tr) + 0.05)], [[0, 1, 2, 3]])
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
    def _pool_poly(po):
        if "ellipse" in po:
            ex, ey, erx, ery, ed = po["ellipse"]; ca, sa = math.cos(math.radians(ed)), math.sin(math.radians(ed))
            return Polygon([(ex + erx * math.cos(t) * ca - ery * math.sin(t) * sa, ey + erx * math.cos(t) * sa + ery * math.sin(t) * ca) for t in [2 * math.pi * k / 28 for k in range(28)]])
        return Polygon(po["poly"]).buffer(0)
    POOLU = unary_union([_pool_poly(po).buffer(po.get("rim", 0.4)) for po in C.get("pools", [])]) if C.get("pools") else Polygon()
    for pv in C.get("paving", []):                        # paved plazas and paths (plan polygons, or {"poly", "color"}) draped on the ground
        _pc = None; _pdz = None
        if isinstance(pv, dict): _pc = pv.get("color"); _pdz = pv.get("dz"); pv = pv["poly"]
        _pp = Polygon(pv).buffer(0).difference(POOLU)
        if not _pp.is_empty: _flat(plain_mat("cp_pave_%s" % _pc.strip("#"), "concrete_pavement", _hexlin(_pc), 0.75, 0.0, 2.0) if _pc else MAT_PLAZA, _pp, _pdz or (0.115 if _pc else 0.11)); NOGRASS.append(_pp)
    _GK = {"dirt": ("coast_sand_01", (0.62, 0.48, 0.34), 3.0), "mulch": ("coast_sand_01", (0.32, 0.2, 0.12), 1.5), "gravel": ("concrete_pavement", (0.72, 0.68, 0.6), 1.2)}
    for gd in C.get("grounds", []):                         # bare exhibit ground: {"poly", "kind": dirt | mulch | gravel}
        _gp = Polygon(gd["poly"]).buffer(0).difference(unary_union([Polygon(pv["poly"] if isinstance(pv, dict) else pv).buffer(0) for pv in C.get("paving", [])]) if C.get("paving") else Polygon())
        _gp = _gp.difference(POOLU)
        if _gp.is_empty: continue
        _t, _ti, _sz = _GK[gd.get("kind", "dirt")]
        _flat(plain_mat("cp_gnd_%s" % gd.get("kind", "dirt"), _t, _ti, 0.95, 0.0, _sz), _gp, 0.1); NOGRASS.append(_gp)
    def _blob(m_, cx, cy, z0, rx, ry, rz, rng_, ang=0.0, nu=9, nv=6, rough=0.22):
        """a lumpy boulder (or a carved body part): a noisy ellipsoid, flattened at the bottom"""
        ca, sa = math.cos(ang), math.sin(ang); nz = [[1 + rng_.uniform(-rough, rough) for _ in range(nu)] for _ in range(nv + 1)]
        V = []
        for j in range(nv + 1):
            ph = -0.25 * math.pi + 0.75 * math.pi * j / nv
            for k in range(nu):
                th = 2 * math.pi * k / nu; f_ = nz[j][k] if 0 < j < nv else 1.0
                lx, ly = rx * math.cos(ph) * math.cos(th) * f_, ry * math.cos(ph) * math.sin(th) * f_
                V.append((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca, z0 + rz * (math.sin(ph) + 0.7071) * f_))
        F = [[j * nu + k, j * nu + (k + 1) % nu, (j + 1) * nu + (k + 1) % nu, (j + 1) * nu + k] for j in range(nv) for k in range(nu)]
        F.append([k for k in range(nu)][::-1])
        B.add(m_, V, F)
    MROCK = plain_mat("cp_rock", "concrete_wall_008", (0.66, 0.6, 0.52), 0.95, 0.0, 1.5)
    for rk in C.get("rocks", []):                           # rockwork / boulders scattered in exhibit yards: {"poly", "n", "size": [min, max], "seed"}
        _rp = Polygon(rk["poly"]).buffer(0); rng_ = random.Random(rk.get("seed", 7)); x0_, y0_, x1_, y1_ = _rp.bounds; got = 0
        for _try in range(rk.get("n", 6) * 30):
            if got >= rk.get("n", 6): break
            px_, py_ = rng_.uniform(x0_, x1_), rng_.uniform(y0_, y1_)
            if not _rp.contains(Point(px_, py_)): continue
            s_ = rng_.uniform(*rk.get("size", [0.6, 2.0])); _blob(MROCK, px_, py_, TZ(px_, py_) - 0.25 * s_, s_ * rng_.uniform(0.9, 1.4), s_, s_ * rng_.uniform(0.5, 0.9), rng_, rng_.uniform(0, 6.3), 13, 8, 0.18); got += 1
    MPOOLR = plain_mat("cp_pool_rim", "large_sandstone_blocks", (0.8, 0.76, 0.68), 0.9, 0.0, 1.2)
    for po in C.get("pools", []):                           # exhibit pools, ponds, the reflecting pool: {"poly" | "ellipse": [cx, cy, rx, ry, deg], "rim": 0.4, "drop": 0.35}
        _pp = _pool_poly(po)
        zw = min(TZ(x, y) for x, y in _pp.exterior.coords) - po.get("drop", 0.35)
        if po.get("rim", 0.4): zw = max(TZ(x, y) for x, y in _pp.exterior.coords) + 0.2        # formal pools: water held up inside a raised stone coping (clear of plazas)
        for t in tris(_pp): B.add(MAT_WATER, [(x, y, zw) for x, y in t], [[0, 1, 2]])
        cs = list(shapely.geometry.polygon.orient(_pp, 1.0).exterior.coords)
        for (ax_, ay_), (bx_, by_) in zip(cs, cs[1:]):          # the bank / pool wall down to the water
            B.add(MPOOLR if po.get("rim", 0.4) else MROCK, [(ax_, ay_, zw - 0.3), (bx_, by_, zw - 0.3), (bx_, by_, max(zw, TZ(bx_, by_)) + (0.25 if po.get("rim", 0.4) else 0.12)), (ax_, ay_, max(zw, TZ(ax_, ay_)) + (0.25 if po.get("rim", 0.4) else 0.12))], [[3, 2, 1, 0]])
        if po.get("rim", 0.4):
            _rr = _pp.buffer(po.get("rim", 0.4)).difference(_pp); zc_ = zw + 0.25
            for t in tris(_rr): B.add(MPOOLR, [(x, y, zc_) for x, y in t], [[0, 1, 2]])
            for (ax_, ay_), (bx_, by_) in zip(list(_rr.exterior.coords), list(_rr.exterior.coords)[1:]):
                B.add(MPOOLR, [(ax_, ay_, TZ(ax_, ay_) - 0.1), (bx_, by_, TZ(bx_, by_) - 0.1), (bx_, by_, zc_), (ax_, ay_, zc_)], [[0, 1, 2, 3], [3, 2, 1, 0]])
        else:
            rng_ = random.Random(int(abs(zw) * 100))
            for (ax_, ay_), (bx_, by_) in zip(cs[::2], cs[2::2]): s_ = rng_.uniform(0.4, 0.9); _blob(MROCK, ax_, ay_, TZ(ax_, ay_) - 0.3, s_ * 1.3, s_, s_ * 0.6, rng_, rng_.uniform(0, 6))
        NOGRASS.append(_pp.buffer(0.5))
    for cg in C.get("cages", []):                           # round walk-through aviary (the Pheasantry): wire pens in a ring round an open hub
        cx_, cy_ = cg["centre"]; ro, ri, nsd = cg.get("r_out", 11.5), cg.get("r_in", 4.0), cg.get("sides", 12); zg = TZ(cx_, cy_); ho, hi_ = cg.get("h_out", 3.2), cg.get("h_in", 4.6)
        mesh_ = plain_mat("cp_cagemesh", "", (0.12, 0.13, 0.12), 0.9, 0.3, 1.0); mesh_.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.3
        mstn = plain_mat("cp_cagestone", "large_sandstone_blocks", (0.78, 0.72, 0.62), 0.9, 0.0, 1.2)
        ang = [2 * math.pi * k / nsd + math.radians(cg.get("rot", 0)) for k in range(nsd)]
        PO = [(cx_ + ro * math.cos(a), cy_ + ro * math.sin(a)) for a in ang]; PI = [(cx_ + ri * math.cos(a), cy_ + ri * math.sin(a)) for a in ang]
        for k in range(nsd):
            a_, b_ = PO[k], PO[(k + 1) % nsd]; ia, ib = PI[k], PI[(k + 1) % nsd]
            B.add(mstn, [(a_[0], a_[1], zg - 0.3), (b_[0], b_[1], zg - 0.3), (b_[0], b_[1], zg + 0.8), (a_[0], a_[1], zg + 0.8)], [[0, 1, 2, 3]])     # stone kerb
            B.add(mesh_, [(a_[0], a_[1], zg + 0.8), (b_[0], b_[1], zg + 0.8), (b_[0], b_[1], zg + ho), (a_[0], a_[1], zg + ho)], [[0, 1, 2, 3], [3, 2, 1, 0]])
            B.add(mesh_, [(ia[0], ia[1], zg + 0.8), (ib[0], ib[1], zg + 0.8), (ib[0], ib[1], zg + hi_), (ia[0], ia[1], zg + hi_)], [[0, 1, 2, 3], [3, 2, 1, 0]])
            B.add(mesh_, [(a_[0], a_[1], zg + ho), (b_[0], b_[1], zg + ho), (ib[0], ib[1], zg + hi_), (ia[0], ia[1], zg + hi_)], [[0, 1, 2, 3], [3, 2, 1, 0]])   # wire roof sloping up to the hub
            B.add(mesh_, [(a_[0], a_[1], zg + 0.8), (ia[0], ia[1], zg + 0.8), (ia[0], ia[1], zg + hi_), (a_[0], a_[1], zg + ho)], [[0, 1, 2, 3], [3, 2, 1, 0]])  # radial partition
            _cyl(M_METAL, a_[0], a_[1], 0.07, zg, zg + ho + 0.05, 6); _cyl(M_METAL, ia[0], ia[1], 0.07, zg, zg + hi_ + 0.05, 6)
            for t_ in (0.33, 0.66):                                                   # rafters
                rx_, ry_ = a_[0] + (ia[0] - a_[0]) * t_, a_[1] + (ia[1] - a_[1]) * t_
        _flat(MAT_PLAZA, Point(cx_, cy_).buffer(ri - 0.1, 24), 0.12); _flat(plain_mat("cp_gnd_mulch", "coast_sand_01", (0.32, 0.2, 0.12), 0.95, 0.0, 1.5), Point(cx_, cy_).buffer(ro).difference(Point(cx_, cy_).buffer(ri)), 0.1)
        NOGRASS.append(Point(cx_, cy_).buffer(ro + 0.3))
    for ro in C.get("roses", []):                           # rose windows: pale stone ring, dark glass, eight tracery spokes; {"x", "y", "dir": outward, "z", "r"}
        nx_, ny_ = ro["dir"]; ux, uy = -ny_, nx_; zc = TZ(ro["x"], ro["y"]) + ro["z"] if not C.get("per_block_ground") else TZ(ro["x"] - nx_ * 3, ro["y"] - ny_ * 3) + ro["z"]; R_ = ro["r"]
        mring = plain_mat("cp_rosering", "concrete_wall_008", (0.98, 0.92, 0.8), 0.8, 0.0, 1.0); mgl = plain_mat("cp_roseglass", "", (0.05, 0.07, 0.12), 0.15, 0.0, 1.0)
        def disc(m_, r_, off, n=32):
            c3 = (ro["x"] + nx_ * off, ro["y"] + ny_ * off, zc)
            for k in range(n):
                a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
                B.add(m_, [c3, (c3[0] + ux * r_ * math.cos(a0), c3[1] + uy * r_ * math.cos(a0), zc + r_ * math.sin(a0)), (c3[0] + ux * r_ * math.cos(a1), c3[1] + uy * r_ * math.cos(a1), zc + r_ * math.sin(a1))], [[0, 1, 2]])
        disc(mring, R_ + 0.5, 0.05); disc(mgl, R_, 0.09); disc(mring, R_ * 0.22, 0.13, 16)
        for k in range(8):
            a_ = math.pi * k / 4; ca, sa = math.cos(a_), math.sin(a_); w_ = 0.09
            P4 = [(ro["x"] + nx_ * 0.12 + ux * (ca * r1 - sa * ww), ro["y"] + ny_ * 0.12 + uy * (ca * r1 - sa * ww), zc + sa * r1 + ca * ww) for r1, ww in ((0, -w_), (R_, -w_), (R_, w_), (0, w_))]
            B.add(mring, P4, [[0, 1, 2, 3]])
    for pt in C.get("porticos", []):                        # classical entrance porticos: white columns, entablature, pediment; {"x", "y", "dir" (out), "w", "depth", "h", "n"}
        nx_, ny_ = pt["dir"]; ux, uy = -ny_, nx_; w_, d_, hh_, n_ = pt.get("w", 12), pt.get("depth", 4), pt.get("h", 8), pt.get("n", 4)
        zg = TZ(pt["x"] + nx_ * d_, pt["y"] + ny_ * d_); mw_ = plain_mat("cp_portico", pt.get("tex", "white_stucco"), tuple(pt.get("tint", (0.98, 0.97, 0.94))), 0.6, 0.0, 2.0)
        for k in range(n_):
            t_ = -w_ / 2 + 0.6 + (w_ - 1.2) * k / max(1, n_ - 1); cx, cy = pt["x"] + ux * t_ + nx_ * (d_ - 0.6), pt["y"] + uy * t_ + ny_ * (d_ - 0.6)
            cr_ = pt.get("col_r", 0.36)
            _c_box(B, mw_, cx, cy, (ux, uy), cr_ * 1.25, cr_ * 1.25, zg - 0.3, zg + 0.5)                      # plinth
            _cyl(mw_, cx, cy, cr_, zg + 0.5, zg + hh_ - 0.9, 20)
            if pt.get("ionic"):                                                                            # Ionic capital: volute block + abacus
                _c_box(B, mw_, cx, cy, (ux, uy), cr_ * 1.55, cr_ * 1.05, zg + hh_ - 1.25, zg + hh_ - 1.0)
                _c_box(B, mw_, cx, cy, (ux, uy), cr_ * 1.3, cr_ * 1.3, zg + hh_ - 1.0, zg + hh_ - 0.9)
                for sg in (-1, 1): _cyl(mw_, cx + ux * sg * cr_ * 1.45, cy + uy * sg * cr_ * 1.45, cr_ * 0.38, zg + hh_ - 1.35, zg + hh_ - 1.0, 10)
        mx, my = pt["x"] + nx_ * d_ / 2, pt["y"] + ny_ * d_ / 2
        _c_box(B, mw_, mx, my, (ux, uy), w_ / 2, d_ / 2, zg + hh_ - 0.9, zg + hh_)                       # entablature
        _c_box(B, mw_, mx, my, (ux, uy), w_ / 2, d_ / 2, zg - 0.3, zg + 0.25)                            # porch floor / steps
        ST = pt.get("stairs")                                 # a grand staircase down from the porch: {"n", "rise", "tread", "w"}
        if ST:
            for k in range(1, ST.get("n", 8) + 1):
                ztop = zg + 0.25 - k * ST.get("rise", 0.16); dd = d_ + k * ST.get("tread", 0.36)
                sx_, sy_ = pt["x"] + nx_ * (dd - ST.get("tread", 0.36) / 2), pt["y"] + ny_ * (dd - ST.get("tread", 0.36) / 2)
                _c_box(B, mw_, sx_, sy_, (ux, uy), ST.get("w", w_) / 2, ST.get("tread", 0.36) / 2 + 0.01, ztop - 0.6, ztop)
        fx, fy = pt["x"] + nx_ * d_, pt["y"] + ny_ * d_; rp = pt.get("rise", w_ * 0.2)
        for sx_, sy_, sg in ((fx, fy, 1), (pt["x"], pt["y"], -1)):
            P3 = [(sx_ - ux * w_ / 2, sy_ - uy * w_ / 2, zg + hh_), (sx_ + ux * w_ / 2, sy_ + uy * w_ / 2, zg + hh_), (sx_, sy_, zg + hh_ + rp)]
            B.add(mw_, P3, [[0, 1, 2], [2, 1, 0]])
        mr_ = plain_mat("cp_portroof", "grey_roof_01", (0.5, 0.5, 0.5), 0.8, 0.0, 2.0)
        for sg in (-1, 1):
            B.add(mr_, [(pt["x"] + ux * sg * w_ / 2, pt["y"] + uy * sg * w_ / 2, zg + hh_), (fx + ux * sg * w_ / 2, fy + uy * sg * w_ / 2, zg + hh_), (fx, fy, zg + hh_ + rp), (pt["x"], pt["y"], zg + hh_ + rp)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    for gw in C.get("gateways", []):                        # entrance gateways: stone piers either side, a lintel across, red tile caps; {"a", "b", "h"}
        (ax_, ay_), (bx_, by_) = gw["a"], gw["b"]; L_ = math.hypot(bx_ - ax_, by_ - ay_); u_ = ((bx_ - ax_) / L_, (by_ - ay_) / L_); hh_ = gw.get("h", 5.5)
        mst = plain_mat("cp_gatestone", "concrete_wall_008", (0.95, 0.88, 0.76), 0.85, 0.0, 1.5); mtl = plain_mat("cp_gatetile", "", _hexlin("#9a4a30"), 0.7, 0.0, 1.0)
        zg = min(TZ(ax_, ay_), TZ(bx_, by_))
        for (px_, py_), sg in (((ax_, ay_), -1), ((bx_, by_), 1)):
            qx, qy = px_ + u_[0] * sg * 0.9, py_ + u_[1] * sg * 0.9
            _c_box(B, mst, qx, qy, u_, 0.9, 0.9, zg - 0.3, zg + hh_)
            _c_box(B, mtl, qx, qy, u_, 1.1, 1.1, zg + hh_, zg + hh_ + 0.25)
        mx, my = (ax_ + bx_) / 2, (ay_ + by_) / 2
        _c_box(B, mst, mx, my, u_, L_ / 2 + 0.05, 0.6, zg + hh_ - 1.3, zg + hh_ - 0.2)
        _c_box(B, mtl, mx, my, u_, L_ / 2 + 0.3, 0.75, zg + hh_ - 0.2, zg + hh_ + 0.05)
        mgate = plain_mat("cp_gateiron", "", (0.06, 0.06, 0.06), 0.5, 0.8, 1.0)
        nb_ = int(L_ / 0.15)
        for k in range(1, nb_):
            x_, y_ = ax_ + u_[0] * L_ * k / nb_, ay_ + u_[1] * L_ * k / nb_
            if k % 3 == 0: _cyl(mgate, x_, y_, 0.02, zg, zg + 2.4, 4)
        _c_box(B, mgate, mx, my, u_, L_ / 2, 0.03, zg + 2.3, zg + 2.4); _c_box(B, mgate, mx, my, u_, L_ / 2, 0.03, zg + 0.15, zg + 0.25)
    PR = C.get("props")                                    # path furniture along the paved walks: {"lamp": spacing, "bench": spacing, "can": spacing}; placed later by build_downtown
    if PR:
        for pv in C.get("paving", []):
            if isinstance(pv, dict): continue
            _pp = Polygon(pv).buffer(0)
            if _pp.is_empty or _pp.geom_type != "Polygon" or _pp.area < 40: continue
            cs = list(shapely.geometry.polygon.orient(_pp, 1.0).exterior.coords); run = 0.0; nxt = {k: v / 2 for k, v in PR.items()}
            for (ax_, ay_), (bx_, by_) in zip(cs, cs[1:]):
                L_ = math.hypot(bx_ - ax_, by_ - ay_)
                if L_ < 0.5: continue
                ux, uy = (bx_ - ax_) / L_, (by_ - ay_) / L_; nx, ny = -uy, ux                 # inward normal for a CCW ring
                for kind, sp in PR.items():
                    while nxt[kind] <= run + L_:
                        t_ = nxt[kind] - run; off = {"lamp": 0.5, "bench": 0.9, "can": 0.6}[kind]
                        px_, py_ = ax_ + ux * t_ + nx * off, ay_ + uy * t_ + ny * off
                        if _pp.contains(Point(px_, py_)) and not any(Polygon(b["poly"]).buffer(1.0).contains(Point(px_, py_)) for b in C["blocks"] if "poly" in b):
                            CAMPUS_PROPS.append((kind, px_, py_, math.atan2(ny, nx) + (math.pi / 2 if kind == "bench" else 0)))
                        nxt[kind] += sp
                run += L_
    for ll in C.get("lot_lights", []):                      # tall lot lights on a grid over paved yards, kept off the buildings
        _lp = Polygon(ll["poly"]).buffer(-3); sp = ll.get("spacing", 45); x0_, y0_, x1_, y1_ = _lp.bounds
        _blk = unary_union([_c_poly(b).buffer(4) for b in C["blocks"]])
        yy = y0_
        while yy < y1_:
            xx = x0_
            while xx < x1_:
                q = Point(xx, yy)
                if _lp.contains(q) and not _blk.contains(q): CAMPUS_PROPS.append(("streetlamp", xx, yy, 0.0))
                xx += sp
            yy += sp
    for vl in C.get("vehicle_lots", []):                    # lots packed with cars ("overmark": finished plant output, "fleet": staff cars) or trailers
        _vp = Polygon(vl["poly"]).buffer(0)
        if _vp.is_empty: continue
        if vl.get("dir"): ux, uy = vl["dir"]
        else:
            rr = list(_vp.minimum_rotated_rectangle.exterior.coords); e0 = (rr[1][0] - rr[0][0], rr[1][1] - rr[0][1]); e1 = (rr[2][0] - rr[1][0], rr[2][1] - rr[1][1])
            e = e0 if math.hypot(*e0) > math.hypot(*e1) else e1; n_ = math.hypot(*e); ux, uy = e[0] / n_, e[1] / n_
        vx, vy = -uy, ux; kind = vl.get("kind", "overmark"); rng_ = random.Random(vl.get("seed", 9))
        across, along, aisle = (3.9, 18.5, 12.0) if kind == "trailer" else (2.6, 5.4, 6.5)
        c_ = _vp.centroid; R_ = math.hypot(*(lambda b_: (b_[2] - b_[0], b_[3] - b_[1]))(_vp.bounds)) / 2 + 5
        inner = _vp.buffer(-2.5); a_ = -R_; nrow = 0
        while a_ < R_:                                       # rows run along u; cars stand across them (nose to the aisle)
            b_ = -R_
            while b_ < R_:
                px_, py_ = c_.x + vx * a_ + ux * b_, c_.y + vy * a_ + uy * b_
                if inner.contains(Point(px_, py_)) and rng_.random() < vl.get("fill", 0.85):
                    if kind == "trailer": _trailer(B, px_, py_, (vx, vy), rng_)
                    else: CAMPUS_PROPS.append((kind, px_, py_, math.atan2(vy, vx)))
                b_ += across
            nrow += 1; a_ += along + (aisle if nrow % 2 == 0 else 0.0)
    for ny_ in C.get("netyards", []):                       # mesh-roofed outdoor yards (ape yards): {"poly", "h", "poles": n, "seed"}
        _np = Polygon(ny_["poly"]).buffer(0); hh_ = ny_.get("h", 8.0); cs = list(_np.exterior.coords); zmax = max(TZ(x, y) for x, y in cs) + hh_
        mesh_ = plain_mat("cp_cagemesh", "", (0.12, 0.13, 0.12), 0.9, 0.3, 1.0); mesh_.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.3
        for (ax_, ay_), (bx_, by_) in zip(cs, cs[1:]):
            L_ = math.hypot(bx_ - ax_, by_ - ay_); nseg = max(1, int(L_ / 4))
            for k in range(nseg):
                x0_, y0_ = ax_ + (bx_ - ax_) * k / nseg, ay_ + (by_ - ay_) * k / nseg; x1_, y1_ = ax_ + (bx_ - ax_) * (k + 1) / nseg, ay_ + (by_ - ay_) * (k + 1) / nseg
                B.add(mesh_, [(x0_, y0_, TZ(x0_, y0_)), (x1_, y1_, TZ(x1_, y1_)), (x1_, y1_, zmax), (x0_, y0_, zmax)], [[0, 1, 2, 3], [3, 2, 1, 0]])
                _cyl(M_METAL, x0_, y0_, 0.1, TZ(x0_, y0_), zmax + 0.1, 6)
        for t in tris(_np): B.add(mesh_, [(x, y, zmax) for x, y in t], [[0, 1, 2], [2, 1, 0]])
        rng_ = random.Random(ny_.get("seed", 4)); x0_, y0_, x1_, y1_ = _np.bounds
        mtim = plain_mat("cp_timber", "", (0.36, 0.28, 0.2), 0.9, 0.0, 1.0)
        for _ in range(ny_.get("poles", 8)):                 # climbing timbers, some leaning
            for _t in range(30):
                px_, py_ = rng_.uniform(x0_, x1_), rng_.uniform(y0_, y1_)
                if _np.buffer(-1.0).contains(Point(px_, py_)): break
            z0_ = TZ(px_, py_); top = z0_ + rng_.uniform(3.5, hh_ - 1); dx_, dy_ = rng_.uniform(-2.5, 2.5), rng_.uniform(-2.5, 2.5)
            r_ = 0.15; ux_, uy_ = -dy_, dx_; n_ = math.hypot(ux_, uy_) or 1; ux_, uy_ = ux_ / n_ * r_, uy_ / n_ * r_
            B.add(mtim, [(px_ - ux_, py_ - uy_, z0_), (px_ + ux_, py_ + uy_, z0_), (px_ + dx_ + ux_, py_ + dy_ + uy_, top), (px_ + dx_ - ux_, py_ + dy_ - uy_, top)], [[0, 1, 2, 3], [3, 2, 1, 0]])
            B.add(mtim, [(px_, py_ - r_, z0_), (px_, py_ + r_, z0_), (px_ + dx_, py_ + dy_ + r_, top), (px_ + dx_, py_ + dy_ - r_, top)], [[0, 1, 2, 3], [3, 2, 1, 0]])
        _flat(plain_mat("cp_gnd_mulch", "coast_sand_01", (0.32, 0.2, 0.12), 0.95, 0.0, 1.5), _np, 0.1); NOGRASS.append(_np)
    for stt in C.get("statues", []):                        # carved stone animals on plinths: original, generic forms (never copies of real artworks)
        sx, sy = stt["x"], stt["y"]; dx_, dy_ = stt.get("dir", [1, 0]); a_ = math.atan2(dy_, dx_); sc = stt.get("scale", 1.0); zs = TZ(sx, sy); rng_ = random.Random(int(abs(sx * sy)) % 9999)
        mst = plain_mat("cp_statue", "concrete_wall_008", (0.95, 0.9, 0.8), 0.85, 0.0, 0.8)
        _c_box(B, mst, sx, sy, (dx_, dy_), 0.9 * sc, 0.55 * sc, zs - 0.2, zs + 1.1 * sc)
        zt = zs + 1.1 * sc; ca, sa = math.cos(a_), math.sin(a_); P_ = lambda f, l: (sx + ca * f - sa * l, sy + sa * f + ca * l)
        def part(f, l, dz, rx, ry, rz, ang_off=0.0, nu=16, nv=10):
            px_, py_ = P_(f * sc, l * sc); _blob(mst, px_, py_, zt + dz * sc, rx * sc, ry * sc, rz * sc, rng_, a_ + ang_off, nu, nv, 0.015)
        if stt.get("kind", "cat") == "cat":                 # a resting big cat (sphinx pose), generic form
            part(-0.3, 0, 0.0, 0.5, 0.34, 0.3)             # haunches, low
            part(0.1, 0, 0.0, 0.5, 0.3, 0.3)               # long low body
            part(0.42, 0, 0.0, 0.26, 0.3, 0.55)            # raised chest / mane
            part(0.5, 0, 0.62, 0.27, 0.3, 0.3)             # mane round the head
            part(0.62, 0, 0.78, 0.2, 0.19, 0.22)           # face
            part(0.8, 0, 0.8, 0.1, 0.11, 0.09)             # muzzle
            for l_ in (-0.14, 0.14):
                part(0.55, l_ * 1.3, 1.08, 0.05, 0.05, 0.06)    # ears
                part(0.72, l_, 0.0, 0.3, 0.08, 0.08)        # forelegs stretched forward
            part(-0.72, 0.22, 0.0, 0.3, 0.05, 0.05, -0.6)   # tail lying on the plinth
        else:                                               # a seated bear, generic form
            part(0, 0, 0.0, 0.52, 0.48, 0.8)
            part(0.06, 0, 0.75, 0.38, 0.4, 0.45)
            part(0.12, 0, 1.18, 0.24, 0.24, 0.24)
            part(0.34, 0, 1.18, 0.12, 0.1, 0.09)
            for l_ in (-0.16, 0.16):
                part(0.05, l_, 1.4, 0.06, 0.06, 0.07)
                part(0.3, l_ * 1.6, 0.0, 0.18, 0.12, 0.55)    # front legs
                part(0.45, l_ * 2.0, 0.0, 0.26, 0.11, 0.08)   # hind feet forward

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
