"""Countryside dressing for the bare land outside the Toledo city limits, exec'd by build_downtown.py after rails.py and
before the grass drape (shares its globals: MB, plain_mat, surface, drape, TZ, area, roads, foot, water, NOGRASS, ...).
Reads tools/photoreal/landmarks/countryside.json (made by countryside_plan.py) and builds what falls in this area:
  crop fields (corn / soy / wheat / plowed / hay / fallow: soil texture with procedural rows turned to the road grid),
  farmsteads (two-storey farmhouse, gambrel barn, silo, grain bins, machine shed, gravel drive and yard),
  abandoned barns (grey boards, half the roof gone, a lean), old trailers and shacks, junkyards (sheet fence, rows and
  stacks of rusted car hulks, scrap heaps, a crane), grain elevators (concrete silo rows, headhouse, steel bins),
  landfills (a grassed-over mound with a raw working face, litter, vents, a dozer and trucks, fence), gravel pits
  (stepped pit with water in the bottom, gravel cones, a conveyor, a loader), farm ponds, hay bales, tractors,
  billboards (generic ads, no business names), roadside produce stands, abandoned gas stations (no brand),
  wind turbines and transmission lines (lattice towers, sagging wires). Tree lines and woodlots go into CS_TREES,
  which the tree pass plants with the LiDAR trees; CS_FOOT keeps LiDAR trees out of the new buildings."""
from shapely.prepared import prep
CSP = json.load(open(OPT["cs_plan"] if OPT.get("cs_plan") else os.path.join(os.path.dirname(os.path.abspath(__file__)), "landmarks", "countryside.json")))   # ring cells: ring_plan.py
CS = MB(); CS_TREES = []; CS_FOOT = []; CS_FIELDS = []
_csr = random.Random(77)
_AREA_P = prep(area); _FOOT_PP = prep(foot.buffer(4)) if not foot.is_empty else None; _ROAD_PP = prep(roads.buffer(2))


def _cm(name, tex, tint, rough=0.85, metal=0.0, size=2.0):
    return plain_mat("cs_" + name, tex, tint, rough, metal, size)


M_SIDING = {c: _cm("siding_" + c, "exterior_wall_cladding", t, 0.8, 0.0, 1.6) for c, t in
            (("white", (0.95, 0.94, 0.9)), ("cream", (0.95, 0.88, 0.72)), ("grey", (0.7, 0.72, 0.72)), ("yellow", (0.95, 0.85, 0.55)), ("blue", (0.62, 0.7, 0.8)))}
M_BARN = {"red": _cm("barn_red", "beige_wall_001", (0.62, 0.09, 0.07), 0.85, 0.0, 2.0), "white": _cm("barn_white", "beige_wall_001", (1.0, 1.0, 0.97), 0.85, 0.0, 2.0),
          "grey": _cm("barn_grey", "wood_planks_grey", (0.75, 0.72, 0.68), 0.9, 0.0, 2.0)}
M_OLDWOOD = _cm("oldwood", "wood_planks_grey", (0.62, 0.58, 0.52), 0.95, 0.0, 2.0)
M_TRIM = _cm("trim", "", (0.92, 0.92, 0.9), 0.7)
M_SHINGLE = _cm("shingle", "grey_roof_01", (0.55, 0.52, 0.5), 0.9, 0.0, 2.0)
M_TIN = _cm("tin", "corrugated_iron", (0.75, 0.76, 0.78), 0.55, 0.6, 1.5)
M_RUST = _cm("rust", "rusty_metal_02", (0.9, 0.75, 0.65), 0.85, 0.4, 2.0)
M_RUST2 = _cm("rust2", "rusty_metal_04", (0.85, 0.8, 0.75), 0.85, 0.4, 2.0)
M_CONC = _cm("concrete", "concrete_wall_008", (0.82, 0.8, 0.76), 0.9, 0.0, 3.0)
M_STEEL = _cm("galv", "", (0.72, 0.74, 0.76), 0.4, 0.8)
M_DARK = _cm("dark", "", (0.03, 0.035, 0.04), 0.3, 0.0)
M_GLASS = glass("cs_glass")
M_GRAVEL = _cm("gravel", "gravel_ground_01", (0.85, 0.82, 0.78), 0.95, 0.0, 3.0)
M_DIRT = _cm("dirt", "brown_mud_02", (0.75, 0.62, 0.5), 0.95, 0.0, 3.0)
M_DIRT2 = _cm("dirt2", "dirt", (0.85, 0.78, 0.68), 0.95, 0.0, 3.0)
M_CAP = _cm("capgrass", "grass_ground", (0.5, 0.62, 0.35), 0.95, 0.0, 2.5)
M_PLY = _cm("plywood", "plywood", (0.85, 0.75, 0.6), 0.85, 0.0, 1.5)
M_HAY = _cm("hay", "plywood", (0.95, 0.78, 0.42), 0.95, 0.0, 0.8)
M_WHITE = _cm("white", "", (0.9, 0.9, 0.88), 0.45, 0.1)
M_YEL = _cm("cat_yellow", "", (0.85, 0.6, 0.05), 0.5, 0.2)
M_TRAC = {"green": _cm("trac_green", "", (0.08, 0.3, 0.08), 0.45, 0.2), "red": _cm("trac_red", "", (0.55, 0.05, 0.03), 0.45, 0.2),
          "blue": _cm("trac_blue", "", (0.05, 0.15, 0.45), 0.45, 0.2)}
M_TIRE = _cm("tire", "", (0.02, 0.02, 0.02), 0.85)
M_HULKS = [_cm("hulk%d" % i, "rusty_metal_02", t, 0.8, 0.3, 2.0) for i, t in enumerate(((0.9, 0.5, 0.4), (0.5, 0.55, 0.7), (0.7, 0.7, 0.65), (0.4, 0.5, 0.35), (0.9, 0.85, 0.7)))]
M_LITTER = [_cm("trash%d" % i, "", t, 0.8) for i, t in enumerate(((0.8, 0.8, 0.78), (0.1, 0.12, 0.3), (0.6, 0.1, 0.08), (0.08, 0.08, 0.08), (0.75, 0.7, 0.3)))]
M_PRODUCE = [_cm("prod%d" % i, "", t, 0.7) for i, t in enumerate(((0.7, 0.08, 0.04), (0.9, 0.45, 0.05), (0.25, 0.45, 0.1), (0.85, 0.75, 0.15)))]


