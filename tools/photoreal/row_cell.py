"""Row-by-row photoreal pass (owner, 2026-12-02: "start at the top of the map and go down from there making everything
photo real, study the land, I want this to look like real life as close as we can make it"; the map is cut into 30
rows north to south, each about 976 m: tools/photoreal/map_rows.json). One cell = one row x one 1 km column.

For a cell this script studies the real land and writes everything the photoreal builder needs, then renders previews:
  1. LiDAR (USGS 2016, 0.5 m height-above-ground + ground surface) and the Ohio OSIP aerial for the box;
  2. OpenStreetMap for the box (buildings, roads, areas, lines, points);
  3. terrain: the LiDAR ground written into the work folder's 4 m DEM tiles (the builder's TZ);
  4. water: the game terrain's water (16 m) plus OSM water polygons, added to lidar/water.pkl;
  5. every OSM building measured from the LiDAR: ground, eave, top, and per-wing roof shape (gable / cross / hip /
     flat, same method as pipeline/house_fit.py), so houses get their real heights and roof forms;
  6. buildings the LiDAR shows but OSM lacks (flat-topped blobs over 30 m2 that are not tree canopy) are added;
  7. roof colour of every building sampled from the aerial (median inside the footprint) -> look.roof / blook;
  8. trees: each crown from the LiDAR canopy (local maxima outside buildings), height and crown width -> lidar/trees.json;
  9. swimming pools found in the aerial (clear blue blobs in yards) added as pool areas;
 10. builds the cell and renders a few street-level previews plus one aerial view (the .blend is not kept).
The cell folder (GCWORK/rows/NAME) keeps area.json (the studied build input) and study.json; the LiDAR grid and the
aerial are deleted once studied (disk), and any cell is re-studied with one command. Progress and counts per cell go to
tools/photoreal/rows_status.json (committed).

usage: python3 tools/photoreal/row_cell.py ROW COL [GCWORK=/home/claude/gcwork] [--no-render] [--render-only] [--keep]
       COL is the 1 km column index (x from COL*1000 to COL*1000+1000)."""
import sys, os, json, math, pickle, subprocess, glob, random, struct, zlib, time
import numpy as np, cv2
from shapely.geometry import Polygon, Point, box, shape, mapping
from shapely.ops import unary_union
import shapely
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
ROW, COL = int(sys.argv[1]), int(sys.argv[2])
GCW = next((a for a in sys.argv[3:] if not a.startswith("--")), "/home/claude/gcwork")
RENDER = "--no-render" not in sys.argv
ROWS = json.load(open(os.path.join(HERE, "map_rows.json")))
Y1 = ROWS["north"] - (ROW - 1) * ROWS["band"]; Y0 = Y1 - ROWS["band"]; X0 = COL * 1000.0; X1 = X0 + 1000.0
NAME = "r%02d_c%+03d" % (ROW, COL)
CD = os.path.join(GCW, "rows", NAME); os.makedirs(CD, exist_ok=True)
DATUM = 176.0
import shapely.affinity
for d_ in ("lidar/dem", "photoreal", "rows"): os.makedirs(os.path.join(GCW, d_), exist_ok=True)
if not os.path.exists(os.path.join(GCW, "photoreal", "assets")): os.symlink("/home/claude/photoreal/assets", os.path.join(GCW, "photoreal", "assets"))
if not os.path.exists(os.path.join(GCW, "proj")): os.symlink(REPO, os.path.join(GCW, "proj"))
for f_, init in (("lidar/trees.json", {"trees": []}), ("photoreal/transit_stops.json", [])):
    if not os.path.exists(os.path.join(GCW, f_)): json.dump(init, open(os.path.join(GCW, f_), "w"))
for f_ in ("lidar/water.pkl", "lidar/downtown_exact.pkl"):
    if not os.path.exists(os.path.join(GCW, f_)): pickle.dump([] if "water" in f_ else {}, open(os.path.join(GCW, f_), "wb"))
T0 = time.time()
def log(*a): print("[%s %4.0fs]" % (NAME, time.time() - T0), *a, flush=True)


