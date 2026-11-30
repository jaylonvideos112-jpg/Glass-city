"""Area JSON for the photoreal build straight from the OpenStreetMap API (no local OSM / county extracts needed).

Same format as extract_area.py (plan metres, x east, y north): buildings (ring, tags, LiDAR "h"), roads, areas, lines,
points. Building heights come from a lidar_hag.py grid (90th percentile of the height above ground inside the
footprint) when one is given. No Lucas County assessor data, so houses get OSM tags only; use it for campuses,
stadiums and other landmark areas when the work folder's big extracts are missing.

Polite: one API call per area (the API allows up to 0.25 square degrees and 50,000 nodes), UA GlassCityBuilder.
usage: python3 tools/photoreal/osm_area.py X0 Y0 X1 Y1 OUT.json [HAG_DIR]"""
import sys, json, math, time, urllib.request
import xml.etree.ElementTree as ET

X0, Y0, X1, Y1 = map(float, sys.argv[1:5]); OUT = sys.argv[5]; HAG = sys.argv[6] if len(sys.argv) > 6 else None
LAT0, LON0, R = 41.6528, -83.5379, 6378137.0
COSLAT = math.cos(math.radians(LAT0))
UA = "GlassCityBuilder/0.3 (game reference research)"


def P(lat, lon): return ((lon - LON0) * math.pi / 180 * R * COSLAT, (lat - LAT0) * math.pi / 180 * R)
def LL(x, y): return LAT0 + y / R * 180 / math.pi, LON0 + x / (R * COSLAT) * 180 / math.pi


M = 60.0
s, w = LL(X0 - M, Y0 - M); n, e = LL(X1 + M, Y1 + M)
url = "https://api.openstreetmap.org/api/0.6/map?bbox=%.6f,%.6f,%.6f,%.6f" % (w, s, e, n)
req = urllib.request.Request(url, headers={"User-Agent": UA})
root = ET.fromstring(urllib.request.urlopen(req, timeout=180).read()); time.sleep(1)

nodes, ways = {}, {}
pts = []
for nd in root.iter("node"):
    lat, lon = float(nd.get("lat")), float(nd.get("lon")); nodes[nd.get("id")] = P(lat, lon)
    tg = {t.get("k"): t.get("v") for t in nd.iter("tag")}
    if tg and any(k in tg for k in ("natural", "highway", "amenity", "emergency", "leisure", "man_made", "power")):
        x, y = nodes[nd.get("id")]; pts.append({"id": "n" + nd.get("id"), "p": [round(x, 2), round(y, 2)], "tags": tg})
for wy in root.iter("way"):
    ref = [nodes[r.get("ref")] for r in wy.iter("nd") if r.get("ref") in nodes]
    ways[wy.get("id")] = (ref, {t.get("k"): t.get("v") for t in wy.iter("tag")})

out = {"bbox": [X0, Y0, X1, Y1], "buildings": [], "roads": [], "areas": [], "lines": [], "points": pts, "_source": "OSM API " + time.strftime("%Y-%m-%d")}
rd = lambda q: [[round(x, 2), round(y, 2)] for x, y in q]


def closed(q): return len(q) >= 4 and q[0] == q[-1]


AREA_KEYS = ("landuse", "leisure", "amenity", "parking", "natural", "area:highway", "place")
for wid, (q, tg) in ways.items():
    if not q: continue
    if tg.get("building"):
        if closed(q): out["buildings"].append({"id": "w" + wid, "ring": rd(q), "tags": tg})
    elif tg.get("highway") and not (closed(q) and tg.get("area") == "yes"):
        out["roads"].append({"id": "w" + wid, "pts": rd(q), "tags": tg})
    elif closed(q) and any(k in tg for k in AREA_KEYS):
        out["areas"].append({"id": "w" + wid, "ring": rd(q), "tags": tg})
    elif tg.get("barrier") or tg.get("railway") or tg.get("waterway"):
        out["lines"].append({"id": "w" + wid, "pts": rd(q), "tags": tg})
# multipolygon buildings / areas: the outer rings, each as its own entry
for rel in root.iter("relation"):
    tg = {t.get("k"): t.get("v") for t in rel.iter("tag")}
    if tg.get("type") != "multipolygon": continue
    outers = [m.get("ref") for m in rel.iter("member") if m.get("type") == "way" and m.get("role") == "outer" and m.get("ref") in ways]
    for k, wid in enumerate(outers):
        q = ways[wid][0]
        if not closed(q): continue
        ent = {"id": "r%s_%d" % (rel.get("id"), k), "ring": rd(q), "tags": tg}
        (out["buildings"] if tg.get("building") else out["areas"]).append(ent)

if HAG:
    import numpy as np
    from shapely.geometry import Polygon
    from shapely import vectorized
    D = np.load(HAG.rstrip("/") + "/hag.npz"); H = D["hag"]; hx0 = float(D["x0"]); hy0 = float(D["y0"]); c = float(D["cell"])
    for b in out["buildings"]:
        pg = Polygon(b["ring"]).buffer(-0.6)
        if pg.is_empty: continue
        bx0, by0, bx1, by1 = pg.bounds
        i0, i1 = max(0, int((by0 - hy0) / c)), min(H.shape[0], int((by1 - hy0) / c) + 1)
        j0, j1 = max(0, int((bx0 - hx0) / c)), min(H.shape[1], int((bx1 - hx0) / c) + 1)
        if i1 <= i0 or j1 <= j0: continue
        ys, xs = np.mgrid[i0:i1, j0:j1]
        inside = vectorized.contains(pg, hx0 + (xs + 0.5) * c, hy0 + (ys + 0.5) * c)
        v = H[i0:i1, j0:j1][inside]
        if v.size >= 4: b["lidar"] = {"h": round(float(np.percentile(v, 90)), 2), "n": int(v.size)}
json.dump(out, open(OUT, "w"))
print("buildings", len(out["buildings"]), "with LiDAR", sum("lidar" in b for b in out["buildings"]), "roads", len(out["roads"]),
      "areas", len(out["areas"]), "lines", len(out["lines"]), "points", len(out["points"]))
