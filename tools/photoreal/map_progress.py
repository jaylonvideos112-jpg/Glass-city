"""Progress map of the condensed photoreal map (owner, 2026-12-04: "Show row map and all areas done are blue"): the kept
land and its empty ring (layout.py), the 1:1 main map and the moved town cores in their final places, and every built
cell piece from cells_status.json in blue (satellite pieces drawn where they end up, not where they are in reality).
usage: python3 tools/photoreal/map_progress.py OUT.png"""
import json, os, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MP, Rectangle
from shapely.geometry import box
from shapely.affinity import translate
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "layout.py")).read())
ROWS = json.load(open(os.path.join(HERE, "map_rows.json")))
SP = os.path.join(HERE, "cells_status.json")
ST = json.load(open(SP)) if os.path.exists(SP) else {}
k = 1000.0
fig, ax = plt.subplots(figsize=(10, 10), dpi=110); ax.set_facecolor("#cfdde6")
for g in getattr(LAND, "geoms", [LAND]):
    ax.add_patch(MP([(x / k, y / k) for x, y in g.exterior.coords], fc="#ddd3b2", ec="#7d7559", lw=1.2, zorder=1))
for g in [MAIN] + [s["dst"] for s in SATS]:
    x0, y0, x1, y1 = g.bounds; ax.add_patch(Rectangle((x0 / k, y0 / k), (x1 - x0) / k, (y1 - y0) / k, fc="#f3efe4", ec="#8a8578", lw=0.8, zorder=2))
nb = 0; nr = 0
for t, v in ST.items():
    if not v.get("ok"): continue
    if v.get("piece") == "ring":       # ring cells: their 1 km square of the empty ring, in green
        g = box(v["x0"], v["y0"], v["x0"] + k, v["y0"] + k).intersection(RING)
        for q in getattr(g, "geoms", [g]):
            if q.area > 1: ax.add_patch(MP([(x / k, y / k) for x, y in q.exterior.coords], fc="#5f9a45", alpha=0.75, ec="white", lw=0.3, zorder=3))
        nr += 1; continue
    y1 = ROWS["north"] - (v["row"] - 1) * ROWS["band"]; cell = box(v["col"] * k, y1 - ROWS["band"], v["col"] * k + k, y1)
    clip = cell.intersection(MAIN if v["piece"] == "main" else next(s["src"] for s in SATS if s["name"] == v["piece"]))
    g = translate(clip, *(next((s["offset"] for s in SATS if s["name"] == v["piece"]), (0, 0))[:2]))   # the current layout (status offsets can be stale)
    for q in getattr(g, "geoms", [g]):
        if q.area > 1: ax.add_patch(MP([(x / k, y / k) for x, y in q.exterior.coords], fc="#2f6fd0", alpha=0.8, ec="white", lw=0.4, zorder=3))
    nb += 1
total = sum(1 for _ in range(1))
for s in SATS:
    x0, y0, x1, y1 = s["dst"].bounds; ax.text(x0 / k, y1 / k + 0.15, s["parody"] if not s["parody"].startswith("[") else s["name"], fontsize=7, color="#6b4a1d", zorder=4)
ax.text(MAIN.bounds[0] / k, MAIN.bounds[3] / k + 0.15, "Glass City (1:1)", fontsize=8, color="#333", zorder=4)
ax.plot(0, 0, marker="*", color="#c8361d", ms=9, zorder=5)
x0, y0, x1, y1 = LAND.bounds
ax.set_xlim(x0 / k - 1, x1 / k + 1); ax.set_ylim(y0 / k - 1, y1 / k + 1); ax.set_aspect("equal"); ax.tick_params(labelsize=7)
ax.set_title("GLASS CITY condensed map: built photoreal, city and towns (blue) %d of %s pieces, countryside ring (green) %d" % (nb, sys.argv[2] if len(sys.argv) > 2 else "300", nr), loc="left", fontsize=10)
for sp in ax.spines.values(): sp.set_visible(False)
plt.tight_layout(); plt.savefig(sys.argv[1]); print(nb)
