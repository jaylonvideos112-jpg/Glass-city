"""Draft the blocks of a school from full-density LiDAR (tools/photoreal/lidar_hag.py) inside its footprints, as a
starting point for the hand-written campus JSON: heights are grouped into levels (a gym, a two-storey wing, a
one-storey link...), each level's area inside the footprint becomes a block polygon (squared to the building's
main axis, simplified to ~1 m). The hand pass then sets walls, windows, roofs, entrances and fixes anything odd.
usage: python3 tools/photoreal/campus_trace.py LIDARDIR AREA.json OSM_ID[,OSM_ID...] OUT_draft.json [preview.png]"""
import sys, json, math
import numpy as np, cv2
from shapely.geometry import Polygon, MultiPolygon, box
from shapely import affinity
if "unary_union" not in globals(): from shapely.ops import unary_union   # keep the builder's safe merge when exec'd


def main():
    LD, AREA, IDS, OUT = sys.argv[1:5]; PREV = sys.argv[5] if len(sys.argv) > 5 else None
    d = np.load(LD + "/hag.npz"); H = d["hag"]; X0, Y0, c = float(d["x0"]), float(d["y0"]), float(d["cell"])
    H = cv2.morphologyEx(H.astype(np.float32), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))     # fill cells with no return
    A = json.load(open(AREA)); ids = IDS.split(",")
    if IDS.startswith("lidar:"):            # no usable footprints (rebuilt school): flat roofs straight from the LiDAR
        bx0, by0, bx1, by1 = map(float, IDS[6:].split(","))
        sub = H.copy(); k = np.ones((5, 5), np.float32) / 25
        mu = cv2.filter2D(sub, -1, k); sd = np.sqrt(np.maximum(cv2.filter2D(sub * sub, -1, k) - mu * mu, 0))
        roofm = ((sub > 2.5) & (sd < 0.45)).astype(np.uint8)
        roofm = cv2.morphologyEx(roofm, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)); roofm = cv2.morphologyEx(roofm, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        cs_, _ = cv2.findContours(roofm, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        foots = []
        for cc in cs_:
            if cv2.contourArea(cc) * c * c < 250: continue
            p_ = Polygon([(X0 + q[0][0] * c + c / 2, Y0 + q[0][1] * c + c / 2) for q in cc]).buffer(0.6).buffer(-0.6)
            if p_.intersects(box(bx0, by0, bx1, by1)): foots.append(p_.intersection(box(bx0, by0, bx1, by1)))
        foots = [f for f in foots if not f.is_empty]
    else:
        foots = [Polygon(b["ring"]).buffer(0) for b in A["buildings"] if b["id"] in ids]
    foot = unary_union(foots)
    # main axis from the minimum rotated rectangle of the biggest footprint
    big = max(foots, key=lambda p: p.area); mr = list(big.minimum_rotated_rectangle.exterior.coords)
    e = max(((mr[i], mr[i + 1]) for i in range(4)), key=lambda s: math.dist(*s)); ang = math.degrees(math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0]))
    ny, nx = H.shape
    mask = np.zeros_like(H, np.uint8)
    pts = [[int((x - X0) / c), int((y - Y0) / c)] for x, y in foot.buffer(0.5).exterior.coords] if foot.geom_type == "Polygon" else None
    for p in (foot.geoms if hasattr(foot, "geoms") else [foot]):
        cv2.fillPoly(mask, [np.array([[int((x - X0) / c), int((y - Y0) / c)] for x, y in p.buffer(0.5).exterior.coords], np.int32)], 1)
    h = cv2.medianBlur(np.where(mask > 0, H, 0).astype(np.float32), 5)
    vals = h[(mask > 0) & (h > 2.0)]
    if not len(vals): print("no LiDAR inside"); return
    # roof levels: peaks of the roof-height histogram (0.5 m bins, merged within 1.2 m); every level's area becomes
    # blocks; slivers narrower than ~3.5 m (wall tops, parapets, slopes) are dropped into their neighbours
    h = cv2.medianBlur(h, 5)
    vals = h[(mask > 0) & (h > 2.0)]
    hist, edges = np.histogram(vals, bins=np.arange(2.0, vals.max() + 1.0, 0.5))
    peaks = [edges[i] + 0.25 for i in range(len(hist)) if hist[i] > 0.015 * len(vals) and hist[i] >= hist[max(i - 1, 0)] and hist[i] >= hist[min(i + 1, len(hist) - 1)]]
    lv = []
    for p in sorted(peaks):
        if lv and p - lv[-1] < 1.2: continue
        lv.append(p)
    cuts = [(a + b) / 2 for a, b in zip(lv, lv[1:])]
    lab = np.digitize(h, cuts); lab[(mask == 0) | (h <= 2.0)] = -1
    # sliver clean-up: majority filter of the labels
    for _ in range(2):
        best = lab.copy(); score = np.full(lab.shape, -1.0, np.float32)
        for k in range(len(lv)):
            cnt = cv2.boxFilter((lab == k).astype(np.float32), -1, (7, 7), normalize=False)
            upd = (cnt > score) & (lab >= 0); best[upd] = k; score[upd] = cnt[upd]
        lab = best
    blocks = []
    for k, L in enumerate(lv):
        m = (lab == k).astype(np.uint8)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        cs, hier = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        tw = lambda cc: [(X0 + p[0][0] * c + c / 2, Y0 + p[0][1] * c + c / 2) for p in cc]
        for i, cc in enumerate(cs):
            if hier[0][i][3] != -1 or cv2.contourArea(cc) * c * c < 30: continue
            holes = [cs[j_] for j_ in range(len(cs)) if hier[0][j_][3] == i and cv2.contourArea(cs[j_]) * c * c > 40]
            poly = Polygon(tw(cc), [tw(hh) for hh in holes]).buffer(0)
            if poly.is_empty: continue
            pr = affinity.rotate(poly, -ang, origin=big.centroid).simplify(0.8)
            prs = list(pr.geoms) if hasattr(pr, "geoms") else [pr]
            sq = lambda r_: [(round(x * 2) / 2, round(y * 2) / 2) for x, y in r_.coords]
            q = unary_union([Polygon(sq(g_.exterior), [sq(i_) for i_ in g_.interiors]).buffer(0) for g_ in prs if g_.geom_type == "Polygon" and len(g_.exterior.coords) > 3])
            q = affinity.rotate(q.simplify(0.6), ang, origin=big.centroid)
            if not IDS.startswith("lidar:"): q = q.intersection(foot.buffer(0.3))
            sel = (lab == k) & (m > 0)
            v = h[sel] if sel.any() else np.array([L])
            for g in (q.geoms if hasattr(q, "geoms") else [q]):
                if g.geom_type != "Polygon" or g.area < 30: continue
                b = {"name": "part %d" % len(blocks), "poly": [[round(x, 1), round(y, 1)] for x, y in list(g.exterior.coords)[:-1]], "h": round(float(np.percentile(v, 60)), 1), "area": round(g.area)}
                if list(g.interiors): b["holes"] = [[[round(x, 1), round(y, 1)] for x, y in list(r_.coords)[:-1]] for r_ in g.interiors]
                blocks.append(b)
    json.dump({"levels": [round(x, 1) for x in lv], "axis_deg": round(ang, 1), "blocks": blocks}, open(OUT, "w"), indent=1)
    print("levels", [round(x, 1) for x in lv], "blocks", len(blocks), "axis", round(ang, 1))
    if PREV:
        img = np.zeros((ny, nx, 3), np.uint8); cols = [(80, 80, 230), (80, 200, 80), (230, 120, 60), (200, 200, 60), (200, 60, 200), (60, 200, 200), (240, 240, 240)]
        for bi, b in enumerate(blocks):
            k = bi
            cv2.fillPoly(img, [np.array([[int((x - X0) / c), int((y - Y0) / c)] for x, y in b["poly"]], np.int32)], cols[k % len(cols)])
        img = cv2.resize(np.ascontiguousarray(img[::-1]), (nx * 2, ny * 2), interpolation=cv2.INTER_NEAREST)
        for bi, b in enumerate(blocks):
            cx_, cy_ = np.mean([p[0] for p in b["poly"]]), np.mean([p[1] for p in b["poly"]])
            cv2.putText(img, "%d:%.0f" % (bi, b["h"]), (int((cx_ - X0) / c) * 2 - 10, (ny - int((cy_ - Y0) / c)) * 2), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
        cv2.imwrite(PREV, img)


if __name__ == "__main__":
    main()
