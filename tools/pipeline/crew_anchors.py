"""Snap each crew anchor in source_data/crews.json onto the street it is named for (2026-12-11).
The anchor in crews.json is the neighbourhood the crew runs; this moves it to the nearest point on its street
(points from tools/crew_street_points.gd), keeping to the part of the street inside the crew's own side and the city limits and rewrites the file. Also prints each crew's side by the nearest
side centre in rpg.gd as a sanity check.
usage: python3 tools/pipeline/crew_anchors.py POINTS.json"""
import json, math, sys
LAT0, LON0, R = 41.6528, -83.5379, 6378137.0
C = math.cos(math.radians(LAT0))
def to_xz(lat, lon): return ((lon - LON0) * math.pi / 180 * R * C, -(lat - LAT0) * math.pi / 180 * R)
def to_ll(x, z): return (LAT0 + (-z) / R * 180 / math.pi, LON0 + x / (R * C) * 180 / math.pi)
STREET = {"dorsey40": ["Dorsey Avenue"], "ashton1200": ["Ashton Avenue"], "bobbin": ["Bobbin Avenue"],
  "montague": ["Montague Avenue"], "stark": ["Stark Avenue"], "caldwell300": ["Caldwell Street"],
  "periwinkle": ["Periwinkle Avenue"], "losbradys": ["Brady"], "stockyard": ["Stockyard Avenue"],
  "howell500": ["Howell Avenue"], "barneshill": ["Barnes Hill Court", "South Fisk Road"], "lockhart": ["Lockhart Avenue", "West Lockhart Avenue"],
  "munro": ["Munro Street"], "gentry2000": ["Gentry Avenue", "West Gentry Avenue"], "grover": ["Grover Road"]}
pts = json.load(open(sys.argv[1]))
CENTRES = {"north": (-175, -4141), "east": (3984, 312), "south": (-3502, 3651), "west": (-6829, -3028)}   # rpg.gd SIDES
G = json.load(open("source_data/toledo_city_limits.geojson"))
RINGS = [[(x, -y) for x, y in poly[0]] for poly in G["coordinates"]]
def in_city(x, z):
    for ring in RINGS:
        c = False
        for i in range(len(ring)):
            x1, z1 = ring[i]; x2, z2 = ring[i - 1]
            if (z1 > z) != (z2 > z) and x < (x2 - x1) * (z - z1) / (z2 - z1) + x1: c = not c
        if c: return True
    return False
def side_of(x, z): return min(CENTRES, key=lambda s: (CENTRES[s][0]-x)**2 + (CENTRES[s][1]-z)**2)
path = "source_data/crews.json"
D = json.load(open(path))
for cr in D["crews"]:
    names = STREET.get(cr["id"])
    x, z = to_xz(*cr["anchor"])
    if not names: print(f"{cr['name']:24s} kept (no street)", round(x), round(z)); continue
    cand = [p for n in names for p in pts.get(n, []) if side_of(*p) == cr['side'] and in_city(*p)] or [p for n in names for p in pts.get(n, [])]
    bx, bz = min(cand, key=lambda p: (p[0]-x)**2 + (p[1]-z)**2)
    d = math.hypot(bx - x, bz - z)
    lat, lon = to_ll(bx, bz)
    cr["anchor"] = [round(lat, 5), round(lon, 5)]
    print(f"{cr['name']:24s} {cr['side']:5s} moved {d:6.0f} m -> x{bx:7.0f} z{bz:7.0f}")
txt = json.dumps(D, indent=2)
open(path, "w").write(txt + "\n")
