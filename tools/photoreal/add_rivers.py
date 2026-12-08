"""Add rivers and creeks to built map cells in place (no rebuild), the same way build_downtown.py now does on a build
(rivers.py). Owner, 2026-12-08: map leftovers, "the smaller river crossings".

usage: bpyenv/bin/python -I tools/photoreal/add_rivers.py -- WORK [CELL_TAG ...] [--worker N/M] [--relevel]
(--relevel: only lift older creek water in cells already done, see relevel_water)

For each cell (default: every main / town cell whose OSM data has a river, canal or stream; ring cells have none):
  * rivers.py works out the river ribbons and their water levels from the DEM (WORK/lidar/dem) and the cell's
    rows/<tag>/area.json;
  * ground faces (grass and the like) whose centre lies in a ribbon are moved into a new `water_river` object at the
    river's level, so the water fills exactly the hole they leave; underlay faces there are deleted; roads, walks,
    curbs, lots and sports surfaces are kept (a road over a culvert stays a road);
  * existing water inside a ribbon (OSM creek polygons drawn at the lake's level) is lifted to the river's level;
  * trees standing in the channel are removed.
The water material comes from the cell if it has one, else from a cell that does. A done cell gets scene["gc_rivers"] = 1
and is skipped later; cells built after 2026-12-08 already have rivers (a `water_river` object) and are skipped too.
"""
import bpy, bmesh, sys, os, json, math, glob, re
import numpy as np
from shapely.geometry import Polygon, Point, box as sbox
from shapely.prepared import prep
import shapely

argv = sys.argv[sys.argv.index("--") + 1:]
WORK = argv[0]; worker = None
if "--worker" in argv:
    i = argv.index("--worker"); worker = tuple(int(x) for x in argv[i + 1].split("/")); argv = argv[:i] + argv[i + 2:]
HERE = os.path.dirname(os.path.abspath(__file__))
RELEVEL = "--relevel" in argv; argv = [a for a in argv if a != "--relevel"]
tags = argv[1:]
if not tags:
    f = os.path.join(WORK, "river_cells.txt")
    tags = open(f).read().split(",") if os.path.exists(f) else []
    f2 = os.path.join(WORK, "river_cells2.txt")
    if os.path.exists(f2): tags += [t for t in open(f2).read().split(",") if t]
if worker: tags = tags[worker[0]::worker[1]]

DATUM = 176.0; WATER_Z = -1.6
_dem = {}


def _tile(cx, cy):
    if (cx, cy) not in _dem:
        f = os.path.join(WORK, "lidar", "dem", "%d_%d.npz" % (cx, cy))
        _dem[(cx, cy)] = np.load(f)["h"].astype(np.float32) / 100.0 + 150.0 - DATUM if os.path.exists(f) else None
    return _dem[(cx, cy)]


