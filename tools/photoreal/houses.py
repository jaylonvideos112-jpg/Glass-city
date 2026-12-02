"""Real houses for the photoreal map (owner, 2026-11-29: "I want everything to look like the real version not just some
shitty house, put effort into these builds").

Executed inside tools/photoreal/build_downtown.py (shares its helpers: MB, TZ, plain_mat, facade_mat, shash, polys,
tris, D, DATUM, coll, ...). Every house is driven by its own real data, the same data the game's city build uses:
  * massing: the LiDAR wings (lidar/house_wings*.pkl): one rectangle per wing with its own eave, ridge and roof shape
    (gable / hip / cross-gable / flat), capped by the county storey count (street trees inflate LiDAR tops)
  * walls: the county wall material (vinyl / wood siding, brick, part-brick, stucco, stone, block) in the house's
    real paint colour measured from its county photo (house_palette), else a paint typical of its build year
  * trim and roof colour from the photo; porch / dormer / shutters / awning / brick piers / roof type from the
    hand labels on 400+ photos, else from what the photos show is typical for the house's shape
  * the front faces the street of the house's county address
  * 3D parts: the game's own house parts (assets/models/hp_*.glb: double-hung windows with casings and sills,
    picture windows, shuttered windows, attic windows, panel doors, porch posts, brick piers, railings, steps,
    awnings), instanced, recoloured to the house's trim
  * porches (open with railings, small stoops, enclosed sun porches, brick-pier porches) with hipped roofs, beams and
    painted ceilings; front dormers; gutters and downspouts; corner boards; block foundations; brick chimneys on old
    houses; a front walk to the street; foundation shrubs; trash and recycling carts beside the house
"""

DECK_H = 0.55          # first floor above grade (raised foundation, as in Toledo)
FLOOR_H = 2.85


def _lin(hexs):
    h = hexs.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


ERA_PAINT = {"old": ["#e9e3d2", "#c8b386", "#7f8d6f", "#9b5c4b", "#61748a", "#d8c27c", "#5e6b5a", "#efe8d8"],
             "mid": ["#eeeadc", "#bab29b", "#8f9c86", "#c6a679", "#7f90a2", "#e6dcc1", "#a8826a", "#f3efe4"],
             "post": ["#f2f0ea", "#cfd3cf", "#a3b3c1", "#e3d6b5", "#b9aa92", "#a7b59c", "#e9e4d4", "#c9c2b2"],
             "new": ["#f4f2ec", "#d9d5c9", "#c3c5c0", "#b7ab95", "#8f9ba4", "#e8e0cc", "#a6a294", "#d2c6ad"]}
HWALL = {}; HTRIM = {}; HROOF = {}
WALK = plain_mat("front_walk", "concrete_pavement", (0.8, 0.78, 0.74), 0.85, 0.0, 1.8)


try:                                    # Toledo city limits (plan metres): outside them, houses with no county record are post-war
    import json as _hj
    from shapely.geometry import shape as _hshape
    from shapely.prepared import prep as _hprep
    _HLIM = _hprep(_hshape(_hj.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "source_data", "toledo_city_limits.geojson")))))
except Exception:
    _HLIM = None


def _era(y): return "old" if y < 1915 else "mid" if y < 1946 else "post" if y < 1980 else "new"


def wall_mat(kind):
    """one shared material per wall kind; the paint comes from the per-face "fcol" attribute"""
    if kind in HWALL: return HWALL[kind]
    nowin = dict(shop=False, win_u=(2.0, 2.0), win_v=(2.0, 2.0), attr="fcol")
    if kind == "brick": m = facade_mat("hw_brick", "red_brick_03", (0.85, 0.8, 0.78), 2.0, 9, 9, 0.1, **nowin)
    elif kind == "stone": m = facade_mat("hw_stone", "large_sandstone_blocks", (0.9, 0.86, 0.8), 3.0, 9, 9, 0.1, **nowin)
    elif kind in ("stucco", "block"): m = facade_mat("hw_" + kind, "concrete_wall_008", (1.4, 1.4, 1.4), 3.0, 9, 9, 0.1, **nowin)
    else: m = facade_mat("hw_" + kind, "", (1, 1, 1), 1.0, 9, 9, 0.1, lap=0.18 if kind == "vinyl" else 0.13, **nowin)
    HWALL[kind] = m; return m


TRIM_SH = plain_mat("house_trim", "", (1, 1, 1), 0.55, 0.0, 1.0, attr="fcol")
ROOF_SH = plain_mat("house_roof", "grey_roof_01", (1, 1, 1), 0.9, 0.0, 3.0, attr="fcol")
TRIM_PART = plain_mat("house_part_trim", "", (1, 1, 1), 0.55, 0.0, 1.0, attr="color", attr_type="INSTANCER")   # the part's empty carries the trim colour
HTRIM["shared"] = TRIM_SH; HROOF["shared"] = ROOF_SH; HTRIM["parts"] = TRIM_PART


# ---- the game's house parts, instanced and recoloured to each house's trim
HP_DIR = os.path.join(REPO, "assets", "models")
HP_SRC = {}; HP_VAR = {}


