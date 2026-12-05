"""Put the built cells together into the condensed photoreal map (run with the Blender Python env):
  bpyenv/bin/python tools/photoreal/assemble.py [WORK]

Input: the slim cell files from build_cells.py (WORK/cells/*.blend, list in cells_status.json) and the layout (layout.py).
Output in WORK/map/:
  surroundings.blend   once for the whole map: Lake Erie to 60 km, the beach band round the shore and the 1.5 km
                       empty ring as barren land on the LiDAR ground (dressed as countryside later)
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
    out = s["dst"].buffer(60).exterior
    zs = [ZF(p.x, p.y) for p in [out.interpolate(t, normalized=True) for t in np.linspace(0, 1, 240, endpoint=False)]]
    zs = [z for z in zs if z is not None]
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
        dst.materials = [n for n in src.materials if n in ("far_land", "beach", "maumee")]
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


# ---- surroundings: lake, beach, empty ring (once for the whole map)
sc, M = scene_base("surroundings")
col = bpy.data.collections.new("surroundings"); sc.collection.children.link(col)
cx, cy = CORE.centroid.x, CORE.centroid.y
sea = box(cx - 60000, cy - 60000, cx + 60000, cy + 60000).difference(LAND)
mesh_from("sea", sea, lambda x, y: WATER_Z, M.get("maumee"), col, step=4000)
_CB = CORE.exterior


def ring_z(x, y):
    """the empty ring carries on from the ground at the nearest map edge (no steps, nothing floating)"""
    p = Point(x, y); q = _CB.interpolate(_CB.project(p)); c = CORE.centroid
    z = ZF(q.x + (c.x - q.x) * 0.002, q.y + (c.y - q.y) * 0.002)
    return z if z is not None else 0.0


beach = LAND.boundary.buffer(28).intersection(LAND)
mesh_from("beach", beach, lambda x, y: max(WATER_Z + 0.3, ring_z(x, y) - 0.3), M.get("beach"), col, step=200)
ring = LAND.difference(CORE).difference(beach)
mesh_from("ring", ring, ring_z, M.get("far_land"), col, step=100)
SUR = os.path.join(OUTD, "surroundings.blend")
bpy.ops.wm.save_as_mainfile(filepath=SUR, compress=True)
print("surroundings", round(os.path.getsize(SUR) / 1e6, 1), "MB")


# ---- cells -> final positions
def piece_geom(v):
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
