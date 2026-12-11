"""Real house paint in place (owner, 2026-12-09: real house colours, East Toledo first): recolour the house walls and
trim of built cells with the paint and trim measured from each house's county photo (tools/pipeline/house_looks.py),
without rebuilding. Houses are merged into one mesh per material with a per-face "fcol" colour (houses.py), so each
painted wall / trim face takes the colour of the house footprint it sits on. Brick and stone walls keep their texture.

usage: blender-python add_houselooks.py -- WORK LOOKS_KEYS.json [CELL ...]
  LOOKS_KEYS.json: {building_id: {"wall": "#rrggbb", "trim": "#rrggbb"|null}} (made by houselooks_keys.py)
  no CELL: every cell file that holds at least one building in LOOKS_KEYS. Marks each done cell in
  WORK/cells/houselooks_done.json (re-running repaints with the newest colours)."""
import sys, os, re, json, glob
import numpy as np
import bpy
from shapely.geometry import Polygon
import shapely

a = sys.argv[sys.argv.index("--") + 1:]
WORK, KEYS = a[0], a[1]; ONLY = a[2:]
LK = json.load(open(KEYS))
PAINTED = ("hw_vinyl", "hw_wood", "hw_stucco", "hw_block")


def lin(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c] + [1.0]


def cell_area(cell): return re.match(r"(r\d+_c[+-]\d+)", cell).group(1)


cells = ONLY or sorted(os.path.basename(f)[:-6] for f in glob.glob(os.path.join(WORK, "cells", "r*.blend")))
DONE_F = os.path.join(WORK, "cells", "houselooks_done.json")
done = json.load(open(DONE_F)) if os.path.exists(DONE_F) else {}
for cell in cells:
    af = os.path.join(WORK, "rows", cell_area(cell), "area.json")
    if not os.path.exists(af): continue
    foots = []
    for b in json.load(open(af))["buildings"]:
        lk = LK.get(b["id"])
        if not lk: continue
        try: p = Polygon(b["ring"])
        except Exception: continue
        if p.is_valid: foots.append((p, lk))
    if not foots: continue
    bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, "cells", cell + ".blend"))
    n = 0
    for ob in bpy.data.objects:
        if ob.type != "MESH" or not ob.data.materials: continue
        mn = [m.name.split(".")[0] if m else "" for m in ob.data.materials]
        wall = [i for i, m in enumerate(mn) if m in PAINTED]; trim = [i for i, m in enumerate(mn) if m == "house_trim"]
        if not wall and not trim: continue
        me = ob.data; at = me.attributes.get("fcol")
        if at is None or at.domain != "FACE": continue
        F = len(me.polygons)
        cen = np.zeros(F * 3, np.float32); me.polygons.foreach_get("center", cen); cen = cen.reshape(-1, 3)
        M = np.array(ob.matrix_world); cen = cen @ M[:3, :3].T + M[:3, 3]
        mi = np.zeros(F, np.int32); me.polygons.foreach_get("material_index", mi)
        col = np.zeros(F * 4, np.float32); at.data.foreach_get("color", col); col = col.reshape(-1, 4)
        isw = np.isin(mi, wall); ist = np.isin(mi, trim)
        best = np.full(F, 1e9, np.float32)
        for p, lk in foots:
            x0, y0, x1, y1 = p.bounds
            m = (isw | ist) & (cen[:, 0] > x0 - 3) & (cen[:, 0] < x1 + 3) & (cen[:, 1] > y0 - 3) & (cen[:, 1] < y1 + 3)
            if not m.any(): continue
            idx = np.nonzero(m)[0]
            inside = shapely.contains_xy(p.buffer(2.5), cen[idx, 0], cen[idx, 1])
            idx = idx[inside]
            if not len(idx): continue
            c = p.centroid; d = np.hypot(cen[idx, 0] - c.x, cen[idx, 1] - c.y)
            take = d < best[idx]; idx = idx[take]; best[idx] = d[take]
            wv = lin(lk["wall"]); tv = lin(lk["trim"]) if lk.get("trim") else None
            ww = idx[isw[idx]]; col[ww] = wv; n += len(ww)
            if tv is not None:
                tt = idx[ist[idx]]; col[tt] = tv
        at.data.foreach_set("color", col.ravel()); me.update()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, "cells", cell + ".blend"), compress=True)
    done[cell] = len(foots); json.dump(done, open(DONE_F, "w"))
    print(cell, "houses", len(foots), "wall faces", n, flush=True)