def crop_mat(crop, ang, _cache={}):
    """soil texture with procedural crop rows (Wave texture bands along the field direction)"""
    k = (crop, int(round(ang / (math.pi / 16))) % 16)
    if k in _cache: return _cache[k]
    sp, plant, cover, soil = {"corn": (0.76, (0.05, 0.16, 0.02), 0.6, (0.42, 0.32, 0.22)), "soy": (0.38, (0.07, 0.19, 0.03), 0.7, (0.42, 0.32, 0.22)),
                              "wheat": (0.19, (0.55, 0.44, 0.18), 0.86, (0.55, 0.45, 0.33)), "plowed": (0.9, (0.3, 0.22, 0.15), 0.35, (0.42, 0.32, 0.24)),
                              "hay": (5.5, (0.3, 0.36, 0.1), 0.88, (0.22, 0.28, 0.1)), "fallow": (1.4, (0.36, 0.35, 0.2), 0.92, (0.45, 0.42, 0.3))}[crop]
    m = bpy.data.materials.new("cs_crop_%s_%d" % k); m.use_nodes = True; nt = m.node_tree; N, Lk = nt.nodes, nt.links
    bsdf = N["Principled BSDF"]
    col, rs, nrm = surface(nt, "brown_mud_02", soil, 3.0, 0.95, 0.0)
    tc = N.new("ShaderNodeTexCoord"); mp = N.new("ShaderNodeMapping"); mp.inputs["Rotation"].default_value = (0, 0, -k[1] * math.pi / 16)
    Lk.new(tc.outputs["Object"], mp.inputs["Vector"])
    wv = N.new("ShaderNodeTexWave"); wv.wave_type = "BANDS"; wv.bands_direction = "Y"; wv.inputs["Scale"].default_value = 0.314 / sp
    wv.inputs["Distortion"].default_value = 0.6; wv.inputs["Detail"].default_value = 1.5
    Lk.new(mp.outputs["Vector"], wv.inputs["Vector"])
    mr = N.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 1 - cover - 0.1; mr.inputs["From Max"].default_value = 1 - cover + 0.1
    Lk.new(wv.outputs["Fac"], mr.inputs["Value"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.025; nz.inputs["Detail"].default_value = 4; Lk.new(tc.outputs["Object"], nz.inputs["Vector"])
    pm = N.new("ShaderNodeMix"); pm.data_type = "RGBA"; pm.inputs["A"].default_value = (*[c * 0.7 for c in plant], 1); pm.inputs["B"].default_value = (*[min(1, c * 1.25) for c in plant], 1)
    Lk.new(nz.outputs["Fac"], pm.inputs["Factor"])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"
    if col is not None: Lk.new(col, mx.inputs["A"])
    else: mx.inputs["A"].default_value = (*soil, 1)
    nz2 = N.new("ShaderNodeTexNoise"); nz2.inputs["Scale"].default_value = 1.6; nz2.inputs["Detail"].default_value = 6; nz2.inputs["Roughness"].default_value = 0.7
    Lk.new(tc.outputs["Object"], nz2.inputs["Vector"])
    gate = N.new("ShaderNodeMapRange"); gate.inputs["From Min"].default_value = 0.3; gate.inputs["From Max"].default_value = 0.55
    Lk.new(nz2.outputs["Fac"], gate.inputs["Value"])                       # plants break up along the row (gaps, clumps)
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; Lk.new(mr.outputs["Result"], mul.inputs[0]); Lk.new(gate.outputs["Result"], mul.inputs[1])
    pm2 = N.new("ShaderNodeMix"); pm2.data_type = "RGBA"; pm2.blend_type = "MULTIPLY"; pm2.inputs["Factor"].default_value = 0.6
    Lk.new(pm.outputs["Result"], pm2.inputs["A"]); Lk.new(nz2.outputs["Color"], pm2.inputs["B"])
    Lk.new(pm2.outputs["Result"], mx.inputs["B"]); Lk.new(mul.outputs["Value"], mx.inputs["Factor"])
    Lk.new(mx.outputs["Result"], bsdf.inputs["Base Color"]); bsdf.inputs["Roughness"].default_value = 0.95
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.5; Lk.new(mul.outputs["Value"], bp.inputs["Height"]); Lk.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    _cache[k] = m
    return m


# ---------------------------------------------------------------- geometry helpers (local frame: a across, b toward the front)
class Fr:
    def __init__(s, x, y, r, z=None):
        s.x, s.y = x, y; s.f = (math.cos(r), math.sin(r)); s.s = (math.sin(r), -math.cos(r)); s.z = TZ(x, y) if z is None else z

    def P(s, a, b, z=0.0): return (s.x + s.s[0] * a + s.f[0] * b, s.y + s.s[1] * a + s.f[1] * b, s.z + z)

    def xy(s, a, b): return (s.x + s.s[0] * a + s.f[0] * b, s.y + s.s[1] * a + s.f[1] * b)


def bx(F, m, a, b, w, d, z0, z1, rot=0.0):
    ca, sa = math.cos(rot), math.sin(rot)
    def Q(u, v, z): return F.P(a + u * ca - v * sa, b + u * sa + v * ca, z)
    V = [Q(-w / 2, -d / 2, z0), Q(w / 2, -d / 2, z0), Q(w / 2, d / 2, z0), Q(-w / 2, d / 2, z0), Q(-w / 2, -d / 2, z1), Q(w / 2, -d / 2, z1), Q(w / 2, d / 2, z1), Q(-w / 2, d / 2, z1)]
    CS.add(m, V, [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7], [0, 3, 2, 1]])


def cyl(F, m, a, b, r, z0, z1, n=16, top=None, r1=None, capm=None):
    """vertical cylinder (tapered to r1); top: None flat, ("cone", rise), ("dome", rise)"""
    r1 = r if r1 is None else r1
    R0 = [F.P(a + r * math.cos(2 * math.pi * i / n), b + r * math.sin(2 * math.pi * i / n), z0) for i in range(n)]
    R1 = [F.P(a + r1 * math.cos(2 * math.pi * i / n), b + r1 * math.sin(2 * math.pi * i / n), z1) for i in range(n)]
    CS.add(m, R0 + R1, [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)])
    cm = capm or m
    if top is None:
        CS.add(cm, R1, [list(range(n))])
    elif top[0] == "cone":
        CS.add(cm, R1 + [F.P(a, b, z1 + top[1])], [[i, (i + 1) % n, n] for i in range(n)])
    else:
        rings = [R1]
        for k in range(1, 5):
            t = k / 5; rr = r1 * math.cos(t * math.pi / 2); zz = z1 + top[1] * math.sin(t * math.pi / 2)
            rings.append([F.P(a + rr * math.cos(2 * math.pi * i / n), b + rr * math.sin(2 * math.pi * i / n), zz) for i in range(n)])
        V = [p for rg in rings for p in rg] + [F.P(a, b, z1 + top[1])]
        Fc = [[k * n + i, k * n + (i + 1) % n, (k + 1) * n + (i + 1) % n, (k + 1) * n + i] for k in range(4) for i in range(n)]
        Fc += [[4 * n + i, 4 * n + (i + 1) % n, 5 * n] for i in range(n)]
        CS.add(cm, V, Fc)


def hcyl(F, m, a, b, z, r, L, rot, n=12):
    """horizontal cylinder (round bale, wheel, pipe) along local direction rot"""
    ca, sa = math.cos(rot), math.sin(rot); px, py = -sa, ca
    V = []
    for e in (-L / 2, L / 2):
        for i in range(n):
            t = 2 * math.pi * i / n; u = r * math.cos(t); zz = z + r * math.sin(t)
            V.append(F.P(a + ca * e + px * u, b + sa * e + py * u, zz))
    CS.add(m, V, [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)] + [list(range(n))[::-1], list(range(n, 2 * n))])