def TZ(x, y):      # as build_downtown.TZ (main / town cells)
    gx = x / 4.0 - 0.5; gy = y / 4.0 - 0.5
    i0 = math.floor(gx); j0 = math.floor(gy); fx = gx - i0; fy = gy - j0
    v = 0.0
    for di, dj, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        ci, cj = i0 + di, j0 + dj
        t = _tile(ci // 125, cj // 125)
        v += w * (float(t[124 - cj % 125, ci % 125]) if t is not None else 0.0)
    return v


KEEP = ("roads", "road_", "sidewalk", "curb", "lots", "sports", "walk_fill", "golf_bunker", "bridge", "rail", "shoulder", "plaza")
_SRC_MAT = None


def water_mat():
    global _SRC_MAT
    m = bpy.data.materials.get("maumee")
    if m: return m
    for f in sorted(glob.glob(os.path.join(WORK, "cells", "r*.blend"))):
        if os.path.abspath(f) == os.path.abspath(bpy.data.filepath): continue
        with bpy.data.libraries.load(f, link=False) as (src, dst):
            if "maumee" in src.materials: dst.materials = ["maumee"]
        if dst.materials and dst.materials[0]: return dst.materials[0]
    m = bpy.data.materials.new("maumee"); m.diffuse_color = (0.2, 0.18, 0.1, 1); return m


_BIG = None


def banks_under_bridges(RIB):
    """the DEM holds bridge decks, so the ground draped under a bridge stood at deck height and, with the river cut out,
    hung in wedges under it: every ground vertex within 25 m of the water that has a deck right above it (within 6 m)
    comes down to a bank sloping from the water's edge (river level + 0.3 m, rising 0.5 m per metre away)"""
    from mathutils import Vector
    sc = bpy.context.scene; dg = bpy.context.evaluated_depsgraph_get()
    g = bpy.data.collections.get("ground"); near = prep(RIB.buffer(25.0)); n = 0
    decks = [o for o in bpy.data.objects if o.type == "MESH" and (o.name.startswith(("overpass", "bridge", "deck")) or
             any(c.name == "bridge" for c in o.users_collection))]
    if not decks: return 0
    hide = [o for o in sc.objects if o not in decks and not o.hide_viewport]       # trees, cars, wires...: only decks count
    for o in hide: o.hide_viewport = True
    dg.update()
    for o in (list(g.objects) if g else []):
        if o.type != "MESH" or o.name.startswith(("roads", "road_", "sidewalk", "curb", "water", "pool")): continue
        ch = False
        for v in o.data.vertices:
            x, y, z = v.co
            if not near.contains(Point(x, y)): continue
            ok, loc, nor, i, ob, mx = sc.ray_cast(dg, Vector((x, y, z - 0.5)), Vector((0, 0, 1)), distance=6.5)
            if not ok or not ob.name.startswith(tuple(d.name.split(".")[0] for d in decks)): continue
            zt = RIVER_Z(x, y) + 0.3 + 0.5 * RIB.distance(Point(x, y))
            if zt < z: v.co.z = zt; n += 1; ch = True
        if ch: o.data.update()
    for o in hide: o.hide_viewport = False
    return n


def relevel_water():
    """lift the cell's older water (OSM creek polygons drawn at the lake's level) to its river's level wherever a river
    station is within 60 m, except big water (20 ha+: the Maumee, the lake), as build_downtown does on a build"""
    global _BIG
    if _BIG is None:
        import pickle
        from shapely.ops import unary_union as _u
        _BIG = prep(_u([g.buffer(0) for g in pickle.load(open(os.path.join(WORK, "lidar", "water.pkl"), "rb")) if g.buffer(0).area >= 200000.0]))
    n = 0
    wr = bpy.data.objects.get("water_river")
    if wr is not None:                       # the river water itself at the (now lake-aware) river level
        for v in wr.data.vertices:
            z = RIVER_Z(v.co.x, v.co.y)
            if abs(z - v.co.z) > 0.005: v.co.z = z; n += 1
    for o in [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("water") and o.name != "water_river" and o.library is None]:
        for v in o.data.vertices:
            z = RIVER_Z(v.co.x, v.co.y)
            if abs(z - v.co.z) > 0.01 and not _BIG.contains(Point(v.co.x, v.co.y)): v.co.z = z; n += 1
    return n


done = 0
for tag in tags:
    path = os.path.join(WORK, "cells", tag + ".blend")
    if not os.path.exists(path): continue
    bpy.ops.wm.open_mainfile(filepath=path); sc = bpy.context.scene
    if RELEVEL:          # cells done before relevel_water() lifted whole creek polygons: lift them now
        if sc.get("gc_banks") or not bpy.data.objects.get("water_river"): continue
        D = json.load(open(os.path.join(WORK, "rows", re.match(r"r\d+_c[+-]\d+", tag).group(0), "area.json")))
        area = sbox(*D["bbox"]); water = Polygon()
        exec(open(os.path.join(HERE, "rivers.py")).read())
        nv = relevel_water()
        from shapely.ops import unary_union as _uu2
        nb = banks_under_bridges(_uu2(RIVER_RIBBONS)) if RIVER_RIBBONS else 0; sc["gc_relevel3"] = 1; sc["gc_banks"] = 1
        print("banks under bridges", tag, nb, flush=True)
        bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
        print("relevel", tag, nv, "vertices", flush=True); continue
    if sc.get("gc_rivers") or bpy.data.objects.get("water_river"): continue
    D = json.load(open(os.path.join(WORK, "rows", re.match(r"r\d+_c[+-]\d+", tag).group(0), "area.json")))   # town pieces: r02_c-14_sylvania
    x0, y0, x1, y1 = D["bbox"]; area = sbox(x0, y0, x1, y1); water = Polygon()
    exec(open(os.path.join(HERE, "rivers.py")).read())
    if not RIVER_RIBBONS:
        sc["gc_rivers"] = 1; bpy.ops.wm.save_as_mainfile(filepath=path, compress=True); continue
    from shapely.ops import unary_union
    RIB = unary_union(RIVER_RIBBONS); RP = prep(RIB); RPW = prep(RIB.buffer(8.0)); RPT = prep(RIB.buffer(-1.0))
    g = bpy.data.collections.get("ground")
    wb = bmesh.new(); moved = 0
    RIBI = prep(RIB)

    def water_tri(pts):
        vs = [wb.verts.new((x, y, RIVER_Z(x, y))) for x, y in pts]
        try: wb.faces.new(vs)
        except ValueError: pass

    for o in (list(g.objects) if g else []):
        if o.type != "MESH" or o.name.startswith(KEEP) or o.name.startswith("water"): continue
        land = not o.name.startswith("underlay")
        bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
        uvl = bm.loops.layers.uv[:]
        kill, add = [], []
        for f in bm.faces:
            q = [v.co.copy() for v in f.verts]
            P = Polygon([(c.x, c.y) for c in q])
            if not P.is_valid or P.area < 1e-6 or not RIBI.intersects(P): continue
            kill.append(f)
            if RP.contains(P):
                if land: water_tri([(c.x, c.y) for c in q]); moved += 1
                continue
            inside, outside = P.intersection(RIB), P.difference(RIB)
            if land:
                for t in shapely.constrained_delaunay_triangles(inside).geoms if not inside.is_empty else []:
                    if t.area > 1e-6: water_tri(list(t.exterior.coords)[:3])
                moved += 1
            if outside.is_empty: continue
            # the land part goes back with its height, UVs and face data interpolated from the original triangle
            a, b, c = q[0], q[1], q[2]
            den = (b.y - c.y) * (a.x - c.x) + (c.x - b.x) * (a.y - c.y)
            if abs(den) < 1e-9: continue
            uvs = [[l[u].uv.copy() for l in f.loops] for u in uvl]
            for t in shapely.constrained_delaunay_triangles(outside).geoms:
                if t.area < 1e-6: continue
                add.append((f, list(t.exterior.coords)[:3], (a, b, c, den), uvs))
        for f, pts, (a, b, c, den), uvs in add:
            vs, ws = [], []
            for x, y in pts:
                w1 = ((b.y - c.y) * (x - c.x) + (c.x - b.x) * (y - c.y)) / den
                w2 = ((c.y - a.y) * (x - c.x) + (a.x - c.x) * (y - c.y)) / den; w3 = 1 - w1 - w2
                vs.append(bm.verts.new((x, y, w1 * a.z + w2 * b.z + w3 * c.z))); ws.append((w1, w2, w3))
            if (vs[1].co.x - vs[0].co.x) * (vs[2].co.y - vs[0].co.y) - (vs[1].co.y - vs[0].co.y) * (vs[2].co.x - vs[0].co.x) < 0:
                vs = [vs[0], vs[2], vs[1]]; ws = [ws[0], ws[2], ws[1]]
            try: nf = bm.faces.new(vs, f)
            except ValueError: continue
            for k, u in enumerate(uvl):
                o0 = uvs[k]
                for lp, (w1, w2, w3) in zip(nf.loops, ws):
                    lp[u].uv = o0[0] * w1 + o0[1] * w2 + o0[2] * w3 if len(o0) >= 3 else o0[0]
        if kill:
            bmesh.ops.delete(bm, geom=kill, context="FACES")
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
            bm.to_mesh(o.data)
        bm.free()
    relevel_water(); banks_under_bridges(RIB); sc["gc_banks"] = 1
    if moved:
        bmesh.ops.remove_doubles(wb, verts=wb.verts, dist=0.01)
        me = bpy.data.meshes.new("water_river"); wb.to_mesh(me); me.materials.append(water_mat())
        ob = bpy.data.objects.new("water_river", me); (g or sc.collection).objects.link(ob)
    wb.free()
    tc = bpy.data.collections.get("trees"); nt = 0
    for o in (list(tc.objects) if tc else []):
        if RPT.contains(Point(o.location.x, o.location.y)): bpy.data.objects.remove(o); nt += 1
    sc["gc_rivers"] = 1
    bpy.data.orphans_purge(do_local_ids=True, do_recursive=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True); done += 1
    print("rivers", tag, "%d reaches, %d ground faces to water, %d trees out" % (len(RIVER_RIBBONS), moved, nt), flush=True)
print("cells with rivers added", done)
