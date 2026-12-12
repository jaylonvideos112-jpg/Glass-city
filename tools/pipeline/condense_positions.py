"""Move the game's placed things onto the condensed photoreal map (2026-12-12, owner: "I want photoreal Toledo map").
The source_data lists below were made on the 1:1 real map. Anything inside the main box stays; anything inside a moved
town's real place (map_layout.json "source") moves by that town's offset (dx, dy and the height step dz from
WORK/map/offsets.json); anything on land that the condensed map dropped (now countryside ring or lake) is removed.
Each file gets "_layout": "condensed" so a second run changes nothing.
usage: python3 tools/pipeline/condense_positions.py [WORK]"""
import json, os, sys
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
WORK = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/gcwork"
FILES = ["workplaces", "homes", "atms", "activities", "dealers", "stations", "weapons"]
L = json.load(open(os.path.join(REPO, "source_data", "map_layout.json")))
OFFS = json.load(open(os.path.join(WORK, "map", "offsets.json")))
def gr(b): return (b[0], -b[3], b[2], -b[1])          # plan box -> game x/z box
MAIN = gr(L["main"])
SATS = [(gr(s["source"]), OFFS.get(s["name"], s["offset"] + [0.0])) for s in L["satellites"]]
inr = lambda r, x, z: r[0] <= x <= r[2] and r[1] <= z <= r[3]

def where(x, z):
    """(dx, dy_height, dz) to add, or None if the land was dropped"""
    if inr(MAIN, x, z): return (0.0, 0.0, 0.0)
    for r, o in SATS:
        if inr(r, x, z): return (o[0], o[2], -o[1])
    return None

def pos_of(o):
    if isinstance(o.get("x"), (int, float)) and isinstance(o.get("z"), (int, float)): return ("xz", o["x"], o["z"])
    for k in ("pos", "position", "p", "at"):
        v = o.get(k)
        if isinstance(v, list) and len(v) in (2, 3) and all(isinstance(t, (int, float)) for t in v): return (k, v[0], v[-1])
    return None

stats = {}
def fix(o, f):
    """returns False if o itself must be dropped"""
    if isinstance(o, dict):
        p = pos_of(o)
        if p:
            d = where(p[1], p[2])
            if d is None: stats[f][1] += 1; return False
            if d != (0.0, 0.0, 0.0):
                stats[f][0] += 1
                if p[0] == "xz":
                    o["x"] += d[0]; o["z"] += d[2]
                    if isinstance(o.get("y"), (int, float)): o["y"] += d[1]
                else:
                    v = o[p[0]]; v[0] += d[0]; v[-1] += d[2]
                    if len(v) == 3: v[1] += d[1]
        for k, v in list(o.items()):
            if isinstance(v, (dict, list)):
                if not fix(v, f) and isinstance(v, dict): del o[k]
        return True
    if isinstance(o, list):
        keep = [e for e in o if fix(e, f) or not isinstance(e, dict)]
        o[:] = keep
    return True

for name in FILES:
    path = os.path.join(REPO, "source_data", name + ".json")
    d = json.load(open(path))
    if isinstance(d, dict) and d.get("_layout") == "condensed": print(name, "already condensed"); continue
    stats[path] = [0, 0]
    fix(d, path)
    if isinstance(d, dict): d["_layout"] = "condensed"
    json.dump(d, open(path, "w"), indent=1, ensure_ascii=False)
    print(f"{name:12s} moved {stats[path][0]:4d}  removed {stats[path][1]:4d}")