def gable(F, mw, mr, a, b, w, d, h, rise, ov=0.4, gambrel=False, roof_frac=1.0, lean=0.0, mtrim=None):
    """walls w (across) x d (deep), ridge along d; gambrel = barn roof (two pitches); roof_frac < 1 drops roof bays (ruin)"""
    hw, hd = w / 2, d / 2
    def Q(u, v, z): return F.P(a + u + lean * z, b + v, z)
    V = [Q(-hw, -hd, -0.3), Q(hw, -hd, -0.3), Q(hw, hd, -0.3), Q(-hw, hd, -0.3), Q(-hw, -hd, h), Q(hw, -hd, h), Q(hw, hd, h), Q(-hw, hd, h)]
    CS.add(mw, V, [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    prof = [(-hw - ov, h - 0.25), (-hw * 0.55, h + rise * 0.7), (0, h + rise), (hw * 0.55, h + rise * 0.7), (hw + ov, h - 0.25)] if gambrel else [(-hw - ov, h - 0.3), (0, h + rise), (hw + ov, h - 0.3)]
    for v0 in (-hd, hd):                                   # gable-end infill
        pts = [Q(u if abs(u) <= hw else math.copysign(hw, u), v0, z if abs(u) <= hw else h) for u, z in prof]
        CS.add(mw, pts, [list(range(len(pts)))] if v0 > 0 else [list(range(len(pts)))[::-1]])
    nb = max(1, int(d / 3.0)); bays = [k for k in range(nb) if _csr.random() < roof_frac] if roof_frac < 1 else range(nb)
    for k in bays:
        v0, v1 = -hd - ov + (d + 2 * ov) * k / nb, -hd - ov + (d + 2 * ov) * (k + 1) / nb
        for (u0, z0), (u1, z1) in zip(prof, prof[1:]):
            CS.add(mr, [Q(u0, v0, z0), Q(u1, v0, z1), Q(u1, v1, z1), Q(u0, v1, z0)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    if mtrim:
        for v0 in (-hd - 0.02, hd + 0.02):
            for u in (-hw, hw): CS.add(mtrim, [Q(u - 0.12, v0, 0), Q(u + 0.12, v0, 0), Q(u + 0.12, v0, h), Q(u - 0.12, v0, h)], [[0, 1, 2, 3], [3, 2, 1, 0]])


def panel(F, m, a, b, w, z0, z1, face=1, off=0.05):
    """flat rectangle on a wall facing local +b (face=1) or -b"""
    bb = b + face * off
    CS.add(m, [F.P(a - w / 2, bb, z0), F.P(a + w / 2, bb, z0), F.P(a + w / 2, bb, z1), F.P(a - w / 2, bb, z1)], [[0, 1, 2, 3] if face > 0 else [3, 2, 1, 0]])


def ground(geom, m, dz=0.06):
    g = geom.intersection(area).difference(roads.buffer(0.3))
    if g.is_empty: return
    NOGRASS.append(g); drape("cs_" + m.name, g, m, "ground", dz=dz)


def ok_here(x, y, r):
    if not _AREA_P.contains(Point(x, y)): return False
    c = Point(x, y).buffer(r)
    if _FOOT_PP and _FOOT_PP.intersects(c): return False
    if _ROAD_PP.intersects(Point(x, y).buffer(r * 0.6)): return False
    return True


def foot_add(F, w, d):
    CS_FOOT.append(Polygon([F.xy(-w / 2, -d / 2), F.xy(w / 2, -d / 2), F.xy(w / 2, d / 2), F.xy(-w / 2, d / 2)]))


# ---------------------------------------------------------------- the kinds
def farmstead(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"])
    sid = M_SIDING[r.choice(list(M_SIDING))]
    # farmhouse near the road, barn and outbuildings behind
    ha, hb = r.uniform(-16, -8), r.uniform(14, 20)
    H = Fr(*F.xy(ha, hb), it["r"] + r.choice([0, 0, math.pi / 2]), F.z)
    gable(H, sid, M_SHINGLE, 0, 0, 9.0, 11.0, 5.8, 3.2, ov=0.5, mtrim=M_TRIM)
    for wa in (-2.6, 0.0, 2.6):
        for zz in (1.0, 3.9): panel(H, M_DARK, wa, 5.5, 1.0, zz, zz + 1.4)
    bx(H, M_TRIM, 0, 6.6, 9.0, 2.2, 2.6, 2.75); [bx(H, M_TRIM, u, 7.5, 0.18, 0.18, 0, 2.6) for u in (-4.3, -1.5, 1.5, 4.3)]
    bx(H, M_CONC, 0, 6.6, 9.0, 2.2, -0.2, 0.45)
    foot_add(H, 10, 14)
    barn = M_BARN[it.get("barn", "red")]
    Bf = Fr(*F.xy(r.uniform(4, 14), r.uniform(-22, -10)), it["r"] + r.choice([0, math.pi / 2]), F.z)
    bw, bd = r.uniform(12, 15), r.uniform(20, 30)
    gable(Bf, barn, M_TIN if r.random() < 0.6 else M_SHINGLE, 0, 0, bw, bd, 5.0, 6.5, ov=0.5, gambrel=True, mtrim=M_TRIM)
    panel(Bf, M_OLDWOOD, 0, bd / 2, 4.2, 0, 4.2); panel(Bf, M_DARK, 0, bd / 2, 1.6, 7.0, 8.6)
    foot_add(Bf, bw + 1, bd + 1)
    sa, sb = Bf.xy(bw / 2 + 3.6, -bd / 2 + 4)
    S_ = Fr(sa, sb, 0, F.z)
    if r.random() < 0.7: cyl(S_, M_CONC if r.random() < 0.6 else _cm("harvestore", "", (0.08, 0.14, 0.3), 0.35, 0.3), 0, 0, 3.0, -0.3, r.uniform(14, 22), top=("dome", 2.6), capm=M_STEEL)
    for k in range(r.choice([0, 2, 3])):                  # corrugated grain bins in a row
        gx, gy = F.xy(r.uniform(-34, -26) + 0, -18 - k * 10)
        G_ = Fr(gx, gy, 0, F.z); cyl(G_, M_TIN, 0, 0, 4.2, -0.3, 6.5, n=20, top=("cone", 2.6), capm=M_STEEL)
    if r.random() < 0.75:
        Ms = Fr(*F.xy(r.uniform(-30, -20), r.uniform(-40, -30)), it["r"] + math.pi / 2, F.z)
        gable(Ms, M_TIN, M_TIN, 0, 0, 14, 24, 4.6, 1.6, ov=0.3); panel(Ms, M_DARK, 0, 12, 6.0, 0, 4.0)
        foot_add(Ms, 15, 25)
    # gravel drive from the road and a yard round the buildings
    rx, ry = it.get("rx", F.x), it.get("ry", F.y)
    yard = Polygon([F.xy(-40, -46), F.xy(20, -46), F.xy(20, 8), F.xy(-40, 8)]).buffer(4)
    drive = LineString([(rx, ry), F.xy(-2, 10), F.xy(-6, -10)]).buffer(2.0)
    ground(drive.union(yard.difference(Polygon([F.xy(-40, -46), F.xy(20, -46), F.xy(20, -10), F.xy(-40, -10)]))), M_GRAVEL)
    for k in range(r.randint(4, 9)):                       # yard trees, a windbreak behind
        CS_TREES.append((*F.xy(r.uniform(-30, 24), r.uniform(22, 32) if k < 3 else r.uniform(-60, -52)), r.uniform(10, 19)))
    if globals().get("CAMPUS_PROPS") is not None and r.random() < 0.8:
        CAMPUS_PROPS.append(("fleet", *F.xy(-6, 2), it["r"] + math.pi / 2))


def abandoned_barn(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"] + r.uniform(-0.4, 0.4))
    w, d = r.uniform(10, 14), r.uniform(16, 26)
    gable(F, M_OLDWOOD, M_RUST2, 0, 0, w, d, r.uniform(4, 5.5), r.uniform(4.5, 6.5), ov=0.4, gambrel=r.random() < 0.5, roof_frac=r.uniform(0.35, 0.75), lean=r.uniform(-0.04, 0.04))
    panel(F, M_DARK, 0, d / 2, 4.0, 0, 3.8); foot_add(F, w + 1, d + 1)
    for k in range(r.randint(3, 8)):                       # fallen boards and junk
        bx(F, M_OLDWOOD, r.uniform(-w, w), r.uniform(-d, d), r.uniform(0.2, 0.3), r.uniform(2, 4), 0, 0.05, rot=r.uniform(0, 3))
    CS_TREES.extend((*F.xy(r.uniform(-w, w), r.uniform(-d * 0.8, d * 0.8)), r.uniform(5, 11)) for _ in range(r.randint(1, 4)))


def trailer(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"] + math.pi / 2 + r.uniform(-0.2, 0.2))
    L_, W_ = r.uniform(16, 20), 4.3
    sid = r.choice([M_SIDING["white"], M_SIDING["cream"], M_SIDING["grey"]])
    bx(F, M_RUST, 0, 0, W_, L_, 0.0, 0.7)
    bx(F, sid, 0, 0, W_, L_, 0.7, 3.4); bx(F, M_RUST2, 0, 0, W_ + 0.15, L_ + 0.15, 3.4, 3.55)
    for k in range(int(L_ / 4)):
        b_ = -L_ / 2 + 2 + k * 4
        for sg in (-1, 1): CS.add(M_DARK, [F.P(sg * (W_ / 2 + 0.03), b_ - 0.6, 1.5), F.P(sg * (W_ / 2 + 0.03), b_ + 0.6, 1.5), F.P(sg * (W_ / 2 + 0.03), b_ + 0.6, 2.6), F.P(sg * (W_ / 2 + 0.03), b_ - 0.6, 2.6)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    bx(F, M_CONC, -W_ / 2 - 0.6, 0, 1.0, 1.2, 0, 0.6); bx(F, M_PLY, -W_ / 2 - 1.5, 0, 1.8, 2.0, 0.6, 0.7)
    foot_add(F, W_ + 1, L_ + 1)
    if r.random() < 0.6: Sh = Fr(*F.xy(r.uniform(5, 8), r.uniform(-6, 6)), it["r"], F.z); gable(Sh, M_PLY, M_RUST, 0, 0, 3.0, 3.6, 2.2, 0.8)
    if globals().get("CAMPUS_PROPS") is not None and r.random() < 0.6: CAMPUS_PROPS.append(("fleet", *F.xy(-6, r.uniform(-5, 5)), it["r"] + r.uniform(0, 6)))
    for k in range(r.randint(2, 6)): bx(F, r.choice(M_LITTER + M_HULKS), r.uniform(-8, 8), r.uniform(-12, 12), r.uniform(0.4, 1.4), r.uniform(0.4, 1.4), 0, r.uniform(0.2, 0.9), rot=r.uniform(0, 3))
    ground(Point(F.x, F.y).buffer(L_ * 0.7), M_DIRT2, 0.05)


def shack(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"] + r.uniform(-0.3, 0.3))
    w, d, h = r.uniform(3.5, 5), r.uniform(4, 6), r.uniform(2.4, 2.9)
    bx(F, r.choice([M_PLY, M_OLDWOOD]), 0, 0, w, d, -0.1, h)
    CS.add(M_RUST, [F.P(-w / 2 - 0.3, -d / 2 - 0.3, h + 0.1), F.P(w / 2 + 0.3, -d / 2 - 0.3, h + 0.1), F.P(w / 2 + 0.3, d / 2 + 0.3, h + 0.6), F.P(-w / 2 - 0.3, d / 2 + 0.3, h + 0.6)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    panel(F, M_DARK, 0, d / 2, 0.9, 0, 2.0); foot_add(F, w, d)
    for k in range(r.randint(1, 5)): bx(F, r.choice(M_LITTER + M_HULKS), r.uniform(-6, 6), r.uniform(-6, 6), r.uniform(0.3, 1.2), r.uniform(0.3, 1.2), 0, r.uniform(0.2, 0.8), rot=r.uniform(0, 3))
    CS_TREES.extend((*F.xy(r.uniform(-9, 9), r.uniform(-14, -7)), r.uniform(7, 14)) for _ in range(r.randint(1, 3)))


def hulk(F, a, b, z, rot, r):
    m = r.choice(M_HULKS)
    bx(F, m, a, b, 1.8, 4.5, z, z + 0.75, rot=rot); bx(F, m, a, b + 0.2, 1.6, 2.3, z + 0.75, z + 1.3, rot=rot)


def junkyard(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"]); W_, D_ = r.uniform(110, 140), r.uniform(80, 110)
    cs_ = [(-W_ / 2, -D_ / 2), (W_ / 2, -D_ / 2), (W_ / 2, D_ / 2), (-W_ / 2, D_ / 2)]
    for (a0, b0), (a1, b1) in zip(cs_, cs_[1:] + cs_[:1]):                 # corrugated sheet fence
        n = int(math.hypot(a1 - a0, b1 - b0) / 3)
        for k in range(n):
            t0, t1 = k / n, (k + 1) / n
            if b0 == b1 == D_ / 2 and abs(a0 + (a1 - a0) * (t0 + t1) / 2) < 6: continue    # the gate
            CS.add(r.choice([M_TIN, M_RUST, M_RUST2]), [F.P(a0 + (a1 - a0) * t0, b0 + (b1 - b0) * t0, 0), F.P(a0 + (a1 - a0) * t1, b0 + (b1 - b0) * t1, 0),
                                                       F.P(a0 + (a1 - a0) * t1, b0 + (b1 - b0) * t1, 2.4), F.P(a0 + (a1 - a0) * t0, b0 + (b1 - b0) * t0, 2.4)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    ground(Polygon([F.xy(a, b) for a, b in cs_]), M_DIRT2, 0.05)
    for row in range(int((D_ - 20) / 9)):                 # rows of car hulks, some stacked
        b_ = -D_ / 2 + 8 + row * 9
        for k in range(int((W_ - 30) / 2.4)):
            a_ = -W_ / 2 + 6 + k * 2.4
            if r.random() < 0.15: continue
            for lv in range(r.choice([1, 1, 2, 3])): hulk(F, a_, b_, lv * 1.35, math.pi / 2 + r.uniform(-0.15, 0.15), r)
    for k in range(4):                                     # scrap heaps
        pa, pb = W_ / 2 - 14, -D_ / 2 + 12 + k * 14
        for j in range(30): bx(F, r.choice([M_RUST, M_RUST2, M_STEEL]), pa + r.gauss(0, 3), pb + r.gauss(0, 3), r.uniform(0.3, 2), r.uniform(0.3, 2), 0, r.uniform(0.3, 3.5), rot=r.uniform(0, 3))
    bx(F, M_YEL, W_ / 2 - 25, D_ / 2 - 15, 3, 5, 0, 3); CS.add(M_YEL, [F.P(W_ / 2 - 25, D_ / 2 - 15, 3), F.P(W_ / 2 - 24.6, D_ / 2 - 15, 3), F.P(W_ / 2 - 30, D_ / 2 - 28, 16), F.P(W_ / 2 - 30.4, D_ / 2 - 28, 16)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    O = Fr(*F.xy(-W_ / 2 + 10, D_ / 2 - 8), it["r"], F.z); gable(O, M_SIDING["grey"], M_RUST, 0, 0, 6, 9, 2.8, 0.8)
    CS_FOOT.append(Polygon([F.xy(a, b) for a, b in cs_]))


def gas_station(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"])
    bx(F, M_SIDING["white"], -6, -8, 10, 8, -0.2, 4.0); bx(F, M_RUST2, -6, -8, 10.4, 8.4, 4.0, 4.4)
    for u in (-9, -6, -3): panel(F, M_PLY, u, -4, 2.2, 0.9, 2.6)
    for u in (-6, 6):
        for v in (-1.5, 5.5): bx(F, M_STEEL, u, v + 4, 0.35, 0.35, 0, 4.8)
    bx(F, M_WHITE, 0, 6, 15, 9, 4.8, 5.6)
    for u in (-3, 3): bx(F, M_CONC, u, 6, 1.2, 5, 0, 0.2); bx(F, M_RUST, u, 6, 0.8, 1.0, 0.2, 1.9)
    ground(Polygon([F.xy(-14, -14), F.xy(14, -14), F.xy(14, 16), F.xy(-14, 16)]), MAT_ASPH, 0.05)
    foot_add(F, 11, 9)
    for k in range(r.randint(0, 3)): CS_TREES.append((*F.xy(r.uniform(-12, 12), r.uniform(-12, 12)), r.uniform(3, 7)))


def elevator(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"]); h = r.uniform(28, 36)
    n = r.choice([4, 6, 8])
    for k in range(n):
        a_ = -9 + (k % (n // 2)) * 8.4
        b_ = -8 + (k // (n // 2)) * 8.4
        cyl(F, M_CONC, a_, b_, 4.1, -0.3, h, n=20)
    a_end = -9 + (n // 2) * 8.4
    bx(F, M_CONC, a_end, -3.8, 8, 10, -0.3, h + 10); bx(F, M_TIN, a_end, -3.8, 8.4, 10.4, h + 10, h + 11.5)
    bx(F, M_CONC, -14 + 0, -3.8, 34, 6, h, h + 3.5)
    for k in range(3): cyl(F, M_TIN, a_end + 16, -18 + k * 16, 7.5, -0.3, 13, n=24, top=("cone", 4), capm=M_STEEL)
    ground(Polygon([F.xy(-22, -30), F.xy(40, -30), F.xy(40, 18), F.xy(-22, 18)]), M_GRAVEL)
    CS_FOOT.append(Polygon([F.xy(-22, -30), F.xy(40, -30), F.xy(40, 18), F.xy(-22, 18)]))


def stand(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"])
    for u in (-2, 2):
        for v in (-1.4, 1.4): bx(F, M_OLDWOOD, u, v, 0.15, 0.15, 0, 2.5 if v > 0 else 2.2)
    CS.add(M_TIN, [F.P(-2.4, -1.8, 2.15), F.P(2.4, -1.8, 2.15), F.P(2.4, 1.8, 2.55), F.P(-2.4, 1.8, 2.55)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    bx(F, M_PLY, 0, 1.0, 4.0, 1.0, 0.8, 0.9)
    for k in range(8): bx(F, r.choice(M_PRODUCE), -1.7 + k * 0.48, 1.0, 0.4, 0.35, 0.9, 1.05 + r.uniform(0, 0.1))
    _sign(F, "FRESH PRODUCE", 0, 2.4, 3.0, 2.6, "#ffffff", "#2c6b2f")


_SIGNI = 0


def _sign(F, text, a, b, w, z, fg, bg, sub=None, weathered=0.0, both=False):
    global _SIGNI
    _SIGNI += 1
    f_ = os.path.join(WORK, "photoreal", "assets", "field_numbers", "cs_sign_%d.png" % (shash((text, sub, fg, bg, round(weathered, 1))) % 1000000))
    if not os.path.exists(f_):
        from PIL import Image as _I, ImageDraw as _D, ImageFont as _Fn
        W_, H_ = (2048, 600) if sub else (2048, 400)
        im = _I.new("RGB", (W_, H_), tuple(int(bg[i:i + 2], 16) for i in (1, 3, 5))); dr = _D.Draw(im)
        fnt = _Fn.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 230 if sub else 240)
        while dr.textlength(text, font=fnt) > 1900: fnt = fnt.font_variant(size=fnt.size - 10)
        dr.text((W_ // 2, int(H_ * (0.38 if sub else 0.5))), text, font=fnt, fill=tuple(int(fg[i:i + 2], 16) for i in (1, 3, 5)), anchor="mm")
        if sub:
            f2 = _Fn.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 110)
            while dr.textlength(sub, font=f2) > 1900: f2 = f2.font_variant(size=f2.size - 6)
            dr.text((W_ // 2, int(H_ * 0.8)), sub, font=f2, fill=tuple(int(fg[i:i + 2], 16) for i in (1, 3, 5)), anchor="mm")
        if weathered:                                      # sun-bleached, peeling
            import numpy as _np
            arr = _np.asarray(im).astype(float); rr = _np.random.default_rng(len(text))
            arr = arr * (1 - weathered * 0.35) + 200 * weathered * 0.35
            for _ in range(int(60 * weathered)):
                x_, y_ = rr.integers(0, W_), rr.integers(0, H_); arr[max(0, y_ - 40):y_ + 40, max(0, x_ - 70):x_ + 70] = arr[max(0, y_ - 40):y_ + 40, max(0, x_ - 70):x_ + 70] * 0.4 + 150 * 0.6
            im = _I.fromarray(arr.clip(0, 255).astype("uint8"))
        im.save(f_)
    m = bpy.data.materials.new("cs_sign_%d" % _SIGNI); m.use_nodes = True; nt_ = m.node_tree
    tx = nt_.nodes.new("ShaderNodeTexImage"); tx.image = img(f_); b_ = nt_.nodes["Principled BSDF"]
    nt_.links.new(tx.outputs["Color"], b_.inputs["Base Color"]); b_.inputs["Roughness"].default_value = 0.7
    h_ = w * (600 / 2048 if sub else 400 / 2048)
    CS.add(m, [F.P(a + w / 2, b + 0.08, z), F.P(a - w / 2, b + 0.08, z), F.P(a - w / 2, b + 0.08, z + h_), F.P(a + w / 2, b + 0.08, z + h_)], [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]])
    if both:                                               # double-faced (billboards read from both directions)
        CS.add(m, [F.P(a - w / 2, b - 0.2, z), F.P(a + w / 2, b - 0.2, z), F.P(a + w / 2, b - 0.2, z + h_), F.P(a - w / 2, b - 0.2, z + h_)], [[0, 1, 2, 3]], [[(0, 0), (1, 0), (1, 1), (0, 1)]])
    bx(F, M_OLDWOOD, a, b, w + 0.2, 0.12, z - 0.1, z + h_ + 0.1)


ADS = [("SWEET CORN", "2 MILES AHEAD", "#f5d020", "#1d5e2a"), ("FIREWORKS", "NEXT EXIT  -  OPEN ALL YEAR", "#ffe14a", "#b0161b"),
       ("INJURED?", "CALL 1-800-555-0199", "#ffffff", "#123c8c"), ("LAND FOR SALE", "40 ACRES  419-555-0142", "#111111", "#f2f2ec"),
       ("U-PICK STRAWBERRIES", "JUNE - JULY", "#c8102e", "#fff7ea"), ("FRESH EGGS", "NEXT RIGHT", "#3b2a14", "#f4e3b5"),
       ("BUCKLE UP", "EVERY TRIP. EVERY TIME.", "#ffffff", "#0f5132"), ("YOUR AD HERE", "419-555-0110", "#111111", "#ffffff"),
       ("TRUCK PARTS", "USED & NEW  -  EXIT 7", "#ffffff", "#333333"), ("PANCAKE BREAKFAST", "SUNDAY 7 - 11 AM  FIRE HALL", "#5a2d0c", "#ffd98a"),
       ("STORAGE UNITS", "FIRST MONTH FREE  419-555-0177", "#ffffff", "#e0631a"), ("PUMPKIN PATCH", "HAYRIDES  -  CORN MAZE", "#ffffff", "#d2691e")]


def billboard(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"] + math.pi / 2)
    for u in (-3.5, 3.5): cyl(F, M_STEEL, u, 0, 0.3, -0.3, 6.2, n=8)
    bx(F, M_STEEL, 0, 0.6, 14.8, 0.9, 5.9, 6.0)
    bx(F, M_RUST2, 0, -0.05, 14.8, 0.1, 6.0, 10.4)
    if r.random() < 0.18: return                           # an empty, rusting frame
    t, s_, fg, bg = ADS[it.get("ad", 0) % len(ADS)]
    _sign(F, t, 0, 0.02, 14.6, 6.05, fg, bg, sub=s_, weathered=r.choice([0.0, 0.0, 0.3, 0.6]), both=True)


def pond(it):
    r = random.Random(it["s"]); R = it["rad"]; F = Fr(it["x"], it["y"], it["r"])
    pts = []
    for k in range(28):
        t = 2 * math.pi * k / 28; rr = R * (1 + 0.18 * math.sin(3 * t + r.uniform(0, 6)) + 0.1 * math.sin(5 * t))
        pts.append(F.xy(rr * math.cos(t), rr * 0.7 * math.sin(t)))
    pg = Polygon(pts).buffer(0)
    zw = min(TZ(x, y) for x, y in pts) - 0.35
    rim = pg.buffer(3.0).difference(pg)
    ground(rim, M_DIRT, 0.04)
    g = pg.intersection(area)
    if not g.is_empty: NOGRASS.append(g); drape("cs_pond", g, MAT_WATER, "ground", flat=zw)
    for k in range(r.randint(0, 3)): CS_TREES.append((*F.xy(R * 1.2 * math.cos(k * 2.1), R * 0.9 * math.sin(k * 2.1)), r.uniform(8, 15)))


def bales(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"])
    for k in range(it.get("n", 10)):
        a_, b_ = r.uniform(-25, 25), (k % 5) * 18 - 36 + r.uniform(-2, 2)
        if it.get("kind") == "square":
            for lv in range(r.choice([1, 2, 3])): bx(F, M_HAY, a_, b_, 1.2, 2.4, lv * 0.9, lv * 0.9 + 0.88, rot=r.uniform(-0.1, 0.1))
        else:
            hcyl(F, M_HAY, a_, b_, 0.85, 0.85, 1.5, r.uniform(0, 3.14), n=14)


def tractor(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"]); m = M_TRAC[it.get("col", "green")]
    bx(F, m, 0, 0.6, 1.2, 3.2, 1.0, 2.0); bx(F, M_GLASS, 0, -0.9, 1.7, 1.6, 2.0, 3.1); bx(F, m, 0, -0.9, 1.9, 1.8, 3.1, 3.25)
    for sg in (-1, 1):
        hcyl(F, M_TIRE, sg * 1.1, -1.0, 0.85, 0.85, 0.55, 0.0)
        hcyl(F, M_TIRE, sg * 0.95, 1.6, 0.5, 0.5, 0.35, 0.0)
    foot_add(F, 3, 5)


def turbine(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"]); h = it.get("h", 85)
    cyl(F, M_WHITE, 0, 0, 2.2, -0.5, h, n=20, r1=1.35)
    bx(F, M_WHITE, 0, -1.5, 3.6, 11, h, h + 3.8)
    hub = F.P(0, 4.3, h + 1.9)
    ph = r.uniform(0, 2 * math.pi)
    for k in range(3):
        t = ph + 2 * math.pi * k / 3; L = 42
        ca, sa = math.cos(t), math.sin(t); root, tip = 1.4, 0.4
        P = lambda e, w_: F.P(ca * e - sa * w_, 4.4, h + 1.9 + sa * e + ca * w_)
        CS.add(M_WHITE, [P(1.0, -root), P(L, -tip), P(L, tip), P(1.0, root)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    cyl(Fr(*F.xy(0, 4.3), 0, F.z), M_WHITE, 0, 0, 1.2, h + 0.8, h + 3.0, n=12)
    ground(Point(F.x, F.y).buffer(9), M_GRAVEL)
    CS_FOOT.append(Point(F.x, F.y).buffer(5))


def landfill(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"]); W_, D_, H_ = it["w"], it["d"], it["h"]
    cell = 10.0; na, nb = int(W_ / cell), int(D_ / cell)
    def hgt(a, b):
        e = min(W_ / 2 - abs(a), D_ / 2 - abs(b))
        return H_ * (0.5 - 0.5 * math.cos(math.pi * min(1.0, max(0.0, e / 70.0)))) if e > 0 else 0.0
    face = r.uniform(-0.3, 0.3)                          # the working face: raw dirt and litter on one side
    for i in range(na):
        for j in range(nb):
            a0, b0 = -W_ / 2 + i * cell, -D_ / 2 + j * cell
            q = [(a0, b0), (a0 + cell, b0), (a0 + cell, b0 + cell), (a0, b0 + cell)]
            V = [F.P(a, b, TZ(*F.xy(a, b)) - F.z + hgt(a, b) + 0.05) for a, b in q]
            raw = b0 > D_ * (0.05 + face) and a0 > -W_ * 0.15
            CS.add(M_DIRT if raw else M_CAP, V, [[0, 1, 2, 3]])
            if raw and r.random() < 0.6:
                for k in range(r.randint(2, 6)):
                    a, b = a0 + r.uniform(0, cell), b0 + r.uniform(0, cell)
                    bx(F, r.choice(M_LITTER), a, b, r.uniform(0.2, 0.8), r.uniform(0.2, 0.8), TZ(*F.xy(a, b)) - F.z + hgt(a, b), TZ(*F.xy(a, b)) - F.z + hgt(a, b) + r.uniform(0.1, 0.4), rot=r.uniform(0, 3))
            elif not raw and r.random() < 0.025:
                a, b = a0 + 5, b0 + 5; z = TZ(*F.xy(a, b)) - F.z + hgt(a, b)
                cyl(F, M_WHITE, a, b, 0.12, z, z + 1.6, n=6)
    NOGRASS.append(Polygon([F.xy(-W_ / 2, -D_ / 2), F.xy(W_ / 2, -D_ / 2), F.xy(W_ / 2, D_ / 2), F.xy(-W_ / 2, D_ / 2)]).intersection(area))
    a, b = W_ * 0.15, D_ * 0.3; z = TZ(*F.xy(a, b)) - F.z + hgt(a, b)
    dozer(F, a, b, r.uniform(0, 6.28), z=z)
    for k in range(3):                                    # dump trucks on the haul road
        dump_truck(F, -W_ / 2 - 20 + k * 16, -D_ / 2 - 15, 0.0, r)
    ground(Polygon([F.xy(-W_ / 2 - 30, -D_ / 2 - 25), F.xy(W_ / 2, -D_ / 2 - 25), F.xy(W_ / 2, -D_ / 2 - 5), F.xy(-W_ / 2 - 30, -D_ / 2 - 5)]), M_GRAVEL)
    o = Fr(*F.xy(-W_ / 2 - 15, -D_ / 2 - 35), it["r"], F.z); gable(o, M_SIDING["grey"], M_TIN, 0, 0, 6, 12, 3, 0.6)
    peri = [(-W_ / 2 - 40, -D_ / 2 - 45), (W_ / 2 + 25, -D_ / 2 - 45), (W_ / 2 + 25, D_ / 2 + 25), (-W_ / 2 - 40, D_ / 2 + 25)]
    for (a0, b0), (a1, b1) in zip(peri, peri[1:] + peri[:1]):   # chain-link perimeter: posts and a top rail
        n = int(math.hypot(a1 - a0, b1 - b0) / 4)
        for k in range(n + 1):
            pa, pb = a0 + (a1 - a0) * k / n, b0 + (b1 - b0) * k / n; z = TZ(*F.xy(pa, pb)) - F.z
            bx(F, M_STEEL, pa, pb, 0.08, 0.08, z, z + 2.2)
    CS_FOOT.append(Polygon([F.xy(a, b) for a, b in peri]))


def gravelpit(it):
    r = random.Random(it["s"]); F = Fr(it["x"], it["y"], it["r"]); W_, D_ = it["w"], it["d"]
    base = Polygon([F.xy(-W_ / 2, -D_ / 2), F.xy(W_ / 2, -D_ / 2), F.xy(W_ / 2, D_ / 2), F.xy(-W_ / 2, D_ / 2)]).buffer(20, join_style=1).buffer(-20)
    z0 = TZ(F.x, F.y)
    steps = [(0, 0.0), (14, -3.5), (28, -7.0), (42, -10.5)]
    R = [base.buffer(-ins) for ins, _ in steps]
    for k, (ins, dz) in enumerate(steps):                  # benches: each level is its ring minus the next one; vertical faces between
        if R[k].is_empty: break
        nxt = R[k + 1] if k + 1 < len(R) and not R[k + 1].is_empty else None
        terrace = R[k].difference(nxt) if nxt is not None else R[k]
        for p in polys(terrace.intersection(area)):
            for t in tris(p): CS.add(M_GRAVEL if k % 2 else M_DIRT2, [(x, y, z0 + dz + 0.05) for x, y in t], [[0, 1, 2]])
        if nxt is not None:
            for ring in polys(nxt):
                cs_ = list(ring.exterior.coords)
                for (ax_, ay_), (bx_, by_) in zip(cs_, cs_[1:]):
                    CS.add(M_DIRT2, [(ax_, ay_, z0 + dz + 0.05), (bx_, by_, z0 + dz + 0.05), (bx_, by_, z0 + steps[k + 1][1] + 0.05), (ax_, ay_, z0 + steps[k + 1][1] + 0.05)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    bot = R[-1].buffer(-6) if not R[-1].is_empty else Polygon()
    if not bot.is_empty: drape("cs_pitwater", bot.intersection(area), MAT_WATER, "ground", flat=z0 - 10.0)
    NOGRASS.append(base.intersection(area))
    # the outer cut face from the land down to the first bench is the terrace edge; cones of gravel and a conveyor
    for k in range(3):
        a, b = -W_ / 2 - 25, -D_ / 2 + 20 + k * 22
        cyl(F, M_GRAVEL, a, b, 9, -0.2, 0.0, n=18, top=("cone", 6.5))
    a, b = -W_ / 2 - 25, -D_ / 2 + 20
    P0, P1 = F.P(a + 6, b, 6.0), F.P(-W_ / 2 + 45, b + 15, -9.5)
    dx, dy = P1[0] - P0[0], P1[1] - P0[1]; L = math.hypot(dx, dy); px, py = -dy / L * 0.6, dx / L * 0.6
    CS.add(M_STEEL, [(P0[0] - px, P0[1] - py, z0 + P0[2] - F.z), (P0[0] + px, P0[1] + py, z0 + P0[2] - F.z), (P1[0] + px, P1[1] + py, z0 + P1[2] - F.z), (P1[0] - px, P1[1] - py, z0 + P1[2] - F.z)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    loader(F, -W_ / 2 + 50, 0, 0.6, z=-10.5 + z0 - F.z)
    ground(Polygon([F.xy(-W_ / 2 - 45, -D_ / 2), F.xy(-W_ / 2 - 5, -D_ / 2), F.xy(-W_ / 2 - 5, D_ / 2), F.xy(-W_ / 2 - 45, D_ / 2)]), M_GRAVEL)
    CS_FOOT.append(base.buffer(5))


exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "countryside_models.py")).read())   # detailed farm models (override the simple ones above)
KINDS = {"farmstead": (farmstead, 50), "abandoned_barn": (abandoned_barn, 16), "trailer": (trailer, 12), "shack": (shack, 6),
         "junkyard": (junkyard, 40), "gas_station": (gas_station, 14), "elevator": (elevator, 25), "stand": (stand, 4),
         "billboard": (billboard, 6), "pond": (pond, 10), "bales": (bales, 10), "tractor": (tractor, 4), "turbine": (turbine, 8),
         "landfill": (landfill, 120), "gravelpit": (gravelpit, 90)}
_cnt = {}
for it in CSP["items"]:
    fn, rr = KINDS[it["k"]]
    if not ok_here(it["x"], it["y"], it.get("rad", rr) if it["k"] == "pond" else min(rr, 20)): continue
    fn(it); _cnt[it["k"]] = _cnt.get(it["k"], 0) + 1

# crop fields: each bare farm chunk, minus roads, buildings, water, the new yards and structures
_block = unary_union([roads.buffer(3), foot.buffer(6), water.buffer(2)] + [g.buffer(3) for g in NOGRASS[-400:] if not g.is_empty] + [p.buffer(8) for p in CS_FOOT])
nf = 0
for cx, cy, crop, ang in CSP["fields"]:
    sq = sbox(cx * 200 + 3, cy * 200 + 3, cx * 200 + 197, cy * 200 + 197)
    if not area.intersects(sq): continue
    g = sq.intersection(area).difference(_block)
    if g.is_empty or g.area < 400: continue
    NOGRASS.append(g); drape("cs_field", g, crop_mat(crop, ang), "ground", dz=0.07); nf += 1; CS_FIELDS.append((g, crop, ang))

# transmission lines: lattice towers and three pairs of sagging conductors
def _tower(x, y, ang):
    """lattice transmission tower: four tapering legs, horizontal girts and X bracing on every face, braced cross-arms,
    insulator strings hanging from the arm tips, an earth-wire peak"""
    F = Fr(x, y, ang); H = 30.0
    def leg(z): k = 4.0 - (4.0 - 0.9) * z / H; return k
    for sa_ in (-1, 1):
        for sb_ in (-1, 1):
            CS.add(M_STEEL, [F.P(sa_ * 4.0 - 0.12, sb_ * 4.0, 0), F.P(sa_ * 4.0 + 0.12, sb_ * 4.0, 0), F.P(sa_ * 0.9 + 0.08, sb_ * 0.9, H), F.P(sa_ * 0.9 - 0.08, sb_ * 0.9, H)], [[0, 1, 2, 3], [3, 2, 1, 0]])
    levels = [0.6, 4.5, 8.5, 12.5, 16.0, 19.5, 22.0, 24.5, 27.0, 29.5]
    for z0, z1 in zip(levels, levels[1:]):
        k0, k1 = leg(z0), leg(z1)
        for face in range(4):                              # girt + X brace on each face
            ca, sa = [(1, 0), (0, 1), (-1, 0), (0, -1)][face]
            def Pt(t, z, k): return F.P(ca * k + (-sa) * t * k, sa * k + ca * t * k, z)
            CS.add(M_STEEL, [Pt(-1, z0, k0), Pt(1, z0, k0), Pt(1, z0 + 0.08, k0), Pt(-1, z0 + 0.08, k0)], [[0, 1, 2, 3], [3, 2, 1, 0]])
            for s0, s1 in ((-1, 1), (1, -1)):
                pa, pb = Pt(s0, z0, k0), Pt(s1, z1, k1)
                CS.add(M_STEEL, [pa, (pa[0], pa[1], pa[2] + 0.07), (pb[0], pb[1], pb[2] + 0.07), pb], [[0, 1, 2, 3], [3, 2, 1, 0]])
    for z, w in ((22, 7.0), (27, 5.5)):                    # cross-arms (top and bottom chords, diagonals)
        for sb_ in (-0.6, 0.6): bx(F, M_STEEL, 0, sb_, w * 2, 0.1, z, z + 0.12); bx(F, M_STEEL, 0, sb_, w * 2 - 1.5, 0.1, z + 1.2, z + 1.3)
        for sg in (-1, 1):
            for t in range(int(w / 1.2)):
                u0, u1 = sg * (1 + t * 1.2), sg * (1 + (t + 1) * 1.2)
                CS.add(M_STEEL, [F.P(u0, 0, z), F.P(u1, 0, z + 1.2), F.P(u1, 0, z + 1.28), F.P(u0, 0, z + 0.08)], [[0, 1, 2, 3], [3, 2, 1, 0]])
            cyl(F, _cm("insulator", "", (0.55, 0.5, 0.45), 0.3), sg * (w - 0.3), 0, 0.12, z - 1.6, z, n=8)
    CS.add(M_STEEL, [F.P(-0.9, 0, H), F.P(0.9, 0, H), F.P(0, 0, H + 3.0)], [[0, 1, 2], [2, 1, 0]])
    for sa_ in (-1, 1):
        for sb_ in (-1, 1): cyl(F, M_CONC, sa_ * 4.0, sb_ * 4.0, 0.5, -0.3, 0.6, n=10)     # footings
    return F


def _wire(p, q, sag=6.0, n=10):
    for k in range(n):
        t0, t1 = k / n, (k + 1) / n
        P0 = (p[0] + (q[0] - p[0]) * t0, p[1] + (q[1] - p[1]) * t0, p[2] + (q[2] - p[2]) * t0 - sag * 4 * t0 * (1 - t0))
        P1 = (p[0] + (q[0] - p[0]) * t1, p[1] + (q[1] - p[1]) * t1, p[2] + (q[2] - p[2]) * t1 - sag * 4 * t1 * (1 - t1))
        CS.add(M_DARK, [(P0[0], P0[1], P0[2]), (P1[0], P1[1], P1[2]), (P1[0], P1[1], P1[2] - 0.06), (P0[0], P0[1], P0[2] - 0.06)], [[0, 1, 2, 3], [3, 2, 1, 0]])


npw = 0
for run in CSP["powerlines"]:
    for i, (x, y) in enumerate(run):
        nb_ = run[i + 1] if i + 1 < len(run) else run[i - 1]
        ang = math.atan2(nb_[1] - y, nb_[0] - x)
        inside = area.buffer(200).contains(Point(x, y))
        if inside and area.contains(Point(x, y)):
            _tower(x, y, ang); npw += 1; CS_FOOT.append(Point(x, y).buffer(5))
        if i + 1 < len(run) and (inside or area.buffer(200).contains(Point(*run[i + 1]))):
            Fa, Fb = Fr(x, y, ang), Fr(*run[i + 1], ang)
            for a_, z in ((-6.7, 20.4), (6.7, 20.4), (-5.2, 25.4), (5.2, 25.4)):
                _wire(Fa.P(a_, 0, z), Fb.P(a_, 0, z))
            _wire(Fa.P(0, 0, 33.0), Fb.P(0, 0, 33.0), sag=4.0)
CS.done("countryside", "buildings")
CS_TREES += [tuple(t) for t in CSP["trees"] if X0 <= t[0] <= X1 and Y0 <= t[1] <= Y1]
CS_FOOT_P = prep(unary_union(CS_FOOT)) if CS_FOOT else None
print("countryside", _cnt, "fields", nf, "towers", npw, "extra trees", len(CS_TREES))
