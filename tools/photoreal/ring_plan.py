"""Plan and lay out the empty countryside ring round the condensed map (owner, 2026-12-04: "add some empty space like
how the GTA V map has empty space around edge of its city"; the plan the owner liked: crop fields, woods, dirt roads, a
few farms). The ring is land cut from its real place, so nothing real is copied: everything here is invented.

  roads      every main road cut at the map's OUTER edge (not the edges facing a countryside gap, which assemble.py
             joins) carries on straight out across the ring as a country road to about 150 m from the shore, keeping
             its kind and name; one unnamed country loop road runs round the ring about 700 m out from the city; the
             gap joins (assemble.py, WORK/map/joins.json) are included so the ring cells draw them as real roads
  water      the river channels that bend across the gaps (joins.json)
  fields     every 200 m square of open ring land: corn, soy, wheat, plowed, hay or fallow, rows on the road grid
  trees      woodlots (about a fifth of the squares away from the city) and windbreak tree lines along field edges
  items      farmsteads beside the country roads every 600-900 m (house, barn, silo, bins, sheds), a few abandoned
             barns, trailers and shacks, farm ponds, hay bales and tractors, one junkyard, one gravel pit, billboards
             along the highways, and a transmission line along the loop road
Everything is written 100 km east of its place (RSHIFT; no real data there), as ring cells WORK/ring/ring_I_J/area.json
(1 km cells) plus one countryside plan WORK/ring/ring_plan.json in the countryside.json format, and WORK/ring/index.json.
Deterministic. usage: python3 tools/photoreal/ring_plan.py [WORK]"""
import json, math, os, random, sys
import numpy as np
from shapely.geometry import box, Point, LineString, Polygon
from shapely.ops import unary_union
from shapely.affinity import translate
from shapely.prepared import prep

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = next((a for a in sys.argv[1:] if a.startswith("/")), "/home/claude/gcwork")
exec(open(os.path.join(HERE, "layout.py")).read())
ROWS = json.load(open(os.path.join(HERE, "map_rows.json")))
ST = {k: v for k, v in json.load(open(os.path.join(HERE, "cells_status.json"))).items() if v.get("ok") and v["piece"] != "ring"}
JN = json.load(open(os.path.join(WORK, "map", "joins.json")))
RSHIFT = 100000.0
RING = LAND.difference(CORE)
PARTS = [("main", MAIN, (0.0, 0.0))] + [(s["name"], s["dst"], tuple(s["offset"])) for s in SATS]
rng = random.Random(2026)
MAJ = {"motorway", "trunk", "primary", "secondary", "tertiary", "motorway_link", "trunk_link"}

# ---- country roads out from the outer edges
_A = {}
def area_of(r, c):
    if (r, c) not in _A: _A[(r, c)] = json.load(open(os.path.join(WORK, "rows", "r%02d_c%+03d" % (r, c), "area.json")))
    return _A[(r, c)]


roads = [dict(r) for r in JN["roads"]]          # the gap joins
outs, seen = [], set()
for name, dst, off in PARTS:
    src = MAIN if name == "main" else next(s["src"] for s in SATS if s["name"] == name)
    others = [g for n, g, o in PARTS if n != name]
    for t, v in ST.items():
        if v["piece"] != name: continue
        for r in area_of(v["row"], v["col"])["roads"]:
            hw = r["tags"].get("highway")
            if hw not in MAJ or len(r["pts"]) < 2: continue
            g = LineString(r["pts"]).intersection(src)
            for q in getattr(g, "geoms", [g]):
                if q.geom_type != "LineString" or q.is_empty or len(q.coords) < 2: continue
                cs = list(q.coords)
                for e, prv in ((cs[0], cs[1]), (cs[-1], cs[-2])):
                    P = Point(e[0] + off[0], e[1] + off[1])
                    if dst.exterior.distance(P) > 2 or min(o.distance(P) for o in others) < 1250: continue
                    k = (round(P.x / 5), round(P.y / 5))
                    if k in seen: continue
                    seen.add(k)
                    d = np.array([e[0] - prv[0], e[1] - prv[1]]); d /= (np.linalg.norm(d) or 1)
                    far = Point(P.x + d[0] * 6000, P.y + d[1] * 6000)
                    ln = LineString([(P.x, P.y), (far.x, far.y)]).intersection(LAND.buffer(-150))
                    ln = next((h for h in getattr(ln, "geoms", [ln]) if h.geom_type == "LineString" and h.distance(P) < 3), None)
                    if ln is None or ln.length < 60: continue
                    lane = ln.difference(CORE.buffer(-0.5))
                    for h in getattr(lane, "geoms", [lane]):
                        if h.geom_type == "LineString" and h.length > 30:
                            roads.append({"pts": [list(c) for c in h.coords], "tags": {"highway": hw, **({"name": r["tags"]["name"]} if r["tags"].get("name") else {}), **({"oneway": "yes"} if r["tags"].get("oneway") == "yes" else {})}})
                            outs.append((hw, h))
