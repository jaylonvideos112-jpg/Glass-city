"""Cut a shape out of a built cell's ground, exactly along its edge (shared by add_rivers.py and add_pools.py).

cut_ground(collection, shape, inside=None, keep=KEEP, also_underlay=True)
  Every ground face (mesh objects in `collection`, skipping names that start with one of `keep`) that overlaps `shape`
  is removed; a face that crosses the edge is split along it and its outside part goes back with its height, UVs and
  face data interpolated from the original triangle. For each piece inside the shape (as a list of (x, y) triangles)
  `inside(tris)` is called (rivers turn them into water); underlay faces are only removed. Returns the number of
  faces cut. Needs bpy and shapely 2.1+ (constrained_delaunay_triangles).
"""
import bmesh, shapely
from shapely.geometry import Polygon
from shapely.prepared import prep

KEEP = ("roads", "road_", "sidewalk", "curb", "lots", "sports", "walk_fill", "golf_bunker", "bridge", "rail", "shoulder",
        "plaza", "water", "pool")


def cut_ground(col, shape, inside=None, keep=KEEP, also_underlay=True):
    RP, RI = prep(shape), prep(shape)
    n = 0
    for o in (list(col.objects) if col else []):
        if o.type != "MESH" or o.name.startswith(keep): continue
        land = not o.name.startswith("underlay")
        if not land and not also_underlay: continue
        bm = bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table()
        uvl = bm.loops.layers.uv[:]
        kill, add = [], []
        for f in bm.faces:
            q = [v.co.copy() for v in f.verts]
            P = Polygon([(c.x, c.y) for c in q])
            if not P.is_valid or P.area < 1e-6 or not RI.intersects(P): continue
            kill.append(f); n += 1
            if RP.contains(P):
                if land and inside: inside([[(c.x, c.y) for c in q]])
                continue
            ins, outs = P.intersection(shape), P.difference(shape)
            if land and inside and not ins.is_empty:
                inside([list(t.exterior.coords)[:3] for t in shapely.constrained_delaunay_triangles(ins).geoms if t.area > 1e-6])
            if outs.is_empty or len(q) != 3: continue
            a, b, c = q
            den = (b.y - c.y) * (a.x - c.x) + (c.x - b.x) * (a.y - c.y)
            if abs(den) < 1e-9: continue
            uvs = [[l[u].uv.copy() for l in f.loops] for u in uvl]
            for t in shapely.constrained_delaunay_triangles(outs).geoms:
                if t.area > 1e-6: add.append((f, list(t.exterior.coords)[:3], (a, b, c, den), uvs))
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
                    lp[u].uv = o0[0] * w1 + o0[1] * w2 + o0[2] * w3
        if kill:
            bmesh.ops.delete(bm, geom=kill, context="FACES")
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
            bm.to_mesh(o.data)
        bm.free()
    return n
