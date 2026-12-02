"""Sidewalks as they really are: measure each street side in the Ohio aerial and tag the road in area.json.

Owner (2026-12-02): "make everything photo real ... I want this to look like real life". The builder used to give every
residential street a tree lawn and a walk on both sides; many suburban and township streets have none, or one side only.

usage: python3 tools/photoreal/walks.py CELL_DIR [AERIAL.jpg]
  CELL_DIR holds area.json (from row_cell.py); the aerial (0.25 m/px, pixel (0,0) = plan (X0-30, Y1+30)) is fetched with
  aerial_ref.py when not given and deleted after. Writes into each street's tags:
    gc_walk_l / gc_walk_r   = distance from the curb (real street edge) to the walk centre (m), 0 = no walk on that side
    gc_walk_lw / gc_walk_rw = walk width (m)        gc_street_shift / gc_street_hw = where the real street lies
  (left = the left of the way's drawing direction; shift + = left of the OSM line). Streets with an OSM sidewalk=* tag keep it (the builder reads both).

Method: along each street every 2 m, sample the aerial across it (+-20 m) as "concrete-ness" (value - 1.2 x saturation).
First find the real street (the band 6-14 m wide with the sharpest edges in the median profile; OSM lines are often off by
a few metres), then from its curb outward a 0.75-2 m band brighter than 1 m inside and outside it on at least 40% of the
stations (driveways, shadows and parked cars break it up) is a walk. Leaf-off imagery is fine: concrete stays pale.
"""
import sys, os, json, math, subprocess
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
CD = sys.argv[1]
A = json.load(open(os.path.join(CD, "area.json")))
X0, Y0, X1, Y1 = A["bbox"]
M = 30.0
_ARGS = [a for a in sys.argv[2:] if not a.startswith("--")]
AP = _ARGS[0] if _ARGS else os.path.join(CD, "walks_ov.jpg")
fetched = False
if not os.path.exists(AP):
    subprocess.run(["python3", os.path.join(HERE, "aerial_ref.py"), str(X0 - M), str(Y0 - M), str(X1 + M), str(Y1 + M), AP, "0.25", "50"],
                   check=True, stdout=subprocess.DEVNULL)
    fetched = True
IMG = cv2.imread(AP); H_, W_ = IMG.shape[:2]
HSV = cv2.cvtColor(IMG, cv2.COLOR_BGR2HSV)
sx, sy = W_ / (X1 - X0 + 2 * M), H_ / (Y1 - Y0 + 2 * M)


def px(x, y): return (x - (X0 - M)) * sx, ((Y1 + M) - y) * sy


def sample(xs, ys):
    u, v = px(xs, ys)
    u = np.clip(u.astype(int), 0, W_ - 1); v = np.clip(v.astype(int), 0, H_ - 1)
    return HSV[v, u]


OFF = np.arange(-20.0, 20.01, 0.25)                      # across the street, + = left of the drawing direction
I0 = len(OFF) // 2
STREETS = ("residential", "unclassified", "tertiary", "secondary", "primary", "living_street")
WDEF = {"primary": 16, "secondary": 14, "tertiary": 12}


def mean_cols(Mx, o0, o1):
    j0, j1 = int(round((o0 + 20) / 0.25)), int(round((o1 + 20) / 0.25))
    j0, j1 = max(0, min(j0, j1)), min(len(OFF), max(j0, j1))
    return Mx[..., j0:j1].mean(-1) if j1 > j0 else Mx[..., 0] * np.nan


nl = nr = nn = 0
for r in A["roads"]:
    t = r["tags"]
    if t.get("highway") not in STREETS or len(r["pts"]) < 2: continue
    P = np.array(r["pts"], float)
    seg = np.diff(P, axis=0); L = np.hypot(*seg.T); tot = L.sum()
    if tot < 30: continue
    s_ = np.arange(10, tot - 10, 2.0)                    # stations every 2 m, 10 m clear of the ends (corners, ramps)
    if len(s_) < 6: continue
    cum = np.concatenate([[0], np.cumsum(L)])
    k = np.clip(np.searchsorted(cum, s_) - 1, 0, len(L) - 1)
    f = (s_ - cum[k]) / np.maximum(L[k], 1e-6)
    pts = P[k] + seg[k] * f[:, None]
    d = seg[k] / np.maximum(L[k], 1e-6)[:, None]; n = np.stack([-d[:, 1], d[:, 0]], 1)
    inside = (pts[:, 0] > X0 - M + 22) & (pts[:, 0] < X1 + M - 22) & (pts[:, 1] > Y0 - M + 22) & (pts[:, 1] < Y1 + M - 22)
    if inside.sum() < 6: continue
    pts, n = pts[inside], n[inside]
    hs = sample(pts[:, 0:1] + n[:, 0:1] * OFF[None], pts[:, 1:2] + n[:, 1:2] * OFF[None]).astype(np.float32)
    SC = hs[..., 2] - 1.2 * hs[..., 1]                   # concrete: bright and grey
    mp = np.median(SC, axis=0)
    # 1. where the street really is (OSM centrelines are often a few metres off): the band with the sharpest edges
    best = (-1, 0, 4)
    for c in np.arange(-7, 7.01, 0.25):
        for hw in np.arange(3.0, 7.01, 0.25):
            inn = mean_cols(mp, c - hw + 0.5, c + hw - 0.5)
            con = abs(inn - mean_cols(mp, c + hw + 0.25, c + hw + 1.75)) + abs(inn - mean_cols(mp, c - hw - 1.75, c - hw - 0.25))
            if con > best[0]: best = (con, c, hw)
    _, c, hw = best
    res = {}
    for side, sg in (("l", 1), ("r", -1)):
        top = (0.0, 0.0, 0.0)
        for o in np.arange(0.5, 9.01, 0.25):             # from the curb outward
            for bw in (0.75, 1.0, 1.25, 1.5, 1.75, 2.0):
                a0 = c + sg * (hw + o); a1 = c + sg * (hw + o + bw)
                band = mean_cols(SC, a0, a1)
                inn = mean_cols(SC, a0 - sg * 1.0, a0); out = mean_cols(SC, a1, a1 + sg * 1.0)
                hit = (band - np.maximum(inn, out)) > 7
                fr = float(np.nanmean(hit))
                if fr > top[0] + 0.02: top = (fr, o + bw / 2, bw)
        res[side] = (round(top[1], 2), round(top[2], 2)) if top[0] >= 0.4 else (0.0, 0.0)
    t["gc_walk_l"], t["gc_walk_lw"] = res["l"]; t["gc_walk_r"], t["gc_walk_rw"] = res["r"]
    t["gc_street_shift"], t["gc_street_hw"] = round(float(c), 2), round(float(hw), 2)
    nl += res["l"][0] > 0; nr += res["r"][0] > 0; nn += res["l"][0] == 0 and res["r"][0] == 0
json.dump(A, open(os.path.join(CD, "area.json"), "w"), separators=(",", ":"))
print("walks: streets with a left walk %d, right walk %d, none %d" % (nl, nr, nn))
if fetched and "--keep" not in sys.argv:
    for f_ in (AP, AP[:-4] + "_grid.jpg"):
        if os.path.exists(f_): os.remove(f_)