loop = CORE.buffer(700, join_style=1)
loop_lines = []
for g in getattr(loop, "geoms", [loop]):
    ln = g.exterior.intersection(LAND.buffer(-120))
    for h in getattr(ln, "geoms", [ln]):
        if h.geom_type == "LineString" and h.length > 100:
            roads.append({"pts": [list(c) for c in h.simplify(2).coords], "tags": {"highway": "unclassified"}}); loop_lines.append(h)
print("country roads out from the edges", len(outs), "loop pieces", len(loop_lines), "gap joins", len(JN["roads"]))
WATER = unary_union([Polygon(w).buffer(0) for w in JN["water"]] or [Polygon()])
RL = [LineString(r["pts"]) for r in roads]
RB = unary_union([l.buffer({"motorway": 14, "trunk": 12}.get(r["tags"]["highway"], 8)) for l, r in zip(RL, roads)])
OPEN = RING.difference(RB).difference(WATER.buffer(6))

# ---- items along the country roads
items = []
def add(k, x, y, r, **kw): items.append(dict(k=k, x=round(x, 1), y=round(y, 1), r=round(r, 3), s=rng.randrange(10 ** 9), **kw))
used = []
def free(x, y, rad):
    p = Point(x, y)
    return OPEN.buffer(-rad).contains(p) and all(p.distance(q) > rad + r_ for q, r_ in used)
country = [(h, 0) for h in loop_lines] + [(h, 1) for hw, h in outs if hw not in ("motorway", "motorway_link")]
for h, kind in country:
    d = rng.uniform(150, 500)
    while d < h.length - 100:
        p = h.interpolate(d); a = h.interpolate(min(h.length, d + 5)); ang = math.atan2(a.y - p.y, a.x - p.x)
        side = rng.choice((-1, 1)); off = rng.uniform(55, 80)
        x, y = p.x - math.sin(ang) * off * side, p.y + math.cos(ang) * off * side
        k = rng.choices(["farmstead", "abandoned_barn", "trailer", "shack", "stand"], [62, 14, 10, 6, 8])[0]
        rad = {"farmstead": 50, "abandoned_barn": 16, "trailer": 12, "shack": 6, "stand": 4}[k]
        if free(x, y, rad):
            face = math.atan2(p.y - y, p.x - x)
            extra = {"crop": rng.choice(["corn", "soy", "hay", "wheat"]), "barn": rng.choice(["red", "red", "white", "grey"])} if k == "farmstead" else {}
            add(k, x, y, face, rx=round(p.x, 1), ry=round(p.y, 1), **extra); used.append((Point(x, y), rad))
            if k == "farmstead" and rng.random() < 0.5:
                bx_, by_ = x + rng.uniform(-90, 90), y + rng.uniform(-90, 90)
                if free(bx_, by_, 10): add("bales", bx_, by_, rng.uniform(0, 3.14), n=rng.randint(4, 9), kind=rng.choice(["round", "square"])); used.append((Point(bx_, by_), 10))
        d += rng.uniform(600, 900)
for hw, h in outs:                                   # billboards along the highways out of town
    if hw in ("motorway", "trunk", "primary"):
        p = h.interpolate(min(h.length * 0.5, 400)); x, y = p.x + rng.uniform(-40, 40), p.y + rng.uniform(-40, 40)
        if free(x, y, 6): add("billboard", x, y, rng.uniform(-3.1, 3.1), ad=rng.randrange(1000)); used.append((Point(x, y), 6))
for k, rad, n in (("pond", 30, 14), ("tractor", 4, 8), ("junkyard", 40, 1), ("gravelpit", 90, 1), ("abandoned_barn", 16, 4)):
    tries = 0
    while n and tries < 4000:
        tries += 1; x0, y0, x1, y1 = OPEN.bounds; x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if not free(x, y, rad): continue
        kw = {"rad": round(rng.uniform(22, 40), 1)} if k == "pond" else {"col": rng.choice(["red", "green"])} if k == "tractor" else \
             {"w": round(rng.uniform(200, 260), 1), "d": round(rng.uniform(140, 180), 1)} if k == "gravelpit" else {}
        if k in ("junkyard", "abandoned_barn"):
            q = RB.boundary.interpolate(RB.boundary.project(Point(x, y))); kw = {"rx": round(q.x, 1), "ry": round(q.y, 1)}
        add(k, x, y, rng.uniform(-3.1, 3.1), **kw); used.append((Point(x, y), rad)); n -= 1

