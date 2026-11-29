"""Extract everything the photoreal Blender build needs for one area into a single JSON (plan metres, x east,
y north, same origin as the game: tools/pipeline/build_city.py LAT0/LON0).

  buildings: footprint ring, OSM tags, LiDAR ground / eave / height / roof type (lidar/buildings.pkl)
  roads:     centreline + tags (highway, name, lanes, width, surface, sidewalk)
  areas:     landuse / leisure / amenity / parking polygons
  lines:     barriers (fences, walls), footways
  points:    trees, street lamps, hydrants, other tagged nodes
  Buildings follow the game's sources: Lucas County footprints (osm/county_osm.json, with the assessor record as c:*
  tags: address, year, storeys, wall material, garage...) replace OSM where the county traced them; demolished houses
  (lidar/vacant_keys.json) are dropped; each building carries its LiDAR wings (house_wings*.pkl: one rect per wing
  with eave, top and roof shape), its photo look (house_looks_keys.json + house_palette.json: real wall / trim paint,
  porch / dormer / shutter / roof labels) and, for non-houses, the photo wall colour (bld_looks_keys.json).

usage: python3 tools/photoreal/extract_area.py WORK X0 Y0 X1 Y1 OUT.json
  WORK = the work folder holding osm/city_all and lidar/ (outside the repo)."""
import sys, os, json, glob, math, pickle

WORK, X0, Y0, X1, Y1, OUT = sys.argv[1], *map(float, sys.argv[2:6]), sys.argv[6]
LAT0, LON0, R = 41.6528, -83.5379, 6378137.0
COSLAT = math.cos(math.radians(LAT0))


def P(lat, lon):
    return ((lon - LON0) * math.pi / 180 * R * COSLAT, (lat - LAT0) * math.pi / 180 * R)


M = 60.0      # margin, so features that cross the edge come whole


def inside(x, y, m=M):
    return X0 - m <= x <= X1 + m and Y0 - m <= y <= Y1 + m


L_ = lambda f: os.path.join(WORK, "lidar", f)
lid = pickle.load(open(L_("buildings.pkl"), "rb"))
lid.update(pickle.load(open(L_("county.pkl"), "rb")))
wings = pickle.load(open(L_("house_wings.pkl"), "rb"))
wings.update(pickle.load(open(L_("house_wings_county.pkl"), "rb")))
looks = json.load(open(L_("house_looks_keys.json"))); pal = json.load(open(L_("house_palette.json")))
blooks = json.load(open(L_("bld_looks_keys.json")))
parcels = json.load(open(L_("house_parcels.json"))); plooks = json.load(open(L_("house_looks.json")))
vacant = set(json.load(open(L_("vacant_keys.json"))))
drop = set(json.load(open(os.path.join(WORK, "osm", "county_drop.json"))))
attach = json.load(open(os.path.join(WORK, "osm", "county_attach.json")))
out = {"bbox": [X0, Y0, X1, Y1], "buildings": [], "roads": [], "areas": [], "lines": [], "points": []}
seen = set()


def add_building(key, pts, t):
    if key in vacant or key in drop: return
    t = dict(t)
    for a, v in attach.get(key, {}).items(): t.setdefault("c:" + a, str(v))
    b = {"id": key, "ring": pts, "tags": t}
    if lid.get(key): b["lidar"] = lid[key]
    if wings.get(key): b["wings"] = [{**w, "rect": [[round(x, 2), round(y, 2)] for x, y in w["rect"]]} for w in wings[key]]
    lk = looks.get(key)
    if lk:
        o = {k: v for k, v in lk.items() if k in ("p", "lab", "fw", "dx")}
        if lk.get("w", -1) >= 0: o["wall"] = pal["wall"][lk["w"]]
        if lk.get("t", -1) >= 0: o["trim"] = pal["trim"][lk["t"]]
        b["look"] = o
    pl = plooks.get((parcels.get(key) or [None])[0])
    if pl and pl.get("q", 0) >= 0.45 and "roof" in pl:          # roof colour measured off the county photo
        b.setdefault("look", {})["roof"] = "#%02x%02x%02x" % tuple(int(v) for v in pl["roof"])
    if blooks.get(key): b["blook"] = blooks[key]
    out["buildings"].append(b)


for e in json.load(open(os.path.join(WORK, "osm", "county_osm.json")))["elements"]:
    pts = [P(g["lat"], g["lon"]) for g in e.get("geometry", []) if g]
    if not pts or not any(inside(x, y) for x, y in pts): continue
    key = "w%d" % e["id"]; seen.add(key)
    add_building(key, [[round(x, 2), round(y, 2)] for x, y in pts], e.get("tags", {}))
for f in sorted(glob.glob(os.path.join(WORK, "osm", "city_all", "*.json"))):
    for e in json.load(open(f))["elements"]:
        key = e["type"][0] + str(e["id"])
        if key in seen: continue
        t = e.get("tags", {})
        if e["type"] == "node":
            if not t: continue
            x, y = P(e["lat"], e["lon"])
            if not inside(x, y): continue
            seen.add(key)
            out["points"].append({"id": key, "p": [round(x, 2), round(y, 2)], "tags": t})
            continue
        if e["type"] != "way" or "geometry" not in e: continue
        pts = [P(g["lat"], g["lon"]) for g in e["geometry"] if g]
        if not pts or not any(inside(x, y) for x, y in pts): continue
        seen.add(key)
        pts = [[round(x, 2), round(y, 2)] for x, y in pts]
        closed = len(pts) > 3 and pts[0] == pts[-1]
        if "building" in t and closed:
            add_building(key, pts, t)
        elif "highway" in t and not closed:
            out["roads"].append({"id": key, "pts": pts, "tags": t})
        elif closed and any(k in t for k in ("landuse", "leisure", "amenity", "natural", "parking", "area:highway", "surface")):
            out["areas"].append({"id": key, "ring": pts, "tags": t})
        elif any(k in t for k in ("barrier", "highway", "footway", "railway", "power")):
            out["lines"].append({"id": key, "pts": pts, "tags": t})
json.dump(out, open(OUT, "w"))
print("buildings %d (lidar %d), roads %d, areas %d, lines %d, points %d -> %s" % (
    len(out["buildings"]), sum("lidar" in b for b in out["buildings"]), len(out["roads"]), len(out["areas"]),
    len(out["lines"]), len(out["points"]), OUT))
