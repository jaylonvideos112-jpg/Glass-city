"""Hand-built downtown towers: turn one or more OSM footprints plus the full-density LiDAR into a campus JSON whose
blocks are the building's real setbacks (tiers), each dressed in a facade style picked for that building by research.
A tier is the region where the smoothed LiDAR height is at least a band height; a new tier starts wherever the floor
plate shrinks by more than 8 % (setbacks, a crown, a penthouse). Each block rises from the ground to its tier's top
(the lower, wider tiers wrap round it), so the campus builder makes clean stepped massing.
usage: python3 tools/photoreal/tower_campus.py OSM.json HAG_DIR SPEC.json OUT_campus.json
SPEC: {"key", "name", "game_name", "_research", "buildings": [{"id", "style": {block keys for campus.py: wall, base,
       windows, floor, parapet, cap, bands, roof...}, "crown": {style for the top tier, optional}, "band": 3.0, "max_h" (drop tiers above), "crown_max",
       "min_area": 30}], other campus keys (signs, entrances, porticos ...) passed through}"""
import sys, json
import numpy as np, cv2
from shapely.geometry import Polygon
if "unary_union" not in globals(): from shapely.ops import unary_union   # keep the builder's safe merge when exec'd


def tiers(pg, hag, x0, y0, cell, band=3.0, min_area=30.0):
    minx, miny, maxx, maxy = pg.bounds
    i0, i1 = max(0, int((miny - y0) / cell) - 2), min(hag.shape[0], int((maxy - y0) / cell) + 3)
    j0, j1 = max(0, int((minx - x0) / cell) - 2), min(hag.shape[1], int((maxx - x0) / cell) + 3)
    sub = np.nan_to_num(hag[i0:i1, j0:j1]).astype(np.float32)
    mask = np.zeros(sub.shape, np.uint8)
    pts = np.array([[(x - x0) / cell - j0, (y - y0) / cell - i0] for x, y in pg.exterior.coords], np.int32)
    cv2.fillPoly(mask, [pts], 1)
    k7 = np.ones((7, 7), np.uint8)                         # roofs return sparsely at 0.5 m: grey closing fills the gaps
    sm = cv2.medianBlur(cv2.erode(cv2.dilate(sub, k7), k7), 5) * mask
    top = float(np.percentile(sm[mask > 0], 99)) if mask.sum() else 0
    out, prev_area = [], None
    levels = np.arange(band, top + band, band)
    regions = []
    for lv in levels:
        m = ((sm >= lv) & (mask > 0)).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        polys = []
        for c in cs:
            if len(c) < 3: continue
            P = Polygon([(x0 + (j0 + p[0][0] + 0.5) * cell, y0 + (i0 + p[0][1] + 0.5) * cell) for p in c]).buffer(0)
            if P.area >= min_area: polys.append(P.simplify(cell * 1.2))
        g = unary_union(polys).intersection(pg) if polys else None
        regions.append((lv, g))
    # walk the levels: keep a tier wherever the plate shrinks by > 8 %
    cur, cur_top = None, None
    for lv, g in regions:
        if g is None or g.is_empty:
            continue
        if cur is None:
            cur, cur_top = g, lv; continue
        if g.area < cur.area * 0.92:
            out.append((cur, cur_top)); cur = g
        cur_top = lv
    if cur is not None:
        hs = sm[(mask > 0)]
        out.append((cur, min(top, cur_top + band * 0.5)))
    # the first (widest) tier uses the OSM footprint itself
    if out: out[0] = (pg, out[0][1])
    return out, top


def main():
    OSM, HAG, SPEC, OUT = sys.argv[1:5]
    J = json.load(open(OSM)); S = json.load(open(SPEC)); H = np.load(HAG + "/hag.npz")
    hag = H["hag"]; x0, y0, cell = float(H["x0"]), float(H["y0"]), float(H["cell"])
    B = {b["id"]: b for b in J["buildings"]}
    blocks, repl = [], []
    for spec in S["buildings"]:
        b = B[spec["id"]]; pg = Polygon(b["ring"]).buffer(0)
        T, top = tiers(pg, hag, x0, y0, cell, spec.get("band", 3.0), spec.get("min_area", 30.0))
        if spec.get("max_h"): T = [(g, min(h, spec["max_h"])) for g, h in T if h <= spec["max_h"] + spec.get("band", 3.0)] or T[:1]   # "max_h": drop tiers above (a demolished tower still in the 2016 LiDAR)
        print(spec["id"], b["tags"].get("name"), "top", round(top, 1), "tiers", [(round(g.area), round(h, 1)) for g, h in T])
        for k, (g, h) in enumerate(T):
            if k > 0: g = g.intersection(pg.buffer(-0.2 * k, join_style=2))     # upper tiers sit just inside: no coplanar walls
            g = g.buffer(1.0, join_style=2).buffer(-1.0, join_style=2)           # close slits between touching parts (black seams)
            for p in (getattr(g, "geoms", None) or [g]):
                if p.geom_type != "Polygon" or p.area < spec.get("min_area", 30.0): continue
                st = dict(spec["style"])
                if k == len(T) - 1 and len(T) > 1 and spec.get("crown") and T[-1][0].area < spec.get("crown_max", 0.6) * T[0][0].area: st.update(spec["crown"])   # a crown only on a real top tier, not a whole-plan tier
                blk = {"name": "%s tier %d" % (b["tags"].get("name") or spec["id"], k), "poly": [[round(x, 2), round(y, 2)] for x, y in list(p.exterior.coords)[:-1]],
                       "h": round(h, 1)}
                blk.update(st)
                if k > 0: blk.pop("base", None)
                blocks.append(blk)
        repl.append(spec["id"])
    C = {k: v for k, v in S.items() if k != "buildings"}
    C["blocks"] = blocks + S.get("extra_blocks", [])
    C.setdefault("replaces_buildings", []); C["replaces_buildings"] += repl
    C.setdefault("replaces_replicas", []); C["replaces_replicas"] += S.get("replicas", repl)
    C.pop("extra_blocks", None); C.pop("replicas", None)
    if "centre" not in C:
        cs = [Polygon(B[s["id"]]["ring"]).centroid for s in S["buildings"]]; C["centre"] = [round(sum(c.x for c in cs) / len(cs), 1), round(sum(c.y for c in cs) / len(cs), 1)]
    json.dump(C, open(OUT, "w"), indent=1)
    print("wrote", OUT, len(blocks), "blocks")


if __name__ == "__main__":
    main()
