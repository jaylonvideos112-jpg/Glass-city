"""Row map of the row-by-row photoreal pass (owner, 2026-12-04: "Show row map and all areas done are blue"): the 30 rows x
49 one-km columns drawn over the island coastline (source_data/island.json), every cell in rows_status.json in blue.
usage: python3 tools/photoreal/row_map.py OUT.png"""
import json, math, sys
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon as MPoly
import os
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..") + "/"
D = json.load(open(R + "tools/photoreal/rows_status.json"))
M = json.load(open(R + "tools/photoreal/map_rows.json"))
N, B = M["north"], M["band"]
LAT0, LON0, RE = 41.6528, -83.5379, 6378137.0; CL = math.cos(math.radians(LAT0))
ll = lambda la, lo: ((lo - LON0) * math.pi / 180 * RE * CL / 1000, (la - LAT0) * math.pi / 180 * RE / 1000)
isl = json.load(open(R + "source_data/island.json"))
fig, ax = plt.subplots(figsize=(12, 9.2), dpi=110)
ax.set_facecolor("#dfe7ec")
ax.add_patch(MPoly([ll(a, b) for a, b in isl["ring"]], closed=True, fc="#efebe1", ec="#8a8578", lw=1.0, zorder=1))
for g in isl.get("islets", []):
    if len(g) > 2: ax.add_patch(MPoly([ll(a, b) for a, b in g], closed=True, fc="#efebe1", ec="#8a8578", lw=0.6, zorder=1))
done = {(v["row"], v["col"]) for v in D.values()}
for r in range(1, 31):
    y1 = (N - (r - 1) * B) / 1000; y0 = y1 - B / 1000
    for c in range(-26, 23):
        ok = (r, c) in done
        ax.add_patch(Rectangle((c, y0), 1, B / 1000, fc="#2f6fd0" if ok else "none", alpha=0.75 if ok else 1,
                               ec="#ffffff" if ok else "#b8b4aa", lw=0.4, zorder=2))
    ax.text(-26.6, (y0 + y1) / 2, str(r), ha="right", va="center", fontsize=7, color="#444")
nd = len({k for k in done if 1 <= k[0] <= 30}); last = max(r for r, c in done)
ax.add_patch(MPoly([ll(a, b) for a, b in isl["ring"]], closed=True, fc="none", ec="#3d3a33", lw=1.1, zorder=3))
ax.plot(0, 0, marker="*", color="#c8361d", ms=10, zorder=4); ax.text(0.4, 0.3, "downtown", fontsize=8, color="#c8361d", zorder=4)
ax.set_xlim(-28, 24); ax.set_ylim((N - 30 * B) / 1000 - 0.5, N / 1000 + 0.5); ax.set_aspect("equal")
ax.set_xticks(range(-26, 23, 4)); ax.tick_params(labelsize=7); ax.set_xlabel("column (km east of downtown)", fontsize=8)
ax.set_title("GLASS CITY photoreal pass: row map (blue = studied, %d of %d cells)" % (nd, 30 * 49), fontsize=11, loc="left")
for s in ax.spines.values(): s.set_visible(False)
plt.tight_layout(); plt.savefig(sys.argv[1]); print(nd, last)