# ---- fields, woodlots, tree lines (200 m squares)
fields, trees = [], []
gx0, gy0, gx1, gy1 = [int(math.floor(v / 200)) for v in RING.bounds[:2]] + [int(math.ceil(v / 200)) for v in RING.bounds[2:]]
OP = prep(OPEN)
for cx in range(gx0, gx1):
    for cy in range(gy0, gy1):
        sq = box(cx * 200 + 3, cy * 200 + 3, cx * 200 + 197, cy * 200 + 197)
        if not OP.intersects(sq): continue
        dcore = CORE.distance(sq.centroid)
        if dcore > 250 and rng.random() < 0.2:                  # woodlot
            for _ in range(int(sq.intersection(OPEN).area / 260)):
                x, y = rng.uniform(cx * 200, cx * 200 + 200), rng.uniform(cy * 200, cy * 200 + 200)
                if OP.contains(Point(x, y)) and not any(Point(x, y).distance(q) < r_ + 4 for q, r_ in used): trees.append([round(x, 1), round(y, 1), round(rng.uniform(12, 24), 1)])
            continue
        fields.append([cx, cy, rng.choices(["corn", "soy", "wheat", "plowed", "hay", "fallow"], [30, 30, 12, 12, 10, 6])[0], 0.0 if rng.random() < 0.5 else 90.0])
        if rng.random() < 0.35:                                 # a windbreak along one edge
            e = rng.choice(["s", "w"]); n = 0
            for t in np.arange(8, 196, rng.uniform(7, 10)):
                x, y = (cx * 200 + t, cy * 200 + 1) if e == "s" else (cx * 200 + 1, cy * 200 + t)
                if OP.contains(Point(x, y)) and not any(Point(x, y).distance(q) < r_ + 4 for q, r_ in used): trees.append([round(x, 1), round(y, 1), round(rng.uniform(11, 19), 1)])
pw = []                                                  # a transmission line along the loop road, 70 m outside it
for h in loop_lines:
    run = []
    for d in np.arange(100, h.length - 100, 340):
        p = h.interpolate(d); a = h.interpolate(min(h.length, d + 5)); ang = math.atan2(a.y - p.y, a.x - p.x)
        x, y = p.x + math.sin(ang) * 70, p.y - math.cos(ang) * 70
        if OPEN.contains(Point(x, y)): run.append([round(x, 1), round(y, 1)])
        elif len(run) > 1: pw.append(run); run = []
    if len(run) > 1: pw.append(run)
print("items", len(items), "fields", len(fields), "trees", len(trees), "power line runs", len(pw))

# ---- write: everything 100 km east (RSHIFT); fields shift by 500 squares
os.makedirs(os.path.join(WORK, "ring"), exist_ok=True)
S = RSHIFT
plan = {"_about": "ring countryside (ring_plan.py), 100 km east of its place", "items": [dict(it, x=it["x"] + S, **({"rx": it["rx"] + S} if "rx" in it else {})) for it in items],
        "fields": [[f[0] + int(S / 200), f[1], f[2], f[3]] for f in fields], "powerlines": [[[x + S, y] for x, y in run] for run in pw],
        "trees": [[t[0] + S, t[1], t[2]] for t in trees]}
json.dump(plan, open(os.path.join(WORK, "ring", "ring_plan.json"), "w"))
cells = []
ix0, iy0, ix1, iy1 = [int(math.floor(v / 1000)) for v in RING.bounds[:2]] + [int(math.ceil(v / 1000)) for v in RING.bounds[2:]]
RINGP = prep(RING)
for i in range(ix0, ix1):
    for j in range(iy0, iy1):
        cell = box(i * 1000, j * 1000, i * 1000 + 1000, j * 1000 + 1000)
        if not RINGP.intersects(cell) or RING.intersection(cell).area < 2000: continue
        t = "ring_%d_%d" % (i, j); d = os.path.join(WORK, "ring", t); os.makedirs(d, exist_ok=True)
        rr = []
        for l, r in zip(RL, roads):
            if l.intersects(cell.buffer(30)): rr.append({"id": "r", "pts": [[x + S, y] for x, y in l.coords], "tags": r["tags"]})
        ww = [{"id": "w", "ring": [[x + S, y] for x, y in g.exterior.coords], "tags": {"natural": "water"}} for g in getattr(WATER, "geoms", [WATER]) if not g.is_empty and g.intersects(cell)]
        json.dump({"bbox": [i * 1000 + S, j * 1000, i * 1000 + 1000 + S, j * 1000 + 1000], "buildings": [], "roads": rr, "areas": ww, "lines": [], "points": [], "_source": "ring_plan"},
                  open(os.path.join(d, "area.json"), "w"))
        cells.append({"tag": t, "x0": i * 1000, "y0": j * 1000, "kept_m2": round(RING.intersection(cell).area)})
json.dump(cells, open(os.path.join(WORK, "ring", "index.json"), "w"), indent=0)
print("ring cells", len(cells))
