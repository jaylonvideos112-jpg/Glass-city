"""Split a big industrial footprint (a factory hall, a whole assembly plant) into roof-level blocks for a hand-built
campus: the LiDAR height grid is smoothed, cut into height bands, and every band becomes one flat-roofed block per
connected region with its own height (sparse roof returns are averaged over 7 m first) and an aerial-sampled roof colour. Hall walls are pale precast / panel over a
darker concrete base, with rooftop units scaled to the roof area. Reference data (LiDAR, aerial) stays outside the repo.
usage: python3 tools/photoreal/industrial_layers.py OSM.json HAG_DIR AERIAL.jpg X0 Y0 X1 Y1 OUT.json ID [ID ...]
       (X0 Y0 X1 Y1 = the aerial's plan box; OUT.json gets {"blocks": [...]} to paste into a *_campus.json)"""
import sys, json
import numpy as np, cv2
from PIL import Image
from shapely.geometry import Polygon, MultiPolygon
if "unary_union" not in globals(): from shapely.ops import unary_union   # keep the builder's safe merge when exec'd

OSM, HAG, AER = sys.argv[1:4]; AX0, AY0, AX1, AY1 = map(float, sys.argv[4:8]); OUT = sys.argv[8]; IDS = sys.argv[9:]
J = json.load(open(OSM)); H = np.load(HAG + "/hag.npz"); hag = np.nan_to_num(H["hag"]); hx0, hy0, cell = float(H["x0"]), float(H["y0"]), float(H["cell"])
img = np.asarray(Image.open(AER).convert("RGB")).astype(float); s_ = img.shape[1] / (AX1 - AX0)
STEP, MIN_AREA = 2.0, 150.0


def to_px(pts): return np.array([[(x - hx0) / cell, (y - hy0) / cell] for x, y in pts], np.int32)


def roof_hex(poly):
    """mean aerial colour inside the polygon, lifted a little (the aerial is darker than the roofs read in game)"""
    m = np.zeros(img.shape[:2], np.uint8)
    cv2.fillPoly(m, [np.array([[(x - AX0) * s_, (AY1 - y) * s_] for x, y in poly.exterior.coords], np.int32)], 1)
    c = img[m > 0].mean(0) if m.any() else np.array([170, 170, 168])
    c = np.clip(c * 1.08, 0, 255)
    return "#%02x%02x%02x" % tuple(int(v) for v in c)


blocks = []
for b in J["buildings"]:
    if b["id"] not in IDS: continue
    fp = Polygon(b["ring"]).buffer(0)
    for ring in b.get("holes", []): fp = fp.difference(Polygon(ring))
    mask = np.zeros(hag.shape, np.uint8)
    for g in getattr(fp, "geoms", [fp]):
        cv2.fillPoly(mask, [to_px(g.exterior.coords)], 1)
        for it in g.interiors: cv2.fillPoly(mask, [to_px(it.coords)], 0)
    hv = np.clip(hag, 0, 60).astype(np.float32); ok = (hv > 1.0).astype(np.float32)          # roof returns are sparse on big flat roofs:
    num = cv2.blur(hv * ok, (15, 15)); den = cv2.blur(ok, (15, 15))                           # average the returns that exist nearby
    h = cv2.medianBlur(np.where(den > 0.02, num / np.maximum(den, 1e-3), 0).astype(np.float32), 5)
    lab = np.where(mask > 0, np.clip(np.round(h / STEP), 1, 30), 0).astype(np.uint8)
    for k in (9, 9, 7): lab = np.where(mask > 0, cv2.medianBlur(lab, k), 0).astype(np.uint8)
    for L in sorted(set(np.unique(lab)) - {0}):                                                    # one block per band region, height = the band
        mL = cv2.morphologyEx((lab == L).astype(np.uint8), cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))          # square off the band edges
        mL = cv2.morphologyEx(mL, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
        cs, _ = cv2.findContours(mL, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        parts = []
        for c in cs:
            c = cv2.approxPolyDP(c, 4.0, True)[:, 0, :]
            if len(c) >= 3: parts.append(Polygon([(hx0 + (px + 0.5) * cell, hy0 + (py + 0.5) * cell) for px, py in c]).buffer(0))
        U = unary_union(parts).intersection(fp) if parts else Polygon()
        for q in getattr(U, "geoms", [U]):
            if q.geom_type != "Polygon" or q.area < MIN_AREA: continue
            q = q.simplify(1.5); hh = float(L * STEP)
            blocks.append({"poly": [[round(x, 1), round(y, 1)] for x, y in list(q.exterior.coords)[:-1]], "h": hh, "floor": hh,
                           "wall": {"tex": "concrete_wall_008", "tint": [0.9, 0.87, 0.8], "size": 3.0}, "windows": {"style": "none"},
                           "base": {"h": 3.0, "wall": {"tex": "concrete_wall_008", "tint": [0.74, 0.72, 0.68], "size": 2.5}},
                           "roof": {"type": "flat", "color": roof_hex(q), "rtu": max(0, int(q.area / 600))}, "parapet": 0.6, "cap": "#b9bbb8",
                           "_src": b["id"]})
blocks.sort(key=lambda d: -Polygon(d["poly"]).area)
json.dump({"blocks": blocks}, open(OUT, "w"), indent=1)
print(len(blocks), "blocks; heights", sorted(set(d["h"] for d in blocks))[:40])