def _hp_src(name):
    if name not in HP_SRC:
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(HP_DIR, name + ".glb"))
        new = [o for o in bpy.data.objects if o not in before]
        c = bpy.data.collections.new("hp_" + name)
        for o in new:
            for uc in list(o.users_collection): uc.objects.unlink(o)
            c.objects.link(o)
            if o.type == "MESH":
                for ms in o.data.materials:
                    if ms and ms.name.startswith(("hp_glass", "hp_blind")):
                        b_ = ms.node_tree.nodes.get("Principled BSDF")
                        if b_ and ms.name.startswith("hp_glass"): b_.inputs["Roughness"].default_value = 0.12; b_.inputs["Coat Weight"].default_value = 0.0
                        elif b_: b_.inputs["Roughness"].default_value = 0.85; b_.inputs["Metallic"].default_value = 0.0
        HP_SRC[name] = c
    return HP_SRC[name]


def _hp(name, trim_hex=None):
    k = name
    if k not in HP_VAR:
        src = _hp_src(name)
        for o in src.objects:
            if o.type == "MESH":
                for i, ms in enumerate(o.data.materials):
                    if ms and ms.name.startswith("hp_trim"): o.data.materials[i] = TRIM_PART
        HP_VAR[k] = src
    return HP_VAR[k]


NPARTS = [0]
_RGB = {}


def _rgba(hexs):
    if hexs not in _RGB: _RGB[hexs] = (*_lin(hexs), 1.0)
    return _RGB[hexs]


PART_R = float(OPT.get("parts_r", 350))       # previews: 3D parts only near the camera (a full build has them all)


def part(name, trim_hex, x, y, z, nx, ny):
    """a house part on a wall: origin bottom centre on the wall plane, its front (+Y after import) along (nx, ny)"""
    if CAMS0 and clear_of_cams(x, y, PART_R): return
    e = bpy.data.objects.new(name, None); e.instance_type = "COLLECTION"; e.instance_collection = _hp(name)
    e.color = _rgba(trim_hex)
    e.location = (x, y, z); e.rotation_euler = (0, 0, math.atan2(ny, nx) - math.pi / 2)
    coll("houseparts").objects.link(e); NPARTS[0] += 1


# ---- small yard props: wheeled trash / recycling carts, foundation shrubs
TOTERS = []


def _toters():
    if TOTERS: return TOTERS
    for nm, rgb in (("toter_black", (0.02, 0.02, 0.022)), ("toter_green", (0.03, 0.12, 0.05)), ("toter_blue", (0.02, 0.06, 0.25))):
        c = bpy.data.collections.new(nm); m = plain_mat(nm, "", rgb, 0.45, 0.0, 1.0); HTRIM["toter_" + nm] = m
        for kind, loc, sc in (("cube", (0, 0, 0.5), (0.3, 0.35, 0.5)), ("cube", (0, -0.02, 1.02), (0.32, 0.39, 0.03))):
            bpy.ops.mesh.primitive_cube_add(location=loc); o = bpy.context.active_object; o.scale = sc; o.data.materials.append(m)
            for uc in list(o.users_collection): uc.objects.unlink(o)
            c.objects.link(o)
        for sx in (-0.22, 0.22):
            bpy.ops.mesh.primitive_cylinder_add(vertices=10, location=(sx, 0.36, 0.1), rotation=(0, math.pi / 2, 0)); o = bpy.context.active_object
            o.scale = (0.1, 0.1, 0.04); o.data.materials.append(m)
            for uc in list(o.users_collection): uc.objects.unlink(o)
            c.objects.link(o)
        TOTERS.append(c)
    return TOTERS


SHRUBS = []


def _shrubs():
    if SHRUBS: return SHRUBS
    for n in ("shrub_01", "shrub_02"):
        p_ = os.path.join(WORK, "photoreal", "assets", "model", n, n + ".gltf")
        if not os.path.exists(p_): continue
        before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=p_)
        new = [o for o in bpy.data.objects if o not in before]; c = bpy.data.collections.new("shrub_" + n)
        for o in new:
            for uc in list(o.users_collection): uc.objects.unlink(o)
            c.objects.link(o)
        zs = [(o.matrix_world @ Vector(q)).z for o in new if o.type == "MESH" for q in o.bound_box]
        SHRUBS.append((c, max(zs) - min(zs) if zs else 1.0))
    return SHRUBS


def yard_put(c, x, y, rot, s=1.0, z=None):
    e = bpy.data.objects.new("yard", None); e.instance_type = "COLLECTION"; e.instance_collection = c
    e.location = (x, y, TZ(x, y) + 0.1 if z is None else z); e.rotation_euler = (0, 0, rot); e.scale = (s, s, s)
    coll("yards").objects.link(e)


# ---- streets by name, for the address
_SUF = {"ST", "STREET", "AVE", "AVENUE", "RD", "ROAD", "DR", "DRIVE", "BLVD", "BOULEVARD", "CT", "COURT", "PL", "PLACE",
        "LN", "LANE", "PKWY", "PARKWAY", "WAY", "TER", "TERRACE", "CIR", "CIRCLE", "HWY", "TRL", "TRAIL"}
_DIR = {"N", "S", "E", "W", "NORTH", "SOUTH", "EAST", "WEST"}


def _street_key(name):
    w = [q for q in re.sub(r"[^A-Z0-9 ]", " ", name.upper()).split() if q not in _SUF and q not in _DIR]
    return " ".join(w)


STREETS = {}
for r_ in D["roads"]:
    nm = r_["tags"].get("name")
    if nm and r_["tags"].get("highway") in W_: STREETS.setdefault(_street_key(nm), []).append(LineString(r_["pts"]))
STREETS = {k: unary_union(v) for k, v in STREETS.items()}