# ---------------------------------------------------------------- 10: previews (also: --render-only, from the saved area.json)
def previews(roads, gz_at, gmed):
    rr = random.Random(ROW * 1000 + COL)
    named = [r_ for r_ in roads if r_["tags"].get("highway") in ("residential", "tertiary", "secondary", "unclassified", "primary") and len(r_["pts"]) > 1]
    cams = []
    for k in range(3):
        if not named: break
        r_ = rr.choice(named); pts = r_["pts"]; i = rr.randrange(len(pts) - 1)
        (ax, ay), (bx_, by_) = pts[i], pts[i + 1]
        if not (X0 + 60 < ax < X1 - 60 and Y0 + 60 < ay < Y1 - 60): continue
        L = math.hypot(bx_ - ax, by_ - ay) or 1; ux, uy = (bx_ - ax) / L, (by_ - ay) / L
        gz = gz_at(ax, ay)
        cams.append("%.1f,%.1f,%.1f:%.1f,%.1f,%.1f" % (ax - uy * 4, ay + ux * 4, gz + 1.7, ax + ux * 60, ay + uy * 60, gz + 2.0))
    cx_, cy_ = (X0 + X1) / 2, (Y0 + Y1) / 2
    cams.append("%.1f,%.1f,%.1f:%.1f,%.1f,%.1f" % (cx_ - 380, cy_ - 380, gmed + 220, cx_, cy_, gmed))
    outs = [os.path.join(CD, "view_%d.png" % k) for k in range(len(cams))]
    env = dict(os.environ, GC_NO_CROWD="1")
    subprocess.run(["/home/claude/bpyenv/bin/python", os.path.join(HERE, "build_downtown.py"), "--", os.path.join(CD, "area.json"), GCW,
                    os.path.join(CD, "tmp.blend"), "render=" + ";".join(outs), "cam=" + ";".join(cams), "lens=32", "res=960x540", "samples=24"],
                   env=env, stdout=open(os.path.join(CD, "build.log"), "w"), stderr=subprocess.STDOUT, timeout=6000)
    for f in glob.glob(os.path.join(CD, "tmp*.blend*")): os.remove(f)
    log("views", sum(os.path.exists(o) for o in outs), "of", len(outs))
    for f in glob.glob(os.path.join(CD, "view_*.png")):
        cv2.imwrite(f[:-4] + ".jpg", cv2.imread(f), [cv2.IMWRITE_JPEG_QUALITY, 85]); os.remove(f)


