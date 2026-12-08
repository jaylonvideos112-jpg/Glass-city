"""Add swimming pools to built map cells in place (owner, 2026-12-08: map leftovers). Sites and shapes: pools.py.

usage: bpyenv/bin/python -I tools/photoreal/add_pools.py -- WORK [CELL_TAG ...] [--worker N/M]

Default: every built main / town cell in cells_status.json (ring cells are invented countryside: none). For each pool:
in-ground ones cut their deck out of the lawn (cellcut.py; a pool whose spot has no ground, e.g. outside the kept land,
is dropped) and sit at the lowest DEM height under them; above-ground ones stand on the lawn where there is ground
within 6 m. All of a cell's pools are one `pools` mesh in the ground collection, with pool_* materials (rippled clear
turquoise water, pale blue plaster, concrete deck, coping, steel or vinyl sides). Done cells get scene["gc_pools"] = 1.
"""
import bpy, sys, os, json, math, glob, re
import numpy as np
from shapely.geometry import Point

argv = sys.argv[sys.argv.index("--") + 1:]
WORK = argv[0]; worker = None
if "--worker" in argv:
    i = argv.index("--worker"); worker = tuple(int(x) for x in argv[i + 1].split("/")); argv = argv[:i] + argv[i + 2:]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import pools as PL
import cellcut as CC

tags = argv[1:]
if not tags:
    st = json.load(open(os.path.join(HERE, "cells_status.json")))
    tags = sorted(t for t, v in st.items() if v.get("ok") and v.get("piece") != "ring" and not t.startswith("ring"))
if worker: tags = tags[worker[0]::worker[1]]
DATUM = 176.0
_dem = {}


def _tile(cx, cy):
    if (cx, cy) not in _dem:
        f = os.path.join(WORK, "lidar", "dem", "%d_%d.npz" % (cx, cy))
        _dem[(cx, cy)] = np.load(f)["h"].astype(np.float32) / 100.0 + 150.0 - DATUM if os.path.exists(f) else None
    return _dem[(cx, cy)]


def TZ(x, y):
    gx = x / 4.0 - 0.5; gy = y / 4.0 - 0.5
    i0 = math.floor(gx); j0 = math.floor(gy); fx = gx - i0; fy = gy - j0; v = 0.0
    for di, dj, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        t = _tile((i0 + di) // 125, (j0 + dj) // 125)
        v += w * (float(t[124 - (j0 + dj) % 125, (i0 + di) % 125]) if t is not None else 0.0)
    return v


def pool_mat(key):
    n = "pool_" + key
    if n in bpy.data.materials: return bpy.data.materials[n]
    rgb, rough, metal = PL.POOL_MATS[key]
    m = bpy.data.materials.new(n); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if key == "water":            # small wind ripples, a little see-through to the plaster below
        tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.2
        L.new(tc.outputs["Object"], nz.inputs["Vector"]); bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.08
        L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
        b.inputs["Transmission Weight"].default_value = 0.35; b.inputs["IOR"].default_value = 1.33
    elif key in ("deck", "plaster"):   # weathered: stains and patchiness
        tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.6
        L.new(tc.outputs["Object"], nz.inputs["Vector"]); mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"
        mx.inputs["A"].default_value = (*rgb, 1); mx.inputs["B"].default_value = (*(c * 0.72 for c in rgb), 1)
        L.new(nz.outputs["Fac"], mx.inputs["Factor"]); L.new(mx.outputs["Result"], b.inputs["Base Color"])
    return m


done = 0
for tag in tags:
    rt = re.match(r"r\d+_c[+-]\d+", tag).group(0)           # town pieces: r02_c-14_sylvania -> rows/r02_c-14
    path = os.path.join(WORK, "cells", tag + ".blend"); ap = os.path.join(WORK, "rows", rt, "area.json")
    if not os.path.exists(path) or not os.path.exists(ap): continue
    bpy.ops.wm.open_mainfile(filepath=path); sc = bpy.context.scene
    if sc.get("gc_pools") or bpy.data.objects.get("pools"): continue
    D = json.load(open(ap)); sp = os.path.join(WORK, "rows", rt, "study.json")
    trees = json.load(open(sp)).get("trees", []) if os.path.exists(sp) else []
    sites = PL.pool_sites(D, trees, D["bbox"])
    g = bpy.data.collections.get("ground")
    gv = []
    for o in (list(g.objects) if g else []):
        if o.type == "MESH" and (o.name.startswith("grass") or o.name.startswith("underlay")):
            co = np.zeros(len(o.data.vertices) * 3, dtype=np.float32); o.data.vertices.foreach_get("co", co)
            gv.append(co.reshape(-1, 3)[::7, :2])
    GV = np.concatenate(gv) if gv else np.zeros((0, 2))
    V, F, M, mats, n = [], [], [], [], {"inground": 0, "above": 0}
    for s in sites:
        P = s["poly"]; c = P.centroid
        if s["kind"] == "inground":
            if CC.cut_ground(g, P.buffer(1.3, join_style=2)) == 0: continue
            z0 = min([TZ(x, y) for x, y in list(P.exterior.coords)[::3]] + [TZ(c.x, c.y)])
        else:
            if len(GV) == 0 or np.min(np.hypot(GV[:, 0] - c.x, GV[:, 1] - c.y)) > 6.0: continue
            z0 = min(TZ(x, y) for x, y in list(P.exterior.coords)[::4]) - 0.02
        for mk, pts in PL.pool_parts(s, z0):
            if mk not in mats: mats.append(mk)
            o = len(V); V.extend(pts); F.append(list(range(o, o + len(pts)))); M.append(mats.index(mk))
        n[s["kind"]] += 1
    if F:
        me = bpy.data.meshes.new("pools"); me.from_pydata(V, [], F)
        for mk in mats: me.materials.append(pool_mat(mk))
        for p, mi in zip(me.polygons, M): p.material_index = mi
        me.validate(); ob = bpy.data.objects.new("pools", me); (g or sc.collection).objects.link(ob)
    sc["gc_pools"] = 1
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True); done += 1
    print("pools", tag, "in-ground %d, above-ground %d" % (n["inground"], n["above"]), flush=True)
print("cells with pools added", done)