def _addr_street(addr):
    if not addr: return None
    parts = addr.upper().split()
    if parts and parts[0].isdigit(): parts = parts[1:]
    return STREETS.get(_street_key(" ".join(parts)))


# ---- geometry helpers (B = this house's MB)
def _quad(B, m, a, b, c, d, uv=None):
    B.add(m, [a, b, c, d], [[0, 1, 2, 3]], [uv] if uv else None)


def _obox(B, m, cx, cy, u, n, hu, hn, z0, z1, top=True, bottom=False):
    P = lambda a, b, z: (cx + u[0] * a + n[0] * b, cy + u[1] * a + n[1] * b, z)
    V = [P(-hu, -hn, z0), P(hu, -hn, z0), P(hu, hn, z0), P(-hu, hn, z0), P(-hu, -hn, z1), P(hu, -hn, z1), P(hu, hn, z1), P(-hu, hn, z1)]
    F = [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]] + ([[4, 5, 6, 7]] if top else []) + ([[0, 3, 2, 1]] if bottom else [])
    B.add(m, V, F)


def _rect_axes(rect):
    """(centre, long axis u, short axis v, half long, half short) of a wing rectangle"""
    (x0, y0), (x1, y1), (x2, y2) = rect[0], rect[1], rect[2]
    a = (x1 - x0, y1 - y0); b = (x2 - x1, y2 - y1); la, lb = math.hypot(*a), math.hypot(*b)
    cx = sum(p_[0] for p_ in rect[:4]) / 4; cy = sum(p_[1] for p_ in rect[:4]) / 4
    if la < lb: a, b, la, lb = b, a, lb, la
    return (cx, cy), (a[0] / la, a[1] / la), (b[0] / lb, b[1] / lb), la / 2, lb / 2


def _style(lab, main_shape, two, rnd, want_porch, era="mid"):
    if lab:
        return {"porch": lab[0], "dormer": lab[1] == "1", "shutters": lab[2] == "1", "roof": lab[3],
                "awning": lab[4] == "1", "piers": lab[5] == "1"}
    hip = main_shape == "hip"
    r = lambda k: (rnd * (7.13 + k * 3.71)) % 1.0
    if era in ("post", "new"):          # ranches, split-levels, 70s-90s colonials: a stoop or small portico, shutters common
        porch = "N" if r(1) < 0.55 else ("P" if r(1) < 0.9 else "F")
        return {"porch": porch, "dormer": False, "shutters": r(3) < (0.45 if era == "new" else 0.3), "awning": r(4) < 0.04,
                "piers": False, "roof": "X"}
    if not want_porch: porch = "N" if r(1) < 0.6 else "P"
    elif hip and two: porch = "F" if r(1) < 0.8 else ("E" if r(1) < 0.9 else "P")
    else: porch = "F" if r(1) < 0.55 else ("E" if r(1) < 0.75 else "P")
    return {"porch": porch, "dormer": (hip and two and r(2) < 0.7) or (main_shape in ("gable", "gable_cross") and r(2) < 0.12),
            "shutters": r(3) < 0.09, "awning": r(4) < 0.07, "piers": porch in ("F", "E") and r(5) < (0.6 if hip and two else 0.25),
            "roof": "X"}