if "--render-only" in sys.argv:                          # re-render a studied cell after builder changes
    A_ = json.load(open(os.path.join(CD, "area.json")))
    def dem_z(x, y):
        ci, cj = math.floor(x / 4.0 - 0.5), math.floor(y / 4.0 - 0.5)
        f = os.path.join(GCW, "lidar", "dem", "%d_%d.npz" % (ci // 125, cj // 125))
        if not os.path.exists(f): return 0.0
        return float(np.load(f)["h"][124 - cj % 125, ci % 125]) / 100.0 + 150.0 - DATUM
    previews(A_["roads"], dem_z, dem_z((X0 + X1) / 2, (Y0 + Y1) / 2))
    sys.exit(0)


# ---------------------------------------------------------------- 1-2: fetch
M = 30.0                                                   # margin so edge buildings are measured whole
if not os.path.exists(os.path.join(CD, "hag.npz")):
    subprocess.run(["python3", os.path.join(HERE, "lidar_hag.py"), str(X0 - M), str(Y0 - M), str(X1 + M), str(Y1 + M), CD], check=True)
    subprocess.run(["rm", "-rf", os.path.join(CD, "laz"), os.path.join(CD, "hier")])
log("lidar ok")
if not os.path.exists(os.path.join(CD, "ov.jpg")):
    subprocess.run(["python3", os.path.join(HERE, "aerial_ref.py"), str(X0 - M), str(Y0 - M), str(X1 + M), str(Y1 + M), os.path.join(CD, "ov.jpg"), "0.25", "50"], check=True)
log("aerial ok")
if not os.path.exists(os.path.join(CD, "osm.json")):
    subprocess.run(["python3", os.path.join(HERE, "osm_area.py"), str(X0), str(Y0), str(X1), str(Y1), os.path.join(CD, "osm.json"), CD], check=True)
log("osm ok")
Z = np.load(os.path.join(CD, "hag.npz")); HAG = np.nan_to_num(Z["hag"]).astype(np.float32); GRD = Z["ground"].astype(np.float32)
hx0, hy0, hc = float(Z["x0"]), float(Z["y0"]), float(Z["cell"])
NY, NX = HAG.shape
def ij(x, y): return int((y - hy0) / hc), int((x - hx0) / hc)
AER = cv2.imread(os.path.join(CD, "ov.jpg")); AH, AW = AER.shape[:2]
def apx(x, y): return (int((x - (X0 - M)) / (X1 - X0 + 2 * M) * AW), int(((Y1 + M) - y) / (Y1 - Y0 + 2 * M) * AH))
D = json.load(open(os.path.join(CD, "osm.json")))

# ---------------------------------------------------------------- 3: terrain into the DEM tiles
gf = GRD.copy()
bad = ~np.isfinite(gf) | (gf > 1e6)          # lidar_hag leaves 1e9 where a whole box has no ground returns
LAKE_BED = 172.5                    # no ground returns at all (open Lake Erie): a bed just under the lake level (174.2 m)
if bad.all(): gf[:] = LAKE_BED
elif bad.any():
    idx = ndimage.distance_transform_edt(bad, return_distances=False, return_indices=True); gf = gf[tuple(idx)]
gf = ndimage.median_filter(gf, size=5)
ci0, ci1 = math.floor(X0 / 4 - 0.5) - 1, math.floor(X1 / 4 - 0.5) + 1; cj0, cj1 = math.floor(Y0 / 4 - 0.5) - 1, math.floor(Y1 / 4 - 0.5) + 1
tiles = {}
for ci in range(ci0, ci1 + 1):
    for cj in range(cj0, cj1 + 1):
        x, y = (ci + 0.5) * 4, (cj + 0.5) * 4
        i, j = ij(x, y)
        if not (0 <= i < NY and 0 <= j < NX): continue
        tk = (ci // 125, cj // 125)
        if tk not in tiles:
            f = os.path.join(GCW, "lidar", "dem", "%d_%d.npz" % tk)
            tiles[tk] = np.load(f)["h"].copy() if os.path.exists(f) else np.full((125, 125), int((DATUM - 150) * 100), np.uint16)
        gv = float(gf[i, j]); gv = LAKE_BED if not math.isfinite(gv) else gv
        tiles[tk][124 - cj % 125, ci % 125] = int(max(0, min(65000, (gv - 150.0) * 100)))
for tk, h in tiles.items(): np.savez_compressed(os.path.join(GCW, "lidar", "dem", "%d_%d.npz" % tk), h=h)
log("dem tiles", len(tiles))

# ---------------------------------------------------------------- 4: water (LiDAR voids + OSM water)
# water returns no LiDAR ground: big connected voids in the ground grid are water (the game terrain marks land past the
# county DEM as water, so it is not used here)
wm = cv2.morphologyEx(bad.astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
# the 2020s USGS ground is hydro-flattened: lakes, the bay and wide rivers are filled with flat planar triangles, so water
# is also any big region with zero curvature (a 2500 m2+ component that is at least 80% planar cells) that is level
_g = np.where(np.isfinite(GRD), GRD, np.nanmedian(GRD) if np.isfinite(GRD).any() else 0).astype(np.float64)
_m0 = np.abs(ndimage.laplace(_g)) < 0.004
_m = ndimage.binary_opening(ndimage.binary_closing(_m0, np.ones((5, 5))), np.ones((5, 5)))
_lab, _n = ndimage.label(_m)
if _n:
    _ix = np.arange(1, _n + 1); _sz = ndimage.sum(_m, _lab, _ix) * hc * hc; _dn = ndimage.mean(_m0, _lab, _ix)
    _mu = ndimage.mean(_g, _lab, _ix); _sd = ndimage.standard_deviation(_g, _lab, _ix)
    # sparse ground (e.g. over the state line) interpolates fields into planar triangles too: water must also be level
    # (a pond or river reach, std < 6 cm) or sit at Lake Erie's level (the lake, the bay, the lower Maumee)
    _flat = np.isin(_lab, _ix[(_sz > 2500) & (_dn > 0.8) & ((_sd < 0.06) | (_mu < 175.4))])
    _flat = ndimage.binary_fill_holes(ndimage.binary_closing(_flat, np.ones((9, 9))))
    wm = np.maximum(wm, _flat.astype(np.uint8))
wpolys = []
cnts, _ = cv2.findContours(wm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
for c in cnts:
    if cv2.contourArea(c) * hc * hc < 2500: continue
    p = Polygon([(hx0 + (q[0][0] + 0.5) * hc, hy0 + (q[0][1] + 0.5) * hc) for q in c]).buffer(1.0).buffer(0)
    if p.area > 2500: wpolys.append(p)
for a in D["areas"]:
    t = a["tags"]
    if t.get("natural") == "water" or t.get("waterway") == "riverbank" or t.get("water"):
        try: wpolys.append(Polygon(a["ring"]).buffer(0))
        except Exception: pass
# Lake Erie / Maumee Bay: OSM draws the lake as coastline ways (water on their right), not as a water area
from shapely.ops import linemerge, polygonize
from shapely.geometry import LineString as _LS
cl = [_LS(l["pts"]) for l in D["lines"] if l["tags"].get("natural") == "coastline" and len(l["pts"]) > 1]
reg = box(X0, Y0, X1, Y1).buffer(40, join_style=2)
if cl:
    lines = unary_union([c_.intersection(reg) for c_ in cl] + [reg.exterior])
    faces = list(polygonize(lines))
    wet = set()
    for c_ in cl:
        cs = list(c_.coords)
        for (ax, ay), (bx_, by_) in zip(cs, cs[1:]):
            L_ = math.hypot(bx_ - ax, by_ - ay)
            if L_ < 0.5: continue
            pr = Point((ax + bx_) / 2 + (by_ - ay) / L_ * 1.5, (ay + by_) / 2 - (bx_ - ax) / L_ * 1.5)
            if not reg.contains(pr): continue
            for k_, f_ in enumerate(faces):
                if f_.contains(pr): wet.add(k_); break
    wpolys += [faces[k_] for k_ in wet]
elif bad.mean() > 0.97 and not D["buildings"]:
    wpolys.append(reg)                                   # open lake, no shore in the cell
WP = os.path.join(GCW, "lidar", "water.pkl"); W_ = pickle.load(open(WP, "rb"))
cellbox = box(X0, Y0, X1, Y1)
W_ = [g for g in W_ if not cellbox.contains(g.representative_point())] + [g.intersection(cellbox.buffer(20)) for g in wpolys if not g.intersection(cellbox.buffer(20)).is_empty]
pickle.dump(W_, open(WP + ".tmp", "wb")); os.replace(WP + ".tmp", WP)
WATER = unary_union(wpolys) if wpolys else Polygon()
log("water polys", len(wpolys))


# ---------------------------------------------------------------- 5-7: buildings
def _max_rect(Mk):
    H = np.zeros(Mk.shape[1], int); best = (0, 0, 0, 0, 0)
    for i in range(Mk.shape[0]):
        H = np.where(Mk[i], H + 1, 0); st = []
        for j in range(Mk.shape[1] + 1):
            hj = H[j] if j < Mk.shape[1] else 0; start = j
            while st and st[-1][1] >= hj:
                s0, hh = st.pop()
                if hh * (j - s0) > best[0]: best = (hh * (j - s0), i - hh + 1, s0, i + 1, j)
                start = s0
            st.append((start, hj))
    return best


def wings_of(g, res=0.5, max_parts=4):
    rect = g.minimum_rotated_rectangle
    if not isinstance(rect, Polygon): return []
    cs = list(rect.exterior.coords)[:4]
    if g.area / max(rect.area, 1e-6) > 0.82: return [cs]
    if math.dist(cs[0], cs[1]) < math.dist(cs[1], cs[2]): cs = cs[1:] + cs[:1]
    ang = math.atan2(cs[1][1] - cs[0][1], cs[1][0] - cs[0][0]); ca, sa = math.cos(ang), math.sin(ang)
    ox, oy = g.centroid.x, g.centroid.y
    loc = shapely.affinity.affine_transform(g, [ca, sa, -sa, ca, -(ca * ox + sa * oy), -(-sa * ox + ca * oy)])
    x0, y0, x1, y1 = loc.bounds
    nx, ny = int(math.ceil((x1 - x0) / res)), int(math.ceil((y1 - y0) / res))
    if nx * ny > 40000 or nx < 4 or ny < 4: return [cs]
    gx, gy = np.meshgrid(x0 + (np.arange(nx) + 0.5) * res, y0 + (np.arange(ny) + 0.5) * res, indexing="ij")
    Mk = shapely.contains_xy(loc, gx, gy); total = Mk.sum(); parts = []
    while len(parts) < max_parts and Mk.sum() > 0.12 * total:
        a, i0_, j0_, i1_, j1_ = _max_rect(Mk)
        if a * res * res < 8.0 or min(i1_ - i0_, j1_ - j0_) * res < 2.5: break
        Mk[i0_:i1_, j0_:j1_] = False
        lx0, lx1, ly0, ly1 = x0 + i0_ * res, x0 + i1_ * res, y0 + j0_ * res, y0 + j1_ * res
        parts.append([(ox + ca * u - sa * v, oy + sa * u + ca * v) for u, v in ((lx0, ly0), (lx1, ly0), (lx1, ly1), (lx0, ly1))])
    return parts or [cs]


def classify(xr, yr, zr, cs):
    e0 = np.subtract(cs[1], cs[0]); e1 = np.subtract(cs[2], cs[1])
    if np.linalg.norm(e0) < np.linalg.norm(e1): e0, e1 = e1, e0
    ua = e0 / np.linalg.norm(e0); va = e1 / np.linalg.norm(e1)
    cx = sum(p[0] for p in cs) / 4; cy = sum(p[1] for p in cs) / 4
    u = (xr - cx) * ua[0] + (yr - cy) * ua[1]; v = (xr - cx) * va[0] + (yr - cy) * va[1]
    L, Wd = np.linalg.norm(e0) / 2, np.linalg.norm(e1) / 2
    def corr(a, b):
        if np.std(a) < 1e-6 or np.std(b) < 1e-6: return 0.0
        return float(np.corrcoef(a, b)[0, 1])
    h = float(np.percentile(zr, 95)); eave = float(np.percentile(zr, 10))
    rv = corr(zr, -np.abs(v) / max(Wd, 0.5)); ru = corr(zr, -np.abs(u) / max(L, 0.5))
    if h - eave < 0.9: shape_ = "flat"
    elif rv > 0.4 and ru > 0.3: shape_ = "hip"
    elif rv >= ru and rv > 0.25: shape_ = "gable"
    elif ru > rv and ru > 0.25: shape_ = "gable_cross"
    else: shape_ = "gable"
    return h, eave, shape_


YY, XX = np.mgrid[0:NY, 0:NX]
def cells_in(g):
    x0, y0, x1, y1 = g.bounds
    i0_, j0_ = ij(x0, y0); i1_, j1_ = ij(x1, y1)
    i0_, j0_ = max(0, i0_), max(0, j0_); i1_, j1_ = min(NY - 1, i1_ + 1), min(NX - 1, j1_ + 1)
    if i1_ <= i0_ or j1_ <= j0_: return None
    sy = YY[i0_:i1_, j0_:j1_]; sx = XX[i0_:i1_, j0_:j1_]
    px = hx0 + (sx + 0.5) * hc; py = hy0 + (sy + 0.5) * hc
    ins = shapely.contains_xy(g, px, py)
    return px[ins], py[ins], HAG[i0_:i1_, j0_:j1_][ins], gf[i0_:i1_, j0_:j1_][ins]


def aerial_hex(g):
    q = g.buffer(-0.8) if g.area > 40 else g
    if q.is_empty: q = g
    mk = np.zeros((AH, AW), np.uint8)
    for p in getattr(q, "geoms", [q]):
        cv2.fillPoly(mk, [np.int32([apx(x, y) for x, y in p.exterior.coords])], 1)
    px_ = AER[mk > 0]
    if len(px_) < 8: return None
    b, g_, r = np.median(px_, axis=0)
    return "#%02x%02x%02x" % (int(r), int(g_), int(b))


nb = nw = 0
foot = []
for b in D["buildings"]:
    try: g = Polygon(b["ring"]).buffer(0)
    except Exception: continue
    if g.is_empty or not cellbox.contains(g.centroid): continue
    foot.append(g)
    r_ = cells_in(g)
    if r_ is None or len(r_[2]) < 4: continue
    px, py, pz, pg_ = r_
    gz = float(np.median(pg_)); keep = pz > 1.8
    L_ = {"g": round(gz, 2)}
    if keep.sum() >= 4:
        L_["h"] = round(float(np.percentile(pz[keep], 90)), 2); L_["eave"] = round(float(np.percentile(pz[keep], 12)), 2)
    b["lidar"] = L_
    if 25 < g.area < 700 and keep.sum() >= 6:
        ws = []
        for cs in wings_of(g):
            ins = shapely.contains_xy(Polygon(cs), px[keep], py[keep])
            if ins.sum() >= 5:
                h, e, s_ = classify(px[keep][ins], py[keep][ins], pz[keep][ins], cs)
                ws.append({"rect": [[round(x, 2), round(y, 2)] for x, y in cs], "h": round(h, 2), "eave": round(e, 2), "shape": s_, "n": int(ins.sum())})
        if ws: b["wings"] = ws; nw += 1
    hx = aerial_hex(g)
    if hx:
        b.setdefault("look", {})["roof"] = hx
        b["blook"] = {"roof": hx}
    nb += 1
log("buildings measured", nb, "with wings", nw)

# buildings the LiDAR shows and OSM lacks: smooth (roof-like) raised blobs away from the known footprints
known = unary_union([g.buffer(2.0) for g in foot]) if foot else Polygon()
lap = np.abs(cv2.Laplacian(HAG, cv2.CV_32F, ksize=3))
roofy = (HAG > 2.4) & (HAG < 25) & (cv2.blur(lap, (5, 5)) < 1.2)
roofy = cv2.morphologyEx(roofy.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
lab_, n_ = ndimage.label(roofy)
added = 0
for k in range(1, n_ + 1):
    m = (lab_ == k)
    a_ = m.sum() * hc * hc
    if a_ < 30 or a_ > 3000: continue
    cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cs, key=cv2.contourArea)
    p = Polygon([(hx0 + (q[0][0] + 0.5) * hc, hy0 + (q[0][1] + 0.5) * hc) for q in c]).buffer(0)
    if p.is_empty or not cellbox.contains(p.centroid) or p.intersects(known) or p.intersects(WATER): continue
    r = p.minimum_rotated_rectangle
    if p.area / max(r.area, 1) < 0.72: continue           # buildings are near-rectangular; canopy is not
    hh = float(np.percentile(HAG[m], 90))
    ring = [[round(x, 2), round(y, 2)] for x, y in list(r.exterior.coords)[:-1]]
    D["buildings"].append({"id": "lidar_%s_%d" % (NAME, k), "ring": ring, "tags": {"building": "yes", "source": "lidar"},
                           "lidar": {"g": round(float(np.median(gf[m])), 2), "h": round(hh, 2), "eave": round(float(np.percentile(HAG[m], 15)), 2)}})
    hx = aerial_hex(r)
    if hx: D["buildings"][-1]["look"] = {"roof": hx}; D["buildings"][-1]["blook"] = {"roof": hx}
    foot.append(r); added += 1
log("lidar-only buildings added", added)

# ---------------------------------------------------------------- 8: trees from the canopy
from shapely.strtree import STRtree
roads_u = unary_union([shapely.geometry.LineString(r_["pts"]).buffer(r_.get("w", 7) / 2) for r_ in D["roads"] if len(r_["pts"]) > 1]) if D["roads"] else Polygon()
blk = np.zeros((NY, NX), np.uint8)
for g in foot:
    q = g.buffer(1.2)
    cv2.fillPoly(blk, [np.int32([((x - hx0) / hc, (y - hy0) / hc) for x, y in q.exterior.coords])], 1)
canopy = (HAG > 2.5) & (blk == 0) & (lap > 0.8)
hs = cv2.GaussianBlur(np.where(canopy, HAG, 0).astype(np.float32), (5, 5), 1.2)
mx = ndimage.maximum_filter(hs, size=int(5 / hc))
peaks = np.argwhere((hs == mx) & (hs > 3.0) & canopy)
lab2, _ = ndimage.label(canopy)
trees = []
for i, j in peaks:
    x, y = hx0 + (j + 0.5) * hc, hy0 + (i + 0.5) * hc
    if not (X0 <= x < X1 and Y0 <= y < Y1): continue
    if WATER.contains(Point(x, y)) or roads_u.contains(Point(x, y)): continue
    h = float(HAG[i, j])
    r0 = int(7 / hc); sub = canopy[max(0, i - r0):i + r0, max(0, j - r0):j + r0]
    d = max(3.0, min(18.0, 2 * math.sqrt(sub.sum() * hc * hc / math.pi) * 0.8))
    trees.append([round(x, 1), round(y, 1), round(min(h, 32.0), 1), round(d, 1)])
TJ = os.path.join(GCW, "lidar", "trees.json"); TT = json.load(open(TJ))["trees"]
TT = [t for t in TT if not (X0 <= t[0] < X1 and Y0 <= t[1] < Y1)] + trees
json.dump({"trees": TT}, open(TJ + ".tmp", "w")); os.replace(TJ + ".tmp", TJ)   # atomic: a preview may be reading it
log("trees", len(trees))

# ---------------------------------------------------------------- 9: pools in the aerial
hsv = cv2.cvtColor(AER, cv2.COLOR_BGR2HSV)
pm = ((hsv[:, :, 0] > 80) & (hsv[:, :, 0] < 105) & (hsv[:, :, 1] > 90) & (hsv[:, :, 2] > 140)).astype(np.uint8)
pm = cv2.morphologyEx(pm, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
cs, _ = cv2.findContours(pm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
npool = 0
mpp = (X1 - X0 + 2 * M) / AW
for c in cs:
    a_ = cv2.contourArea(c) * mpp * mpp
    if a_ < 12 or a_ > 250: continue
    p = Polygon([((X0 - M) + q[0][0] * mpp, (Y1 + M) - q[0][1] * mpp) for q in c]).buffer(0)
    if p.is_empty or not cellbox.contains(p.centroid) or WATER.intersects(p) or any(p.intersects(g) for g in foot[:0]): continue
    D["areas"].append({"id": "pool_%s_%d" % (NAME, npool), "ring": [[round(x, 2), round(y, 2)] for x, y in list(p.minimum_rotated_rectangle.exterior.coords)[:-1]],
                       "tags": {"leisure": "swimming_pool", "source": "aerial"}}); npool += 1
log("pools", npool)

json.dump(D, open(os.path.join(CD, "area.json"), "w"))
subprocess.run(["python3", os.path.join(HERE, "walks.py"), CD, os.path.join(CD, "ov.jpg")], check=True)   # real sidewalks per street side
D = json.load(open(os.path.join(CD, "area.json")))
# derived study kept in the repo (no imagery): measured / added buildings, trees, pools
json.dump({"cell": NAME, "bbox": [X0, Y0, X1, Y1],
           "buildings": {b["id"]: {k: b[k] for k in ("lidar", "wings", "look") if k in b} for b in D["buildings"] if b.get("lidar")},
           "added": [b for b in D["buildings"] if str(b["id"]).startswith("lidar_")],
           "trees": trees, "pools": [a for a in D["areas"] if str(a.get("id", "")).startswith("pool_")]},
          open(os.path.join(CD, "study.json"), "w"), separators=(",", ":"))
log("study saved")

if RENDER: previews(D["roads"], lambda x, y: float(gf[ij(x, y)]) - DATUM, float(np.nanmedian(gf)) - DATUM)
for f in ("hag.npz", "ov.jpg", "ov_grid.jpg", "nodes.json", "ept.json"):
    if os.path.exists(os.path.join(CD, f)) and "--keep" not in sys.argv: os.remove(os.path.join(CD, f))
SP = os.path.join(HERE, "rows_status.json"); ST = json.load(open(SP)) if os.path.exists(SP) else {}
ST[NAME] = {"row": ROW, "col": COL, "bbox": [X0, round(Y0, 1), X1, round(Y1, 1)], "buildings": nb, "with_wings": nw, "added_from_lidar": added,
            "trees": len(trees), "pools": npool, "water_polys": len(wpolys), "previews": RENDER, "date": time.strftime("%Y-%m-%d")}
json.dump(ST, open(SP, "w"), indent=1, sort_keys=True)
log("done")
