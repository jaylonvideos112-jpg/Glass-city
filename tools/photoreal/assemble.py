"""Put the built cells together into the condensed photoreal map (run with the Blender Python env):
  bpyenv/bin/python tools/photoreal/assemble.py [WORK]

Input: the slim cell files from build_cells.py (WORK/cells/*.blend, list in cells_status.json) and the layout (layout.py).
Output in WORK/map/:
  surroundings.blend   once for the whole map: Lake Erie to 60 km, the beach band round the shore, the 1.5 km empty
                       ring as barren land (dressed as countryside later) and the JOINS in the countryside gaps between
                       the city and the moved towns: roads cut at a town edge are paired with the road they meet on the
                       other side (same name first, else same kind and nearest) and joined by a curved road (Bezier
                       along both roads' directions, real widths, yellow centre line on two-way main roads); the river
                       gets a channel that bends across the gap
  tile_I_J.blend       4 x 4 km tiles of the FINAL map: every cell piece whose centre falls in the tile, LINKED (not
                       copied) from its cell file and placed by one empty at the piece's offset, plus the sky and sun
  tiles.json           which cell pieces are in which tile (no single all-map file: it needs far more than 8 GB to open)
  offsets.json         the offset each moved town really gets: layout [dx, dy] plus dz, the height step that lines its
                       ground up with the land it now sits against (median LiDAR height along its new edge minus along
                       its real edge), e.g. Pinewick (Sylvania) sits a few metres higher than West Toledo
Cells are not touched; re-running rebuilds the map files in a minute or two."""
import bpy, json, os, sys, math
import numpy as np
from mathutils import Vector, geometry as mgeo

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = next((a for a in sys.argv[1:] if a.startswith("/")), "/home/claude/gcwork")
OUTD = os.path.join(WORK, "map"); os.makedirs(OUTD, exist_ok=True)
exec(open(os.path.join(HERE, "layout.py")).read())
from shapely.geometry import box, Point, Polygon, LineString
from shapely.ops import unary_union
from shapely.affinity import translate
import pickle
ROWS = json.load(open(os.path.join(HERE, "map_rows.json")))
ST = {k: v for k, v in json.load(open(os.path.join(HERE, "cells_status.json"))).items() if v.get("ok")}
DATUM, WATER_Z, TILE = 176.0, -1.6, 4000.0
_dem = {}