def real_house(b, pg, L_, ground):
    key = b["id"]; t = b["tags"]; look = b.get("look", {})
    rnd = (shash(key) % 10007) / 10007.0
    hsh = lambda k: ((shash((key, k)) % 100003) / 100003.0)
    year = int(float(t.get("c:year") or 0) or 0)
    if year <= 1700 and _HLIM is not None and not _HLIM.contains(pg.centroid):
        year = 1950 + int(hsh(7) * 46)        # no county record, outside the old city: post-war suburb or township house
    era = _era(year) if year > 1700 else "mid"
    try: st = float(t.get("c:stories") or 0)
    except ValueError: st = 0.0
    wallk = t.get("c:wall", "")
    kind = {"brick": "brick", "partbrick": "brick", "stone": "stone", "stucco": "stucco", "block": "block", "wood": "wood"}.get(wallk, "vinyl")
    if not wallk and era in ("post", "new") and hsh(8) < 0.22: kind = "brick"      # brick ranches
    paint = look.get("wall") or ERA_PAINT[era][int(rnd * 997) % 8]
    trim_hex = look.get("trim") or ("#ece9e0" if hsh(1) < 0.8 else "#3a3632")
    wm = wall_mat(kind); tm = TRIM_SH; rm = ROOF_SH
    roof_hex = look.get("roof") or ["#3e3a38", "#4a4644", "#5a4a40", "#2e3034", "#55504b"][int(rnd * 89) % 5]
    rl = _lin(roof_hex)
    HB.cur = {wm: (1, 1, 1, 1) if kind in ("brick", "stone") else _rgba(paint), TRIM_SH: _rgba(trim_hex),
              ROOF_SH: (min(1, rl[0] * 2.6 + 0.02), min(1, rl[1] * 2.6 + 0.02), min(1, rl[2] * 2.6 + 0.02), 1.0)}
    found = FOUND
    # ---- wings (LiDAR), capped by the storey count; the main body's eave at least what the storeys need
    ws = []
    cap = st * 3.0 + 6.0 if st else 12.0
    for w in b.get("wings") or []:
        if "h" not in w or w.get("n", 0) < 6: continue
        q = Polygon(w["rect"]).buffer(0)
        if q.area < 6: continue
        h = min(w["h"], cap); e_ = min(w.get("eave", h - 2.5), cap - 2.2)
        ws.append([w["rect"], q, max(2.4, e_), max(h, e_ + 0.3), w.get("shape") or "gable"])
    if not ws:
        r = pg.minimum_rotated_rectangle
        e_ = float(L_.get("eave", 4.6)) if L_.get("eave") else (5.6 if st >= 2 else 3.2)
        ws = [[list(r.exterior.coords)[:4], r, max(2.6, min(e_, cap - 2.2)), min(float(L_.get("h", e_ + 2.6)), cap), "gable"]]
    ws.sort(key=lambda w: -w[1].area)
    for w in ws:                # roof no steeper than 45 deg: LiDAR tops under street trees read high (A-frame look)
        rr = Polygon(w[0]); ex = rr.exterior.coords
        short = min(math.hypot(ex[1][0] - ex[0][0], ex[1][1] - ex[0][1]), math.hypot(ex[2][0] - ex[1][0], ex[2][1] - ex[1][1]))
        w[3] = min(w[3], w[2] + max(0.6, short / 2 * (1.0 if w[4] != "hip" else 0.85)))
    need = {1: 2.9, 1.3: 3.1, 1.5: 3.6, 2: 5.6, 2.5: 5.9, 3: 8.4}.get(st, 0.0)
    if need and ws[0][2] < need: ws[0][2] = need; ws[0][3] = max(ws[0][3], need + 2.0)
    lab = look.get("lab")
    st_ = _style(lab, ws[0][4], ws[0][2] > 4.6, rnd, look.get("p", -1) != 0, era)
    if st_["roof"] in ("H", "G", "S"):
        rf = {"H": "hip", "G": "gable", "S": "gable"}[st_["roof"]]
        tot = sum(w[1].area for w in ws)
        for w in ws:
            if w[1].area > 0.35 * tot and w[4] != "flat": w[4] = rf
    foot = unary_union([w[1] for w in ws]).buffer(0)
    foot = max(polys(foot), key=lambda q: q.area)
    foot = shapely.geometry.polygon.orient(foot, 1.0)
    base = ground
    B = HB                     # all houses share one mesh per material (thousands of tiny objects cost render memory)
    # ---- walls: every outside edge of every wing, up to that wing's eave (UV: metres along, height above grade)
    others = lambda i: unary_union([w[1] for j, w in enumerate(ws) if j != i]) if len(ws) > 1 else Polygon()
    edges = []           # (ax, ay, bx, by, eave, wing index)
    for i, (rect, q, eave, top, shape) in enumerate(ws):
        oth = others(i)
        cs = list(shapely.geometry.polygon.orient(q, 1.0).exterior.coords)
        run = 0.0
        for (ax, ay), (bx, by) in zip(cs, cs[1:]):
            L = math.hypot(bx - ax, by - ay)
            if L < 0.3: continue
            nx, ny = (by - ay) / L, -(bx - ax) / L
            mx, my = (ax + bx) / 2, (ay + by) / 2
            hidden = (not oth.is_empty) and oth.buffer(0.05).contains(Point(mx + nx * 0.4, my + ny * 0.4))
            if not hidden:
                _quad(B, wm, (ax, ay, base - 0.3), (bx, by, base - 0.3), (bx, by, base + eave), (ax, ay, base + eave),
                      [(run, -0.3), (run + L, -0.3), (run + L, eave), (run, eave)])
                edges.append((ax, ay, bx, by, eave, i))
                # foundation band, proud of the wall
                _quad(B, found, (ax + nx * 0.03, ay + ny * 0.03, base - 0.3), (bx + nx * 0.03, by + ny * 0.03, base - 0.3),
                      (bx + nx * 0.03, by + ny * 0.03, base + DECK_H - 0.05), (ax + nx * 0.03, ay + ny * 0.03, base + DECK_H - 0.05))
                if kind in ("vinyl", "wood"):        # corner board
                    _obox(B, tm, ax + nx * 0.03 + (bx - ax) / L * 0.07, ay + ny * 0.03 + (by - ay) / L * 0.07, ((bx - ax) / L, (by - ay) / L), (nx, ny), 0.07, 0.03, base + DECK_H - 0.05, base + eave - 0.05)
            run += L
        # ---- roof of this wing
        c, u, v, hu, hv = _rect_axes(rect)
        zE = base + eave; zT = base + top; ov = 0.4
        P = lambda a, b_, z: (c[0] + u[0] * a + v[0] * b_, c[1] + u[1] * a + v[1] * b_, z)
        if shape == "flat" or top - eave < 0.6:
            for tt in tris(q): B.add(ROOF, [(x, y, zE + 0.05) for x, y in tt], [[0, 1, 2]])
            _obox(B, tm, c[0], c[1], u, v, hu + 0.05, hv + 0.05, zE, zE + 0.25, top=False)
            continue
        drop = (top - eave) * ov / max(hv, 0.5)
        e0 = [P(-hu - ov, -hv - ov, zE - drop), P(hu + ov, -hv - ov, zE - drop), P(hu + ov, hv + ov, zE - drop), P(-hu - ov, hv + ov, zE - drop)]
        if shape == "hip":
            rl = max(hu - hv, 0.15)
            r0, r1 = P(-rl, 0, zT), P(rl, 0, zT)
            B.add(rm, e0 + [r0, r1], [[0, 1, 5, 4], [2, 3, 4, 5], [1, 2, 5], [3, 0, 4]])
            eave_edges = [(e0[0], e0[1]), (e0[1], e0[2]), (e0[2], e0[3]), (e0[3], e0[0])]
        else:
            r0, r1 = P(-hu - ov, 0, zT), P(hu + ov, 0, zT)
            B.add(rm, e0 + [r0, r1], [[0, 1, 5, 4], [2, 3, 4, 5]])
            B.add(tm, [(x, y, z - 0.08) for x, y, z in e0 + [r0, r1]], [[4, 5, 1, 0], [5, 4, 3, 2]])      # soffit
            # gable ends: siding triangles above the eave, rake boards
            for sg in (-1, 1):
                a_, b_ = P(sg * hu, -hv, zE), P(sg * hu, hv, zE); tp = P(sg * hu, 0, zT - 0.05)
                B.add(wm, [a_, b_, tp] if sg > 0 else [b_, a_, tp], [[0, 1, 2]], [[(0, eave), (2 * hv, eave), (hv, top)]])
                for s2 in (-1, 1):
                    ea = P(sg * (hu + ov), s2 * (hv + ov), zE - drop); eb = P(sg * (hu + ov), 0, zT)
                    _quad(B, tm, ea, eb, (eb[0], eb[1], eb[2] - 0.2), (ea[0], ea[1], ea[2] - 0.2))
            if shape == "gable_cross" and hu > 3.5:          # a cross gable over the middle, toward the front
                cr = min(hv * 0.9, 3.0); h2 = min(top, eave + (top - eave) * 0.9)
                for sg in (-1, 1):
                    q0, q1 = P(-cr, sg * (hv + ov), zE - drop), P(cr, sg * (hv + ov), zE - drop)
                    qt = P(0, sg * (hv + ov), base + h2); qr = P(0, 0, base + h2)
                    B.add(rm, [q0, qt, qr, P(-cr, 0, base + h2 - cr * (top - eave) / max(hv, 0.5))], [[0, 1, 2, 3]])
                    B.add(rm, [qt, q1, P(cr, 0, base + h2 - cr * (top - eave) / max(hv, 0.5)), qr], [[0, 1, 2, 3]])
                    B.add(wm, [P(-cr + 0.4, sg * hv, zE), P(cr - 0.4, sg * hv, zE), P(0, sg * hv, base + h2 - 0.3)], [[0, 1, 2]] if sg > 0 else [[1, 0, 2]],
                          [[(0, eave), (2, eave), (1, h2)]])
            eave_edges = [(e0[0], e0[1]), (e0[2], e0[3])]
        # gutters along the eaves, one downspout per gutter
        for (ga, gb) in eave_edges:
            L = math.hypot(gb[0] - ga[0], gb[1] - ga[1])
            if L < 2.0: continue
            gu = ((gb[0] - ga[0]) / L, (gb[1] - ga[1]) / L); gn = (gu[1], -gu[0])
            mx, my = (ga[0] + gb[0]) / 2, (ga[1] + gb[1]) / 2
            _obox(B, tm, mx + gn[0] * 0.06, my + gn[1] * 0.06, gu, gn, L / 2, 0.06, ga[2] - 0.17, ga[2] + 0.0)
            if q.exterior.distance(Point(mx - gn[0] * ov, my - gn[1] * ov)) < 0.8:
                sgn = 1 if hsh(int(mx)) < 0.5 else -1
                dx_, dy_ = mx + gu[0] * sgn * (L / 2 - ov - 0.15) - gn[0] * (ov - 0.08), my + gu[1] * sgn * (L / 2 - ov - 0.15) - gn[1] * (ov - 0.08)
                _obox(B, tm, dx_, dy_, gu, gn, 0.045, 0.035, base, ga[2] - 0.1)
    # chimney on old houses, through the main roof
    rect, q, eave, top, shape = ws[0]
    c0, u0, v0, hu0, hv0 = _rect_axes(rect)
    if (year and year < 1950 and hsh(3) < 0.55) or (not year and hsh(3) < 0.3):
        a_ = hu0 * (0.55 if hsh(4) < 0.5 else -0.55); b_ = hv0 * 0.25
        _obox(B, CHIM, c0[0] + u0[0] * a_ + v0[0] * b_, c0[1] + u0[1] * a_ + v0[1] * b_, u0, v0, 0.32, 0.38, base + eave, base + top + 0.9)
        _obox(B, FOUND, c0[0] + u0[0] * a_ + v0[0] * b_, c0[1] + u0[1] * a_ + v0[1] * b_, u0, v0, 0.38, 0.44, base + top + 0.9, base + top + 1.0)
    # ---- the front: the outside wall that looks at the street of the house's address
    street = _addr_street(t.get("c:addr"))
    if street is None or street.distance(foot) > 60:
        i_ = ROAD_T.nearest(foot.centroid); street = ROAD_LINES[int(i_)] if i_ is not None else None
    front = None
    if street is not None:
        rp = street.interpolate(street.project(foot.centroid))
        for ei, (ax, ay, bx, by, eave, wi) in enumerate(edges):
            L = math.hypot(bx - ax, by - ay)
            if L < 3.5: continue
            nx, ny = (by - ay) / L, -(bx - ax) / L
            mx, my = (ax + bx) / 2, (ay + by) / 2
            dx, dy = rp.x - mx, rp.y - my; dl = math.hypot(dx, dy) or 1
            sc = (nx * dx + ny * dy) / dl + L * 0.01 - dl * 0.004
            if front is None or sc > front[0]: front = (sc, ei)
    fi = front[1] if front and front[0] > 0.4 else None
    porch_span = None; door_t = None
    if fi is not None:
        ax, ay, bx, by, eave, wi = edges[fi]; L = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / L, (by - ay) / L; nx, ny = uy, -ux
        if st_["porch"] != "N" and L >= 4.0:
            pw = min(2.8, L - 0.6) if st_["porch"] == "P" else (min(L - 0.4, 9.0) if rnd < 0.75 else min(L * 0.6, 5.0))
            t0 = (L - pw) / 2 if (st_["porch"] != "P" and rnd < 0.75) else max(0.2, min(L - pw - 0.2, L * 0.62 - pw / 2))
            porch_span = (t0, t0 + pw)
            _porch(B, base, ax + ux * t0, ay + uy * t0, ux, uy, nx, ny, pw, rnd, st_, wm, tm, rm, trim_hex)
        if st_["dormer"] and ws[0][4] != "flat": _dormer(B, base, ws[0], (nx, ny), wm, rm, trim_hex)
    # ---- windows, door, attic windows (the game's 3D house parts)
    door_m = ("hp_door_r", "hp_door_k", "hp_door_w")[int(rnd * 31) % 3]
    for ei, (ax, ay, bx, by, eave, wi) in enumerate(edges):
        L = math.hypot(bx - ax, by - ay)
        if L < 1.7: continue
        ux, uy = (bx - ax) / L, (by - ay) / L; nx, ny = uy, -ux
        is_front = ei == fi
        n = max(1, int((L - 0.6) / 2.6)); slots = [(i + 0.5) * L / n for i in range(n)]
        fw = look.get("fw") if is_front else None
        dt = None
        if is_front:
            dt = (porch_span[0] + porch_span[1]) / 2 if porch_span else (slots[n // 2] if n > 1 else L / 2)
            if porch_span and n >= 2: dt = min(slots, key=lambda q_: abs(q_ - (porch_span[0] + 1.0)))
            if porch_span and st_["porch"] == "P": dt = (porch_span[0] + porch_span[1]) / 2
            if look.get("dx") is not None: dt = min(max(look["dx"] * L, 0.8), L - 0.8)
            door_t = dt
            part(door_m, trim_hex, ax + ux * dt + nx * 0.01, ay + uy * dt + ny * 0.01, base + DECK_H, nx, ny)
            if not porch_span: part("hp_steps", trim_hex, ax + ux * dt, ay + uy * dt, base, nx, ny)
            # front walk from the door (or the porch steps) out to the street
            if street is not None:
                dep_ = (2.6 if porch_span and porch_span[0] - 0.1 <= dt <= porch_span[1] + 0.1 else 0.9)
                sx_, sy_ = ax + ux * dt + nx * dep_, ay + uy * dt + ny * dep_
                k_ = street.distance(Point(sx_, sy_))
                if 1.0 < k_ < 40:
                    walk = LineString([(sx_, sy_), (sx_ + nx * k_, sy_ + ny * k_)]).buffer(0.6, cap_style="flat").difference(roads)
                    for qq in polys(walk):
                        for tt in tris(qq): B.add(WALK, [(x, y, TZ(x, y) + 0.115) for x, y in tt], [[0, 1, 2]])
            # foundation shrubs along the front, clear of the porch and door
            if hsh(5) < 0.7 and _shrubs():
                k = 2 + int(hsh(6) * 3)
                for j in range(k):
                    tt_ = (j + 0.5) * L / k
                    if porch_span and porch_span[0] - 0.6 < tt_ < porch_span[1] + 0.6: continue
                    if abs(tt_ - dt) < 1.0: continue
                    sc_, sh_ = rng.choice(SHRUBS)
                    yard_put(sc_, ax + ux * tt_ + nx * 0.75, ay + uy * tt_ + ny * 0.75, rng.uniform(0, 6.28), s=rng.uniform(0.7, 1.1) / max(sh_, 0.1))
            # trash + recycling carts by the side of the house
            if hsh(7) < 0.7:
                tts = _toters(); side = -1 if hsh(8) < 0.5 else 1
                bx_, by_ = (ax, ay) if side < 0 else (bx, by)
                for k in range(2):
                    px_, py_ = bx_ + ux * side * 1.0 - nx * (2.0 + k * 0.85), by_ + uy * side * 1.0 - ny * (2.0 + k * 0.85)
                    if not foot.buffer(0.3).contains(Point(px_, py_)):
                        yard_put(tts[0 if k == 0 else (2 if hsh(9) < 0.6 else 1)], px_, py_, math.atan2(ny, nx) - math.pi / 2)
        floors = max(1, int(round((eave - DECK_H) / FLOOR_H)))
        fh = (eave - DECK_H) / floors
        if fh < 2.45 and floors > 1: floors -= 1; fh = (eave - DECK_H) / floors
        for f in range(floors):
            zs = DECK_H + f * fh + min(0.82, max(0.45, fh - 1.55 - 0.3))
            if zs + 1.55 > eave - 0.08: break
            sl_ = slots
            if fw and fw[min(f, 1)] > 0:
                nf = min(fw[min(f, 1)], max(1, int((L - 0.6) / 1.1))); sl_ = [(i + 0.5) * L / nf for i in range(nf)]
            for tt_ in sl_:
                if f == 0 and dt is not None and abs(tt_ - dt) < 1.3: continue
                if tt_ < 0.65 or tt_ > L - 0.65: continue
                if f == 0 and porch_span and is_front and st_["porch"] == "E" and porch_span[0] < tt_ < porch_span[1]: continue
                h_ = hsh((ei, f, round(tt_, 1)))
                name = "hp_win_b" if h_ < 0.3 else "hp_win"
                if is_front and f == 0 and L / len(sl_) >= 2.4 and h_ > 0.45 and not fw: name = "hp_win2"
                if st_["shutters"] and is_front and name != "hp_win2": name = "hp_win_sh" if rnd < 0.6 else "hp_win_shr"
                if st_["awning"] and (is_front or h_ < 0.4) and not (f == 0 and porch_span and is_front):
                    part("hp_awning", trim_hex, ax + ux * tt_ + nx * 0.02, ay + uy * tt_ + ny * 0.02, base + zs + 1.72, nx, ny)
                part(name, trim_hex, ax + ux * tt_ + nx * 0.01, ay + uy * tt_ + ny * 0.01, base + zs, nx, ny)
    for rect, q, eave, top, shape in ws:          # attic windows in gable ends that are outside walls
        if shape not in ("gable", "gable_cross") or top - eave < 2.7: continue
        c, u, v, hu, hv = _rect_axes(rect)
        for sg in (-1, 1):
            mx, my = c[0] + u[0] * hu * sg, c[1] + u[1] * hu * sg
            if foot.exterior.distance(Point(mx, my)) > 0.5 or 2 * hv < 3.0: continue
            part("hp_attic", trim_hex, mx + u[0] * sg * 0.01, my + u[1] * sg * 0.01, base + eave + 0.3, u[0] * sg, u[1] * sg)


HB = MB()
HB.cur = {}


def _porch(B, base, sx, sy, ux, uy, nx, ny, pw, rnd, st_, wm, tm, rm, trim_hex):
    """front porch from (sx, sy) along the wall for pw metres: deck, hipped roof with fascia and painted ceiling, beam;
    open with posts and railings (F), a stoop (P), an enclosed sun porch (E), brick piers and knee walls (piers)"""
    kind = st_["porch"]; piers = st_.get("piers") and kind != "P"
    dep = 1.6 if kind == "P" else (2.4 if rnd < 0.7 else 2.0)
    P = lambda t, d, z: (sx + ux * t + nx * d, sy + uy * t + ny * d, base + z)
    _obox(B, FOUND, sx + ux * pw / 2 + nx * dep / 2, sy + uy * pw / 2 + ny * dep / 2, (ux, uy), (nx, ny), pw / 2, dep / 2, base - 0.2, base + DECK_H)
    z_beam = DECK_H + 2.38; ov = 0.3; zr1 = z_beam + 0.12; Dd = dep + ov
    t0, t1 = -ov, pw + ov; dd = min(Dd, (t1 - t0) / 2 - 0.05); zr0 = zr1 + dd * 0.42
    _quad(B, rm, P(t0, Dd, zr1), P(t1, Dd, zr1), P(t1 - dd, Dd - dd, zr0), P(t0 + dd, Dd - dd, zr0))
    if Dd - dd > 0.05: _quad(B, rm, P(t0 + dd, Dd - dd, zr0), P(t1 - dd, Dd - dd, zr0), P(t1 - dd, 0, zr0), P(t0 + dd, 0, zr0))
    for te, ti in ((t0, t0 + dd), (t1, t1 - dd)):
        B.add(rm, [P(te, 0, zr1), P(te, Dd, zr1), P(ti, Dd - dd, zr0), P(ti, 0, zr0)], [[0, 1, 2, 3]] if te < 0 else [[3, 2, 1, 0]])
    for a_, b_ in (((t0, Dd), (t1, Dd)), ((t0, 0), (t0, Dd)), ((t1, Dd), (t1, 0))):
        _quad(B, tm, P(a_[0], a_[1], zr1 - 0.2), P(b_[0], b_[1], zr1 - 0.2), P(b_[0], b_[1], zr1), P(a_[0], a_[1], zr1))
    _quad(B, tm, P(t0, 0, zr1 - 0.2), P(t0, Dd, zr1 - 0.2), P(t1, Dd, zr1 - 0.2), P(t1, 0, zr1 - 0.2))     # ceiling
    _obox(B, tm, sx + ux * pw / 2 + nx * (dep - 0.14), sy + uy * pw / 2 + ny * (dep - 0.14), (ux, uy), (nx, ny), pw / 2 + 0.05, 0.12, base + z_beam, base + zr1 - 0.2)
    mid = pw / 2
    part("hp_steps", trim_hex, sx + ux * mid + nx * dep, sy + uy * mid + ny * dep, base, nx, ny)
    if kind == "P":
        for t in (0.2, pw - 0.2): part("hp_post", trim_hex, sx + ux * t + nx * (dep - 0.15), sy + uy * t + ny * (dep - 0.15), base + DECK_H, nx, ny)
        return
    nposts = max(2, int(pw / 2.6) + 1)
    pts = [min(max(i * pw / (nposts - 1), 0.25), pw - 0.25) for i in range(nposts)]
    if kind == "E":
        _obox(B, wm, sx + ux * pw / 2 + nx * (dep - 0.1), sy + uy * pw / 2 + ny * (dep - 0.1), (ux, uy), (nx, ny), pw / 2, 0.1, base + DECK_H, base + DECK_H + 0.85)
        for t in (0.1, pw - 0.1):
            _obox(B, wm, sx + ux * t + nx * dep / 2, sy + uy * t + ny * dep / 2, (nx, ny), (ux, uy), dep / 2, 0.1, base + DECK_H, base + DECK_H + 0.85)
        nw = max(1, int((pw - 0.4) / 1.9))
        for i in range(nw):
            t = 0.2 + (i + 0.5) * (pw - 0.4) / nw
            if abs(t - mid) < 0.6 and nw > 2: continue
            part("hp_win2", trim_hex, sx + ux * t + nx * dep, sy + uy * t + ny * dep, base + DECK_H + 0.8, nx, ny)
        for t in (0.1, pw - 0.1):
            part("hp_win", trim_hex, sx + ux * t + nx * dep / 2, sy + uy * t + ny * dep / 2, base + DECK_H + 0.8, ux if t > 1 else -ux, uy if t > 1 else -uy)
        part("hp_door_w", trim_hex, sx + ux * mid + nx * (dep + 0.01), sy + uy * mid + ny * (dep + 0.01), base + DECK_H, nx, ny)
        return
    for t in pts:
        part("hp_pier" if piers else "hp_post", trim_hex, sx + ux * t + nx * (dep - 0.25 if piers else dep - 0.15), sy + uy * t + ny * (dep - 0.25 if piers else dep - 0.15), base + DECK_H, nx, ny)
    if piers:
        for a, b_ in zip(pts, pts[1:]):
            lo, hi = a + 0.25, b_ - 0.25
            for (u0, u1) in ((lo, min(hi, mid - 0.8)), (max(lo, mid + 0.8), hi)):
                if u1 - u0 > 0.3:
                    _obox(B, CHIM, sx + ux * (u0 + u1) / 2 + nx * (dep - 0.25), sy + uy * (u0 + u1) / 2 + ny * (dep - 0.25), (ux, uy), (nx, ny), (u1 - u0) / 2, 0.11, base + DECK_H, base + DECK_H + 0.8)
        return
    for a, b_ in zip(pts, pts[1:]):
        t = a + 0.62
        while t + 0.5 <= b_ - 0.1:
            if abs(t - mid) > 0.95: part("hp_rail", trim_hex, sx + ux * t + nx * (dep - 0.15), sy + uy * t + ny * (dep - 0.15), base + DECK_H, nx, ny)
            t += 1.0
    for t in (0.25, pw - 0.25):
        d = 0.6
        while d + 0.5 <= dep - 0.3:
            part("hp_rail", trim_hex, sx + ux * t + nx * d, sy + uy * t + ny * d, base + DECK_H, ux, uy); d += 1.0


def _dormer(B, base, w, fn, wm, rm, trim_hex):
    """front dormer on the main roof slope that faces the street: walls, little hipped roof, a pair of windows"""
    rect, q, eave, top, shape = w
    if top - eave < 2.4: return
    c, u, v, hu, hv = _rect_axes(rect)
    for sg, ax_, h_ in ((1, v, hv), (-1, v, hv)) if shape != "hip" else ((1, v, hv), (-1, v, hv), (1, u, hu), (-1, u, hu)):
        nx, ny = ax_[0] * sg, ax_[1] * sg
        if nx * fn[0] + ny * fn[1] < 0.85: continue
        slope = (top - eave) / max(hv, 0.5); s0 = 0.7
        zb = eave + s0 * slope; zt = zb + 1.45
        s1 = (zt - eave) / slope
        if s1 > hv - 0.3: return
        mx, my = c[0] + nx * h_, c[1] + ny * h_
        tx, ty = -ny, nx; dw = min(3.0, (2 * (hu if ax_ is v else hv)) * 0.4)
        fx, fy = mx - nx * s0, my - ny * s0
        _quad(B, wm, (fx - tx * dw / 2, fy - ty * dw / 2, base + zb - 0.1), (fx + tx * dw / 2, fy + ty * dw / 2, base + zb - 0.1),
              (fx + tx * dw / 2, fy + ty * dw / 2, base + zt), (fx - tx * dw / 2, fy - ty * dw / 2, base + zt), [(0, 0), (dw, 0), (dw, 1.5), (0, 1.5)])
        bx_, by_ = mx - nx * s1, my - ny * s1
        for s2 in (-1, 1):
            ex, ey = fx + tx * s2 * dw / 2, fy + ty * s2 * dw / 2
            B.add(wm, [(ex, ey, base + zb - 0.1), (ex, ey, base + zt), (bx_ + tx * s2 * dw / 2, by_ + ty * s2 * dw / 2, base + zt)], [[0, 1, 2]] if s2 > 0 else [[2, 1, 0]])
        o = 0.25
        r0 = [(fx - tx * (dw / 2 + o) + nx * o, fy - ty * (dw / 2 + o) + ny * o, base + zt), (fx + tx * (dw / 2 + o) + nx * o, fy + ty * (dw / 2 + o) + ny * o, base + zt)]
        r1 = [(bx_ + tx * (dw / 2 + o), by_ + ty * (dw / 2 + o), base + zt + 0.45), (bx_ - tx * (dw / 2 + o), by_ - ty * (dw / 2 + o), base + zt + 0.45)]
        B.add(rm, r0 + r1, [[0, 1, 2, 3]])
        for s2 in (-0.45, 0.45):
            part("hp_win", trim_hex, fx + tx * s2 * dw / 2 + nx * 0.01, fy + ty * s2 * dw / 2 + ny * 0.01, base + zb, nx, ny)
        return
