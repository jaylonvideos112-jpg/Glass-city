"""Add business signs to built map cells in place (no rebuild), the same way build_downtown.py does on a build
(bizsigns.py). Owner, 2026-12-10: every business has a sign name; "work on things the other Claude can pick up".

usage: bpyenv/bin/python -I tools/photoreal/add_signs.py -- WORK [CELL_TAG ...] [--worker N/M]
Default: every built main / town cell in cells_status.json whose area holds a business from
source_data/business_survey.json (ring cells are invented countryside: none). For each cell it rebuilds what
bizsigns.py needs from rows/<tag>/area.json (non-house building footprints with their LiDAR ground and eave, road
polygons from the OSM road widths), execs bizsigns.py, and saves the cell. Signs go into a `signs` collection;
sign textures are written to WORK/photoreal/signs/ and packed into the .blend so assembled tiles keep them.
Done cells get scene["gc_signs"] = 1 and are skipped later; cells built after 2026-12-10 already have a `signs` collection.
"""
import bpy, sys, os, json, math, re
import numpy as np
from shapely.geometry import Polygon, Point, LineString, box as sbox
from shapely.ops import unary_union
from shapely.strtree import STRtree

argv = sys.argv[sys.argv.index("--") + 1:]
WORK = argv[0]; worker = None
if "--worker" in argv:
    i = argv.index("--worker"); worker = tuple(int(x) for x in argv[i + 1].split("/")); argv = argv[:i] + argv[i + 2:]
HERE = os.path.dirname(os.path.abspath(__file__))
SURV = json.load(open(os.path.join(HERE, "..", "..", "source_data", "business_survey.json")))
tags = argv[1:]
if not tags:
    st = json.load(open(os.path.join(HERE, "cells_status.json")))
    tags = sorted(t for t, v in st.items() if v.get("ok") and v.get("piece") != "ring" and not t.startswith("ring"))
if worker: tags = tags[worker[0]::worker[1]]

DATUM = 176.0
W_ = {"motorway": 22, "trunk": 18, "primary": 16, "secondary": 14, "tertiary": 12, "residential": 10, "unclassified": 10,
      "living_street": 8, "service": 6, "motorway_link": 8, "trunk_link": 8, "primary_link": 8, "secondary_link": 8, "tertiary_link": 8}
_dem = {}


def _tile(cx, cy):
    if (cx, cy) not in _dem:
        f = os.path.join(WORK, "lidar", "dem", "%d_%d.npz" % (cx, cy))
        _dem[(cx, cy)] = np.load(f)["h"].astype(np.float32) / 100.0 + 150.0 - DATUM if os.path.exists(f) else None
    return _dem[(cx, cy)]


def TZ(x, y):      # as build_downtown.TZ (main / town cells)
    gx = x / 4.0 - 0.5; gy = y / 4.0 - 0.5
    i0 = math.floor(gx); j0 = math.floor(gy); fx = gx - i0; fy = gy - j0; v = 0.0
    for di, dj, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
        t = _tile((i0 + di) // 125, (j0 + dj) // 125)
        v += w * (float(t[124 - (j0 + dj) % 125, (i0 + di) % 125]) if t is not None else 0.0)
    return v


def img(p, nc=False):
    im = bpy.data.images.load(p, check_existing=True)
    try: im.pack()
    except Exception: pass
    return im


def plain_mat(name, tex, tint, rough, metal, size, **kw):
    if name in bpy.data.materials: return bpy.data.materials[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*tint, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    return m


def coll(n):
    c = bpy.data.collections.get(n)
    if c is None: c = bpy.data.collections.new(n); bpy.context.scene.collection.children.link(c)
    return c


def p2(c, kind, loc, scale, m, rot=(0, 0, 0), verts=12):
    if kind == "cube":
        V = [(sx * scale[0], sy * scale[1], sz * scale[2]) for sz in (-1, 1) for sy in (-1, 1) for sx in (-1, 1)]
        F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    else:
        V = [(math.cos(a) * scale[0], math.sin(a) * scale[1], z * scale[2]) for z in (-1, 1)
             for a in [2 * math.pi * k / verts for k in range(verts)]]
        F = [tuple(range(verts))[::-1], tuple(range(verts, 2 * verts))] + [(k, (k + 1) % verts, verts + (k + 1) % verts, verts + k) for k in range(verts)]
    me = bpy.data.meshes.new(kind); me.from_pydata(V, [], F); me.materials.append(m)
    o = bpy.data.objects.new(kind, me); o.location = loc; o.rotation_euler = rot; c.objects.link(o); return o


done = 0
for tag in tags:
    rt = re.match(r"r\d+_c[+-]\d+", tag).group(0)           # town pieces: r02_c-14_sylvania -> rows/r02_c-14
    path = os.path.join(WORK, "cells", tag + ".blend"); ap = os.path.join(WORK, "rows", rt, "area.json")
    if not os.path.exists(path) or not os.path.exists(ap): continue
    D = json.load(open(ap)); x0, y0, x1, y1 = D["bbox"]
    if not any(x0 < v["x"] < x1 and y0 < v["y"] < y1 for v in SURV): continue
    bpy.ops.wm.open_mainfile(filepath=path); sc = bpy.context.scene
    if sc.get("gc_signs") or bpy.data.collections.get("signs"): continue
    area = sbox(x0, y0, x1, y1)
    SIGN_BLD, foots = [], []
    for b in D["buildings"]:
        try: pg = Polygon(b["ring"]).buffer(0)
        except Exception: continue
        if pg.is_empty or pg.geom_type != "Polygon": continue
        foots.append(pg)
        t = b["tags"].get("building", "yes"); L_ = b.get("lidar", {})
        eave = float(L_.get("eave", 4.5))
        if t in ("yes", "house", "residential", "detached", "garage", "shed") and pg.area < 330 and eave < 7.5: continue
        g = float(L_["g"]) - DATUM if L_.get("g") else TZ(pg.centroid.x, pg.centroid.y)
        SIGN_BLD.append((b, pg, g, eave))
    rp = []
    for r in D["roads"]:
        hw = r["tags"].get("highway")
        if hw in W_ and len(r["pts"]) > 1:
            rp.append(LineString(r["pts"]).buffer(W_[hw] / 2, cap_style="flat"))
    roads = unary_union(rp) if rp else Polygon()
    G = dict(globals()); G.update(dict(area=area, SIGN_BLD=SIGN_BLD, roads=roads, ROADS_P=roads,
                                       FOOT_P=unary_union(foots) if foots else Polygon(), MAT_SIDE=plain_mat("sign_footing", "", (0.6, 0.59, 0.56), 0.85, 0.0, 1)))
    exec(open(os.path.join(HERE, "bizsigns.py")).read(), G)
    sc["gc_signs"] = 1
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True); done += 1
    print("signs", tag, "wall", G["nwall"], "pylon", G["npole"], flush=True)
print("cells with signs added", done)