def TZ(x, y):
    """LiDAR ground height above the datum (same as build_downtown.TZ)"""
    gx = x / 4.0 - 0.5; gy = y / 4.0 - 0.5
    i0 = math.floor(gx); j0 = math.floor(gy); fx = gx - i0; fy = gy - j0; v = 0.0
    for di, dj, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        ci, cj = i0 + di, j0 + dj; k = (ci // 125, cj // 125)
        if k not in _dem:
            f = os.path.join(WORK, "lidar", "dem", "%d_%d.npz" % k)
            _dem[k] = np.load(f)["h"].astype(np.float32) / 100.0 + 150.0 - DATUM if os.path.exists(f) else None
        t = _dem[k]; v += w * (float(t[124 - cj % 125, ci % 125]) if t is not None else 0.0)
    return v


def edge_median(poly, inset):
    pts = [poly.exterior.interpolate(t, normalized=True) for t in np.linspace(0, 1, 120, endpoint=False)]
    c = poly.centroid
    zs = [TZ(p.x + (c.x - p.x) * inset, p.y + (c.y - p.y) * inset) for p in pts]
    return float(np.median(zs))


# ---- the offsets each moved town really gets (dx, dy from the layout, dz to line the ground up)
OFF = {"main": (0.0, 0.0, 0.0)}


def ZF(x, y):
    """ground height in the FINAL map: the main map is real land; a placed town is its real land moved; else None"""
    if MAIN.buffer(5).contains(Point(x, y)): return TZ(x, y)
    for s in SATS:
        if s["name"] in OFF and s["dst"].buffer(5).contains(Point(x, y)):
            dx, dy, dz = OFF[s["name"]]; return TZ(x - dx, y - dy) + dz
    return None


for s in SATS:      # in layout order: towns that touch the main map first, then the ones that touch those
    zs = []
    for d in (60, 400, 700, 1000, 1300):      # across the countryside gap to whatever it faces
        out = s["dst"].buffer(d).exterior
        zs = [z for z in (ZF(p.x, p.y) for p in [out.interpolate(t, normalized=True) for t in np.linspace(0, 1, 240, endpoint=False)]) if z is not None]
        if len(zs) > 8: break
    z_new = float(np.median(zs)) if zs else 0.0
    z_old = edge_median(s["src"], 0.02)
    OFF[s["name"]] = (float(s["offset"][0]), float(s["offset"][1]), round(z_new - z_old, 2))
json.dump(OFF, open(os.path.join(OUTD, "offsets.json"), "w"), indent=1)
print("offsets", OFF)


def scene_base(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.name = name
    prev = os.path.join(WORK, "cells", "_preview.blend")         # the sky and sun the cells were rendered with
    with bpy.data.libraries.load(prev, link=False) as (src, dst):
        dst.worlds = [n for n in src.worlds if n == "sky"]; dst.objects = [n for n in src.objects if n == "sun"]
        dst.materials = [n for n in src.materials if n in ("far_land", "beach", "maumee", "asphalt", "paint", "paint_yellow", "curb")]
    if dst.worlds: sc.world = dst.worlds[0]
    for o in dst.objects: sc.collection.objects.link(o)
    sc.render.engine = "CYCLES"; sc.cycles.samples = 16
    return sc, {m.name: m for m in dst.materials}


def mesh_from(name, geom, z_of, mat, coll, step=None):
    """flat-shaded mesh of a shapely (multi)polygon, cut on a grid (step) so heights can follow the ground"""
    V, F = [], []
    pieces = []
    for p in getattr(geom, "geoms", [geom]):
        if p.is_empty or p.area < 1: continue
        if step:
            x0, y0, x1, y1 = p.bounds
            for gx in np.arange(math.floor(x0 / step) * step, x1, step):
                for gy in np.arange(math.floor(y0 / step) * step, y1, step):
                    q = p.intersection(box(gx, gy, gx + step, gy + step))
                    pieces += [g for g in getattr(q, "geoms", [q]) if g.geom_type == "Polygon" and g.area > 0.5]
        else:
            pieces.append(p)
    def no_holes(p):          # tessellate_polygon fills holes, so cut a holed piece through its first hole until none
        if not p.interiors: return [p]
        hx = p.interiors[0].centroid.x; x0, y0, x1, y1 = p.bounds; out = []
        for half in (box(x0 - 1, y0 - 1, hx, y1 + 1), box(hx, y0 - 1, x1 + 1, y1 + 1)):
            g = p.intersection(half)
            for h in getattr(g, "geoms", [g]):
                if h.geom_type == "Polygon" and h.area > 0.5: out += no_holes(h)
        return out
    pieces = [h for q in pieces for h in no_holes(q)]
    for q in pieces:
        loops = [[Vector((x, y, 0)) for x, y in list(q.exterior.coords)[:-1]]] + [[Vector((x, y, 0)) for x, y in list(h.coords)[:-1]] for h in q.interiors]
        flat = [v for l in loops for v in l]
        for t in mgeo.tessellate_polygon(loops):
            b = len(V); V += [(flat[i].x, flat[i].y, z_of(flat[i].x, flat[i].y)) for i in t]; F.append((b, b + 2, b + 1))
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update()
    if mat: me.materials.append(mat)
    o = bpy.data.objects.new(name, me); coll.objects.link(o)
    return o


# ---- joins: the countryside gaps between the city and the moved towns get curved roads and the river channel
from shapely.geometry import LineString as _LS
from shapely.ops import unary_union as _uu
MAJ = {"motorway": 0, "trunk": 1, "primary": 2, "secondary": 3, "tertiary": 4, "residential": 5, "unclassified": 5}
WID = {"motorway": 11.5, "trunk": 10, "primary": 13, "secondary": 11, "tertiary": 9, "residential": 7.5, "unclassified": 7}
_AREAS = {}


def _area(r, c):
    k = (r, c)
    if k not in _AREAS: _AREAS[k] = json.load(open(os.path.join(WORK, "rows", "r%02d_c%+03d" % k, "area.json")))
    return _AREAS[k]


def piece_ends(piece, edge):
    """roads cut where this piece's kept land ends, that lie on the given FINAL-coords edge line: (point, outward dir,
    class, name, oneway)"""
    src = MAIN if piece == "main" else next(s["src"] for s in SATS if s["name"] == piece)
    dx, dy, _ = OFF[piece]; out, seen = [], set()
    for t, v in ST.items():
        if v["piece"] != piece: continue
        for r in _area(v["row"], v["col"])["roads"]:
            hw = r["tags"].get("highway")
            if hw not in MAJ or len(r["pts"]) < 2: continue
            g = _LS(r["pts"]).intersection(src)
            for q in getattr(g, "geoms", [g]):
                if q.geom_type != "LineString" or q.is_empty or len(q.coords) < 2: continue
                cs = list(q.coords)
                for e, prv in ((cs[0], cs[1]), (cs[-1], cs[-2])):
                    P = Point(e[0] + dx, e[1] + dy)
                    if edge.distance(P) > 2 or (round(P.x), round(P.y)) in seen: continue
                    seen.add((round(P.x), round(P.y)))
                    d = Vector((e[0] - prv[0], e[1] - prv[1], 0)); d.normalize()
                    out.append((P, d, hw, r["tags"].get("name", ""), r["tags"].get("oneway") == "yes"))
    return out


def gap_pairs():
    """(town piece, its facing edge, neighbour piece, the neighbour's facing edge) in final coords"""
    P = []
    for s in SATS:
        x0, y0, x1, y1 = s["dst"].bounds
        cand = [("main", MAIN)] + [(o["name"], o["dst"]) for o in SATS if o is not s]
        for nm, g in cand:
            gx0, gy0, gx1, gy1 = g.bounds
            if abs(y1 - gy0) > 1 and gy0 > y1 and gy0 - y1 < 1200 and min(x1, gx1) > max(x0, gx0):     # neighbour above
                P.append((s["name"], _LS([(x0, y1), (x1, y1)]), nm, _LS([(max(x0, gx0) - 400, gy0), (min(x1, gx1) + 400, gy0)])))
            if gx1 < x0 and x0 - gx1 < 1200 and min(y1, gy1) > max(y0, gy0):                         # neighbour to the west
                P.append((s["name"], _LS([(x0, y0), (x0, y1)]), nm, _LS([(gx1, max(y0, gy0) - 400), (gx1, min(y1, gy1) + 400)])))
            if gx0 > x1 and gx0 - x1 < 1200 and min(y1, gy1) > max(y0, gy0):                         # neighbour to the east
                P.append((s["name"], _LS([(x1, y0), (x1, y1)]), nm, _LS([(gx0, max(y0, gy0) - 400), (gx0, min(y1, gy1) + 400)])))
    return P


def bezier(p0, d0, p3, d3, n=48):
    L = (p3 - p0).length; p1 = p0 + d0 * L * 0.4; p2 = p3 + d3 * L * 0.4
    return [(1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3 for t in [i / n for i in range(n + 1)]]


JOIN_ROADS, JOIN_LINES, JOIN_WATER, JOIN_LINES_RAW = [], [], [], []
for town, tedge, nb, nedge in gap_pairs():
    TE, NE = piece_ends(town, tedge), piece_ends(nb, nedge)
    gapv = Vector((nedge.centroid.x - tedge.centroid.x, nedge.centroid.y - tedge.centroid.y, 0)); gapd = gapv.normalized()
    CH = Polygon()
    # the river: water crossing both facing edges gets a channel that bends across the gap
    Wt = _uu([g.buffer(0) for g in pickle.load(open(os.path.join(WORK, "lidar", "water.pkl"), "rb"))])
    dx, dy, _ = OFF[town]
    ta = Wt.intersection(translate(tedge, -dx, -dy)); ta = translate(ta, dx, dy) if not ta.is_empty else ta
    na = Wt.intersection(nedge) if nb == "main" else (translate(Wt.intersection(translate(nedge, -OFF[nb][0], -OFF[nb][1])), OFF[nb][0], OFF[nb][1]))
    ws = [g for g in getattr(ta, "geoms", [ta]) if not g.is_empty and g.length > 80]; wn = [g for g in getattr(na, "geoms", [na]) if not g.is_empty and g.length > 80]
    if ws and wn:
        a = max(ws, key=lambda g: g.length); b = max(wn, key=lambda g: g.length)
        p0 = Vector((a.centroid.x, a.centroid.y, 0)); p3 = Vector((b.centroid.x, b.centroid.y, 0))
        pts = bezier(p0, gapd, p3, -gapd, 60); L = []; R = []
        for k, p in enumerate(pts):
            f = k / (len(pts) - 1); w = (a.length * (1 - f) + b.length * f) / 2 + 6
            t = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]); t.normalize(); nrm = Vector((-t.y, t.x, 0))
            L.append(p + nrm * w); R.append(p - nrm * w)
        CH = Polygon([(v.x, v.y) for v in L + R[::-1]]).buffer(0); JOIN_WATER.append(CH)
        print("river channel", town, "->", nb, "%.0f m" % (p3 - p0).length)
    cands = []
    for i, a in enumerate(TE):
        for j, b in enumerate(NE):
            same = a[3] and a[3] == b[3]; rk = abs(MAJ[a[2]] - MAJ[b[2]])
            lat = a[0].distance(b[0])
            lim = 1600 if same else (700 if MAJ[a[2]] <= 4 else 160)
            if lat > lim or rk > (3 if same else 1) or a[4] != b[4]: continue
            cands.append(((0 if same else 1, rk, lat), i, j))
    usedA, usedB = set(), set()
    for _, i, j in sorted(cands):
        if i in usedA or j in usedB: continue
        usedA.add(i); usedB.add(j); a, b = TE[i], NE[j]
        p0 = Vector((a[0].x, a[0].y, 0)); p3 = Vector((b[0].x, b[0].y, 0))
        d0 = a[1] if a[1].dot(gapd) > 0.3 else gapd; d3 = b[1] if b[1].dot(-gapd) > 0.3 else -gapd
        cl = _LS([(p.x, p.y) for p in bezier(p0, d0, p3, d3)])
        # keep a road on its own bank: if both ends are on the same side of the river channel, push the curve out of
        # the channel onto that side and smooth it (the Anthony Wayne Trail and River Road run along the Maumee)
        if not CH.is_empty and cl.intersects(CH.buffer(WID[a[2]] / 2 + 6)):
            gapbox = _LS([tedge.coords[0], tedge.coords[-1], nedge.coords[-1], nedge.coords[0]]).envelope.buffer(60)
            sides = gapbox.difference(CH.buffer(WID[a[2]] / 2 + 8))
            sides = [g for g in getattr(sides, "geoms", [sides]) if g.geom_type == "Polygon"]
            sa = min(sides, key=lambda g: g.distance(a[0])) if sides else None; sb = min(sides, key=lambda g: g.distance(b[0])) if sides else None
            if sa is not None and sa.equals(sb):
                ext = sa.exterior; pts = []
                for q in cl.coords:
                    P_ = Point(q)
                    if not sa.contains(P_): P_ = ext.interpolate(ext.project(P_))
                    pts.append((P_.x, P_.y))
                for _ in range(3): pts = [pts[0]] + [((pts[m - 1][0] + pts[m][0] + pts[m + 1][0]) / 3, (pts[m - 1][1] + pts[m][1] + pts[m + 1][1]) / 3) for m in range(1, len(pts) - 1)] + [pts[-1]]
                cl = _LS(pts)
        JOIN_ROADS.append(cl.buffer(WID[a[2]] / 2, cap_style=2))
        JOIN_LINES_RAW.append({"pts": [list(c) for c in cl.coords], "tags": {"highway": a[2], "name": a[3] or b[3], **({"oneway": "yes"} if a[4] else {})}})
        if MAJ[a[2]] <= 4 and not a[4]: JOIN_LINES.append(cl.buffer(0.08, cap_style=2))
        print("join %-30s %-30s %s %.0f m" % ((a[3] or a[2])[:30], (b[3] or b[2])[:30], town, cl.length))
JR = _uu(JOIN_ROADS) if JOIN_ROADS else Polygon(); JW = _uu(JOIN_WATER) if JOIN_WATER else Polygon()
_AREAS.clear(); Wt = None; import gc; gc.collect()          # free the cells' map data before writing tiles
# a road that really crosses the river is drawn straight over the water at bank height (a plain deck for now)


# ---- surroundings: lake, beach, empty ring (once for the whole map)
sc, M = scene_base("surroundings")
col = bpy.data.collections.new("surroundings"); sc.collection.children.link(col)
cx, cy = CORE.centroid.x, CORE.centroid.y
sea = box(cx - 60000, cy - 60000, cx + 60000, cy + 60000).difference(LAND)
mesh_from("sea", sea, lambda x, y: WATER_Z, M.get("maumee"), col, step=4000)


_PARTS = [MAIN] + [s["dst"] for s in SATS]
_LB = LAND.boundary


def ring_z(x, y):
    """the empty ring and the gaps carry on from the ground at the nearby map edges, blended by distance (no steps)"""
    p = Point(x, y); zs = []; ws = []
    for g in _PARTS:
        d = g.distance(p)
        if d > 2500: continue
        q = g.exterior.interpolate(g.exterior.project(p))
        z = ZF(q.x, q.y)                 # the ground exactly on the edge, so the ring meets the city with no step
        if z is None: continue
        zs.append(z); ws.append(1.0 / (d + 2.0) ** 2)
    z = float(np.dot(zs, ws) / sum(ws)) if ws else 0.0
    d = _LB.distance(p)                      # the last 250 m slope down to a beach at the water (no cliffs at the shore)
    if d < 250:
        t = d / 250.0; t = t * t * (3 - 2 * t)
        z = (WATER_Z + 0.5) + (z - (WATER_Z + 0.5)) * t
    return z


# exports for the ring cells (ring_plan.py, build_cells.py): the joins and the ring ground heights on a 40 m grid
json.dump({"roads": JOIN_LINES_RAW, "water": [[list(c) for c in g.exterior.coords] for g in getattr(JW, "geoms", [JW]) if not g.is_empty]},
          open(os.path.join(OUTD, "joins.json"), "w"))
_RG = RING_FULL = LAND.difference(CORE)
_GS = 20.0
_gx0, _gy0, _gx1, _gy1 = [math.floor(v / _GS) * _GS for v in LAND.bounds[:2]] + [math.ceil(v / _GS) * _GS for v in LAND.bounds[2:]]
_nx, _ny = int((_gx1 - _gx0) / _GS) + 1, int((_gy1 - _gy0) / _GS) + 1
_ZG = np.zeros((_ny, _nx), np.float32)
_near = _RG.buffer(60)
from shapely.prepared import prep as _prep
_NP = _prep(_near)
for j in range(_ny):
    y = _gy0 + j * _GS
    for i in range(_nx):
        x = _gx0 + i * _GS
        if _NP.contains(Point(x, y)): _ZG[j, i] = ring_z(x, y)
np.savez_compressed(os.path.join(OUTD, "ring_ground.tmp.npz"), z=_ZG, x0=_gx0, y0=_gy0, step=_GS)
os.replace(os.path.join(OUTD, "ring_ground.tmp.npz"), os.path.join(OUTD, "ring_ground.npz"))   # atomic: builders may be reading it
print("ring ground grid", _ZG.shape)
beach = LAND.boundary.buffer(28).intersection(LAND)
mesh_from("beach", beach, lambda x, y: max(WATER_Z + 0.25, ring_z(x, y) + 0.05), M.get("beach"), col, step=50)
ring = LAND.difference(CORE).difference(beach)
ring = ring.difference(JW)
RING_BUILT = any(v["piece"] == "ring" for v in ST.values())      # the ring cells carry the ring ground, roads and water
if not RING_BUILT: mesh_from("ring", ring, ring_z, M.get("far_land"), col, step=100)
if not JW.is_empty and not RING_BUILT: mesh_from("join_water", JW.intersection(LAND), lambda x, y: WATER_Z, M.get("maumee"), col, step=200)
if not JR.is_empty and not RING_BUILT: mesh_from("join_roads", JR.intersection(LAND), lambda x, y: ring_z(x, y) + 0.1 if not JW.contains(Point(x, y)) else max(ring_z(x, y) + 0.1, WATER_Z + 5.0), M.get("asphalt"), col, step=20)
if JOIN_LINES and not RING_BUILT: mesh_from("join_lines", _uu(JOIN_LINES).intersection(LAND).difference(JW), lambda x, y: ring_z(x, y) + 0.13, M.get("paint_yellow"), col, step=20)
SUR = os.path.join(OUTD, "surroundings.blend")
bpy.context.preferences.filepaths.save_version = 0   # no .blend1 backups (they doubled the work folder to 15 GB)
bpy.ops.wm.save_as_mainfile(filepath=SUR, compress=True)
print("surroundings", round(os.path.getsize(SUR) / 1e6, 1), "MB")


# ---- cells -> final positions
RSHIFT = 100000.0       # ring cells are built 100 km east (no real data there) and slid back here


def piece_geom(v):
    if v["piece"] == "ring":
        x0, y0 = v["x0"], v["y0"]; return x0 + 500.0, y0 + 500.0, (-RSHIFT, 0.0, 0.0)
    y1 = ROWS["north"] - (v["row"] - 1) * ROWS["band"]; cell = box(v["col"] * 1000.0, y1 - ROWS["band"], v["col"] * 1000.0 + 1000.0, y1)
    clip = cell.intersection(MAIN if v["piece"] == "main" else next(s["src"] for s in SATS if s["name"] == v["piece"]))
    o = OFF[v["piece"]]; c = clip.centroid
    return c.x + o[0], c.y + o[1], o


def place_cells(sc, tags):
    for t in tags:
        v = ST[t]; f = os.path.join(WORK, "cells", t + ".blend")
        with bpy.data.libraries.load(f, link=True) as (src, dst):
            dst.collections = [n for n in src.collections if n != "rail_tmp"]
        kids = {ch.name for c in dst.collections for ch in c.children}
        W = bpy.data.collections.new("cell_" + t)
        for c in dst.collections:
            if c.name not in kids: W.children.link(c)
        e = bpy.data.objects.new("place_" + t, None); e.instance_type = "COLLECTION"; e.instance_collection = W
        e.location = piece_geom(v)[2]; e["gc_cell"] = t; sc.collection.objects.link(e)


def link_surroundings(sc):
    with bpy.data.libraries.load(SUR, link=True) as (src, dst):
        dst.collections = ["surroundings"]
    e = bpy.data.objects.new("place_surroundings", None); e.instance_type = "COLLECTION"; e.instance_collection = dst.collections[0]
    sc.collection.objects.link(e)


tiles = {}
for t, v in ST.items():
    x, y, o = piece_geom(v); tiles.setdefault((math.floor(x / TILE), math.floor(y / TILE)), []).append(t)
for (i, j), tags in sorted(tiles.items()):
    sc, _ = scene_base("tile_%d_%d" % (i, j)); place_cells(sc, sorted(tags)); link_surroundings(sc)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUTD, "tile_%d_%d.blend" % (i, j)), compress=True)
print("tiles", len(tiles))
# one file with all 300 pieces is not made: linking loads every cell, which needs far more than 8 GB of memory (it was
# killed at about 7.5 GB on 2026-12-04). The tiles are the map; tiles.json says which cells are in which tile.
json.dump({"%d_%d" % k: v for k, v in tiles.items()}, open(os.path.join(OUTD, "tiles.json"), "w"), indent=0)
print("pieces", len(ST))
