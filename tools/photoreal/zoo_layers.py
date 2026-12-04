"""Split a building into roof-level blocks from the 2016 LiDAR and the 0.12 m aerial (used for the zoo's main buildings).
Red clay-tile roofs (read from the aerial colour) become hip-roofed blocks with the real eave height and rise; every other
roof is cut into flat plateaus by LiDAR height (2 m bands), each one a flat block coloured like the aerial.
usage: python3 zoo_layers.py OSM_AREA.json HAG_DIR AERIAL.jpg BBOX_X0 BBOX_Y0 BBOX_X1 BBOX_Y1 OUT.json ID[:wallkey] ...
OUT.json = {id: [campus blocks]}.  (Research aids live outside the repo; the generated blocks are checked into zoo_campus.json.)"""
import sys, json, math
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from shapely.geometry import Polygon, box
if "unary_union" not in globals(): from shapely.ops import unary_union   # keep the builder's safe merge when exec'd
Image.MAX_IMAGE_PIXELS = None
osm, hagd, aer, X0, Y0, X1, Y1, OUT = sys.argv[1], sys.argv[2], sys.argv[3], *map(float, sys.argv[4:8]), sys.argv[8]
ids = sys.argv[9:]
D = json.load(open(osm)); B = {b["id"]: b for b in D["buildings"]}
z = np.load(hagd + "/hag.npz"); H = z["hag"].astype(np.float32)[::-1]       # row 0 = south
hx0, hy0, c = float(z["x0"]), float(z["y0"]), float(z["cell"])
ny, nx = H.shape
im = Image.open(aer).convert("RGB").resize((nx, ny), Image.BOX); A = np.asarray(im).astype(float)[::-1]
# the HAG grid and the aerial cover the same 360 m box
STONE = {"tex": "large_sandstone_blocks", "tint": [1.0, 0.93, 0.82], "size": 1.1}
STUCCO = {"tex": "concrete_wall_008", "tint": [0.93, 0.86, 0.72], "size": 2.5}
BRICK = {"tex": "brick_wall_001", "tint": [0.85, 0.6, 0.48], "size": 2.0}
WALL = {"stone": STONE, "stucco": STUCCO, "brick": BRICK}
Hm = ndi.median_filter(H, size=5)


def cells_poly(mask, ox, oy):
    ys, xs = np.where(mask)
    if not len(ys): return None
    return unary_union([box(ox + x * c, oy + y * c, ox + (x + 1) * c, oy + (y + 1) * c) for y, x in zip(ys, xs)]).buffer(c * 0.6).buffer(-c * 0.6)


def pieces(g):
    return [p for p in (g.geoms if hasattr(g, "geoms") else [g]) if p.geom_type == "Polygon" and p.area > 9]


out = {}
for spec in ids:
    bid, wk = (spec.split(":") + ["stucco"])[:2]
    ring = B[bid]["ring"]; pg = Polygon(ring).buffer(0)
    minx, miny, maxx, maxy = pg.bounds
    j0, j1 = int((minx - hx0) / c) - 1, int((maxx - hx0) / c) + 2; i0, i1 = int((miny - hy0) / c) - 1, int((maxy - hy0) / c) + 2
    i0, j0, i1, j1 = max(i0, 0), max(j0, 0), min(i1, ny), min(j1, nx)
    if i1 <= i0 or j1 <= j0: print(bid, 'outside this grid, skipped'); continue
    sub = np.zeros((i1 - i0, j1 - j0), bool)
    for i in range(i0, i1):
        for j in range(j0, j1):
            if pg.contains(box(hx0 + j * c, hy0 + i * c, hx0 + (j + 1) * c, hy0 + (i + 1) * c).centroid): sub[i - i0, j - j0] = True
    h = Hm[i0:i1, j0:j1]; a = A[i0:i1, j0:j1]
    red = (a[..., 0] > a[..., 1] + 14) & (a[..., 0] > a[..., 2] + 22) & (a[..., 0] > 95) & sub
    red = ndi.binary_closing(ndi.binary_opening(red, iterations=2), iterations=3) & sub
    ox, oy = hx0 + j0 * c, hy0 + i0 * c
    blocks = []; taken = np.zeros_like(sub)
    lab, n = ndi.label(red)
    for k in range(1, n + 1):
        m = lab == k
        if m.sum() * c * c < 25: continue
        g = cells_poly(m, ox, oy)
        for p in pieces(g):
            hh = h[m]; eave = float(np.percentile(hh, 12)); peak = float(np.percentile(hh, 97))
            rect = p.area / p.minimum_rotated_rectangle.area
            col = a[m].mean(0); hexc = "#%02x%02x%02x" % tuple(int(max(0, min(255, v * 0.8))) for v in col)
            roof = {"type": "hip", "rise": round(max(1.0, peak - eave), 1), "color": hexc} if rect > 0.9 and peak - eave > 1.2 else {"type": "flat", "color": hexc}
            blocks.append({"poly": [[round(x, 1), round(y, 1)] for x, y in p.simplify(0.4).exterior.coords[:-1]], "h": round(eave if roof["type"] == "hip" else peak, 1), "floor": round(eave / max(1, round(eave / 4.2)), 2), "wall": WALL[wk],
                           "windows": {"style": "punched", "bay": 3.4, "u": [0.2, 0.8], "v": [0.3, 0.78]}, "roof": roof})
        taken |= m
    rest = sub & ~ndi.binary_dilation(taken, iterations=1)
    lab, n = ndi.label(ndi.binary_closing(rest, iterations=2) & sub)          # one flat block per connected non-tile part (roof clutter must not shatter it)
    for k in range(1, n + 1):
        mm = lab == k
        if mm.sum() * c * c < 14: continue
        hh = float(np.percentile(h[mm & (h > 2)], 60)) if (mm & (h > 2)).any() else 0
        if hh < 2: continue
        col = a[mm].mean(0); hexc = "#%02x%02x%02x" % tuple(int(max(0, min(255, v * 0.85))) for v in col)
        for p in pieces(cells_poly(mm, ox, oy)):
            blocks.append({"poly": [[round(x, 1), round(y, 1)] for x, y in p.simplify(0.4).exterior.coords[:-1]], "h": round(hh, 1), "floor": round(hh / max(1, round(hh / 4.2)), 2), "wall": WALL[wk],
                           "windows": {"style": "none"} if wk == "stone" else {"style": "punched", "bay": 3.4, "u": [0.2, 0.8], "v": [0.3, 0.78]}, "roof": {"type": "flat", "color": hexc, "rtu": 2}, "parapet": 0.4, "cap": "#cfcac0"})
    out[bid] = blocks; print(bid, B[bid]["tags"].get("name"), len(blocks), "blocks")
json.dump(out, open(OUT, "w"))
