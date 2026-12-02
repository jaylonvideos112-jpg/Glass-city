"""Plan the countryside dressing for the bare land (owner, 2026-12-02: "go over all the pink area, give some areas farms,
some ponds, some abandoned barns, some landfills ... I still want it to be bare but I want some more stuff so it doesn't
look empty"; picked also: junkyards, old trailers and shacks, grain elevators, wind turbines and power lines, hay bales
and tractors, tree lines and woodlots, gravel pits, billboards and roadside stands; "Don't have any of it in Toledo city
limits").

"Bare" land = a 200 m game chunk with no buildings and no roads (only lot / lawn / field / woods / sand / water layers),
read from the built city on the `city-data` branch. Everything is kept outside the Toledo city limits
(source_data/toledo_city_limits.geojson, OSM relation 182514) and on dry land (data/terrain.bin).

Writes tools/photoreal/landmarks/countryside.json (plan metres), built in Blender by tools/photoreal/countryside.py:
  fields     [[cx, cy, crop, angle]]  crop pattern for each bare farm chunk (corn, soy, wheat, plowed, hay, fallow)
  items      [{"k": kind, "x", "y", "r" (facing, radians), "s" (seed), ...}]  farmsteads, abandoned barns, trailers,
             shacks, junkyards, grain elevators, landfills, gravel pits, ponds, woodlots, hay bales, tractors,
             billboards, roadside stands, old gas stations, wind turbines
  powerlines [[[x, y], ...]]  runs of transmission towers (wires strung between consecutive towers)
  trees      [[x, y, h]]  windbreak tree lines and woodlot trees
Deterministic (fixed seed). usage: python3 tools/photoreal/countryside_plan.py [SCAN_CACHE.json]
(the scan of all 52,000 chunks takes about 2 minutes and is cached in the given file)."""
import sys, os, json, math, random, struct, zlib, subprocess, threading
import numpy as np
from shapely.geometry import shape, Point, LineString, box
from shapely.strtree import STRtree
from shapely.prepared import prep

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CACHE = sys.argv[1] if len(sys.argv) > 1 else "/tmp/countryside_scan.json"
OUT = os.path.join(REPO, "tools", "photoreal", "landmarks", "countryside.json")
GROUND = {"lot", "lawn", "grass", "field0", "field1", "field2", "field3", "field4", "forest_floor", "sand", "water", "riverbed", "seawall"}
FARM = {"field0", "field1", "field2", "field3", "field4"}


# ---------------------------------------------------------------- Godot var_to_bytes reader (the chunk format)
def gparse(b, o):
    h = struct.unpack_from("<I", b, o)[0]; t = h & 0xffff; f64 = h & (1 << 16); o += 4
    if t == 0: return None, o
    if t == 1: return bool(struct.unpack_from("<I", b, o)[0]), o + 4
    if t == 2: return (struct.unpack_from("<q", b, o)[0], o + 8) if f64 else (struct.unpack_from("<i", b, o)[0], o + 4)
    if t == 3: return (struct.unpack_from("<d", b, o)[0], o + 8) if f64 else (struct.unpack_from("<f", b, o)[0], o + 4)
    if t in (4, 21, 22):
        n = struct.unpack_from("<I", b, o)[0]; o += 4; s = b[o:o + n].decode("utf8", "replace"); o += n + (-n) % 4; return s, o
    if t in (5, 6): return struct.unpack_from("<ff", b, o), o + 8
    if t in (9, 10): return struct.unpack_from("<fff", b, o), o + 12
    if t == 20: return struct.unpack_from("<ffff", b, o), o + 16
    if t in (27, 28):
        n = struct.unpack_from("<I", b, o)[0] & 0x7fffffff; o += 4
        if t == 27:
            d = {}
            for _ in range(n):
                k, o = gparse(b, o); v, o = gparse(b, o); d[k] = v
            return d, o
        a = []
        for _ in range(n):
            v, o = gparse(b, o); a.append(v)
        return a, o
    sz = {29: 1, 30: 4, 31: 8, 32: 4, 33: 8, 35: 8, 36: 12, 37: 16, 38: 16}
    if t in sz:
        n = struct.unpack_from("<I", b, o)[0]; o += 4; L = n * sz[t]; return None, o + L + (-L) % 4
    if t == 34:
        n = struct.unpack_from("<I", b, o)[0]; o += 4
        for _ in range(n):
            m = struct.unpack_from("<I", b, o)[0]; o += 4 + m + (-m) % 4
        return None, o
    raise ValueError("variant type %d" % t)


def scan():
    ls = subprocess.run(["git", "-C", REPO, "ls-tree", "--name-only", "origin/city-data:data/chunks"], capture_output=True, text=True).stdout.split()
    p = subprocess.Popen(["git", "-C", REPO, "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    def feed():
        for n in ls: p.stdin.write(("origin/city-data:data/chunks/%s\n" % n).encode())
        p.stdin.close()
    threading.Thread(target=feed, daemon=True).start()
    out = {}
    for n in ls:
        sz = int(p.stdout.readline().split()[2]); b = p.stdout.read(sz); p.stdout.read(1)
        if b[:4] == b"TCZ1": b = zlib.decompress(b[8:])
        d = gparse(b, 0)[0]
        ox, oz = d["ox"], d["oz"]
        out[n[:-4]] = [[l.get("mat") for l in d.get("layers", [])],
                       [[round(ox + r[2], 1), round(-(oz + r[3]), 1), round(ox + r[4], 1), round(-(oz + r[5]), 1), round(r[9], 1)]
                        for r in d.get("roads", []) if len(r) > 9]]
    return out


if os.path.exists(CACHE): S = json.load(open(CACHE))
else:
    S = scan(); json.dump(S, open(CACHE, "w"))
# terrain (16 m grid, game heights; water sits at -1.6)
tb = subprocess.run(["git", "-C", REPO, "show", "origin/city-data:data/terrain.bin"], capture_output=True).stdout
tx0, ty0, tc = struct.unpack("<fff", tb[4:16]); tw, th, _ = struct.unpack("<iiI", tb[16:28])
TER = np.frombuffer(zlib.decompress(tb[28:]), dtype="<u2").reshape(th, tw) / 100.0 - 20.0


def dry(x, y, r=0.0):
    for dx, dy in ((0, 0), (r, 0), (-r, 0), (0, r), (0, -r)) if r else ((0, 0),):
        i, j = int((x + dx - tx0) / tc), int((y + dy - ty0) / tc)
        if not (0 <= j < th and 0 <= i < tw) or TER[j, i] < -1.0: return False
    return True


LIM = shape(json.load(open(os.path.join(REPO, "source_data", "toledo_city_limits.geojson"))))
LIMP = prep(LIM.buffer(120))
CH = {}
for k, (mats, rs) in S.items():
    cx, cy = map(int, k.split("_")); CH[(cx, cy)] = (set(mats), rs)
BARE = {c for c, (m, rs) in CH.items() if not rs and m <= GROUND and m - {"water", "riverbed", "seawall"}}
BARE = {c for c in BARE if not LIMP.contains(Point(c[0] * 200 + 100, c[1] * 200 + 100))}
ROADM = {"asphalt", "sidewalk", "yellowline", "paint_line", "cable"}
OPEN = {c for c, (m, rs) in CH.items() if m <= GROUND | ROADM and m - {"water", "riverbed", "seawall"} and not LIMP.contains(Point(c[0] * 200 + 100, c[1] * 200 + 100))}
print("bare land chunks outside the city:", len(BARE), "open (bare or country road only):", len(OPEN))
seen = set(); ROADS = []
for c, (m, rs) in CH.items():
    for r in rs:
        key = tuple(r[:4])
        if key in seen or (r[0], r[1]) == (r[2], r[3]): continue
        seen.add(key); ROADS.append(r)
RL = [LineString([(r[0], r[1]), (r[2], r[3])]) for r in ROADS]
RT = STRtree(RL)
print("road segments:", len(ROADS))
rng = random.Random(20261202)


def chunk_of(x, y): return (math.floor(x / 200), math.floor(y / 200))


def in_bare(x, y, r):
    """the footprint sits on open land: bare chunks, or chunks holding only a country road (no buildings)"""
    for dx, dy in ((0, 0), (r, r), (r, -r), (-r, r), (-r, -r), (r, 0), (-r, 0), (0, r), (0, -r)):
        if chunk_of(x + dx, y + dy) not in OPEN: return False
    return True


def road_dist(x, y, r=60.0):
    p = Point(x, y); best = 1e9
    for i in RT.query(p.buffer(r)):
        best = min(best, RL[i].distance(p) - ROADS[i][4] / 2)
    return best


OCC = {}                                                  # occupancy grid (50 m cells): keeps items apart


def free(x, y, r):
    for gx in range(int((x - r) // 50), int((x + r) // 50) + 1):
        for gy in range(int((y - r) // 50), int((y + r) // 50) + 1):
            if (gx, gy) in OCC: return False
    return True


def take(x, y, r):
    for gx in range(int((x - r) // 50), int((x + r) // 50) + 1):
        for gy in range(int((y - r) // 50), int((y + r) // 50) + 1): OCC[(gx, gy)] = 1


def ok(x, y, r, road_clear=6.0):
    return in_bare(x, y, r) and not LIMP.contains(Point(x, y)) and dry(x, y, r) and free(x, y, r) and road_dist(x, y, r + 40) > r * 0.7 + road_clear


ITEMS = []; TREES = []; POWER = []


def add(k, x, y, rot, r, **kw):
    take(x, y, r); d = {"k": k, "x": round(x, 1), "y": round(y, 1), "r": round(rot, 3), "s": rng.randrange(1 << 30)}; d.update(kw); ITEMS.append(d)


# ---------------------------------------------------------------- big sites first: landfills, gravel pits, wind farms, elevators
def clearance():
    """chunks -> number of bare rings around them (how far inside open land they sit)"""
    cl = {}
    for c in BARE:
        k = 0
        while k < 4 and all((c[0] + dx, c[1] + dy) in BARE for dx in range(-k - 1, k + 2) for dy in range(-k - 1, k + 2)): k += 1
        cl[c] = k
    return cl


CL = clearance()
cands = sorted(BARE, key=lambda c: (c[0] * 7919 + c[1] * 104729) % 1000003)


def pick_sites(n, need, mind, kind, r, extra=None):
    got = []
    for c in cands:
        if len(got) >= n: break
        if CL[c] < need: continue
        x, y = c[0] * 200 + 100, c[1] * 200 + 100
        if any(math.hypot(x - a, y - b) < mind for a, b in got): continue
        if any(math.hypot(x - i["x"], y - i["y"]) < 1500 for i in ITEMS if i["k"] in ("landfill", "gravelpit", "windfarm")): continue
        if not ok(x, y, r, 30): continue
        got.append((x, y)); kw = extra(x, y) if extra else {}
        add(kind, x, y, rng.choice([0, math.pi / 2]) + rng.uniform(-0.05, 0.05), r, **kw)
    return got


pick_sites(3, 3, 9000, "landfill", 260, lambda x, y: {"w": rng.uniform(380, 480), "d": rng.uniform(300, 380), "h": rng.uniform(18, 30)})
pick_sites(4, 2, 7000, "gravelpit", 170, lambda x, y: {"w": rng.uniform(220, 300), "d": rng.uniform(160, 220)})
for x, y in pick_sites(3, 2, 10000, "windfarm", 120):              # site markers, dropped below; turbines placed round them
    n = 0
    for k in range(40):
        a = rng.uniform(0, 2 * math.pi); d = rng.uniform(0, 1400)
        tx_, ty_ = x + d * math.cos(a), y + d * math.sin(a)
        if ok(tx_, ty_, 60, 40) and all(math.hypot(tx_ - i["x"], ty_ - i["y"]) > 380 for i in ITEMS if i["k"] == "turbine"):
            add("turbine", tx_, ty_, rng.uniform(0, 6.28), 60, h=rng.uniform(78, 92)); n += 1
        if n >= 7: break
ITEMS[:] = [i for i in ITEMS if i["k"] != "windfarm"]

# ---------------------------------------------------------------- along the country roads: farmsteads and the rest
ROADSIDE = [("farmstead", 0.50, 48), ("abandoned_barn", 0.10, 20), ("trailer", 0.09, 18), ("shack", 0.06, 12),
            ("junkyard", 0.025, 75), ("gas_station", 0.015, 30), ("elevator", 0.012, 45), ("stand", 0.03, 10), ("none", 0.17, 0)]
LIMITS = {"junkyard": 8, "gas_station": 5, "elevator": 6}
cnt = {}
order = list(range(len(ROADS))); rng.shuffle(order)
for i in order:
    x1, y1, x2, y2, w = ROADS[i]
    L = math.hypot(x2 - x1, y2 - y1)
    if L < 15 or chunk_of((x1 + x2) / 2, (y1 + y2) / 2) not in OPEN: continue
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    nst = L / 520.0; nst = int(nst) + (1 if rng.random() < nst - int(nst) else 0)   # about one stop per 520 m of country road
    for _ in range(nst):
        side = rng.choice([1, -1]); d = rng.uniform(0, L)
        kind = rng.choices([k for k, _, _ in ROADSIDE], weights=[p for _, p, _ in ROADSIDE])[0]
        r = dict((k, rr) for k, _, rr in ROADSIDE)[kind]
        if kind == "none" or cnt.get(kind, 0) >= LIMITS.get(kind, 10 ** 9): continue
        off = w / 2 + 10 + r
        x, y = x1 + ux * d - uy * side * off, y1 + uy * d + ux * side * off
        face = math.atan2(-ux * side, uy * side)          # direction the front faces: toward the road
        if ok(x, y, r, 4):
            kw = {}
            if kind == "farmstead": kw = {"crop": rng.choice(["corn", "soy", "wheat", "hay"]), "barn": rng.choice(["red", "red", "white", "grey"])}
            add(kind, x, y, face, r, rx=round(x1 + ux * d, 1), ry=round(y1 + uy * d, 1), **kw); cnt[kind] = cnt.get(kind, 0) + 1
    # billboards on the bigger roads
    if w >= 9.0 and rng.random() < L / 5000.0:
        d = rng.uniform(0, L); side = rng.choice([1, -1]); off = w / 2 + 14
        x, y = x1 + ux * d - uy * side * off, y1 + uy * d + ux * side * off
        if ok(x, y, 8, 3): add("billboard", x, y, math.atan2(uy, ux) + rng.choice([0, math.pi]), 8, ad=rng.randrange(1000))
print("roadside:", cnt)

# ---------------------------------------------------------------- in the fields: crops, ponds, woodlots, bales, tractors, tree lines
FIELDS = []
for c in sorted(BARE):
    m = CH[c][0]
    if "forest_floor" in m: continue                     # woods stay woods
    if not (m & FARM) and rng.random() < 0.18: continue  # some open lots stay grass

    x, y = c[0] * 200 + 100, c[1] * 200 + 100
    if not dry(x, y): continue
    # rows follow the nearest road (the township grid)
    best = None
    for i in RT.query(Point(x, y).buffer(500)):
        dd = RL[i].distance(Point(x, y))
        if best is None or dd < best[0]: best = (dd, i)
    ang = 0.0
    if best:
        r = ROADS[best[1]]; ang = math.atan2(r[3] - r[1], r[2] - r[0]) % math.pi
    crop = rng.choices(["corn", "soy", "wheat", "plowed", "hay", "fallow"], weights=[30, 30, 12, 12, 10, 6])[0]
    FIELDS.append([c[0], c[1], crop, round(ang, 3)])
FC = {(f[0], f[1]): f for f in FIELDS}
for c in sorted(BARE):
    x0_, y0_ = c[0] * 200, c[1] * 200
    rnd = rng.random()
    if rnd < 0.055:                                          # farm pond
        x, y = x0_ + rng.uniform(40, 160), y0_ + rng.uniform(40, 160); r = rng.uniform(14, 38)
        if ok(x, y, r + 8, 10): add("pond", x, y, rng.uniform(0, 3.14), r + 8, rad=round(r, 1))
    elif rnd < 0.10 and (c[0], c[1]) in FC:                    # woodlot
        x, y = x0_ + rng.uniform(50, 150), y0_ + rng.uniform(50, 150); r = rng.uniform(35, 80)
        if ok(x, y, r * 0.6, 10):
            take(x, y, r * 0.6)
            for k in range(int(r * r / 45)):
                a = rng.uniform(0, 6.283); d = r * math.sqrt(rng.random())
                TREES.append([round(x + d * math.cos(a), 1), round(y + d * 0.75 * math.sin(a), 1), round(rng.uniform(9, 21), 1)])
    elif rnd < 0.16 and c in FC:                            # windbreak tree line along one chunk edge
        f = FC[c]; a = f[3] + rng.choice([0, math.pi / 2]); cxm, cym = x0_ + 100, y0_ + 100
        ex, ey = math.cos(a), math.sin(a); nx, ny = -ey, ex; off = rng.choice([-96, 96])
        for t in np.arange(-96, 96, rng.uniform(5.5, 8.5)):
            px, py = cxm + ex * t + nx * off + rng.uniform(-1, 1), cym + ey * t + ny * off + rng.uniform(-1, 1)
            if dry(px, py) and road_dist(px, py) > 8: TREES.append([round(px, 1), round(py, 1), round(rng.uniform(8, 17), 1)])
# hay bales and tractors in the fields next to farmsteads
for it in [i for i in ITEMS if i["k"] == "farmstead"]:
    for k in range(rng.choice([1, 2, 2, 3, 4])):
        a = rng.uniform(0, 6.283); d = rng.uniform(90, 260)
        x, y = it["x"] + d * math.cos(a), it["y"] + d * math.sin(a)
        c = chunk_of(x, y)
        if c in FC and ok(x, y, 30, 10):
            if rng.random() < 0.6 and FC[c][2] not in ("hay", "wheat", "fallow"): continue   # bales only on cut hay / wheat ground
            if rng.random() < 0.6: add("bales", x, y, FC[c][3], 30, n=rng.randint(6, 22), kind=rng.choice(["round", "round", "square"]))
            else: add("tractor", x, y, FC[c][3] + rng.choice([0, math.pi]), 10, col=rng.choice(["green", "red", "red", "blue"]))

# ---------------------------------------------------------------- power lines: straight runs across the open land
for (ax, ay, bx, by) in [(13000, -9000, 24000, -9000), (-13000, -6000, -30000, -6000), (6000, -9000, 6000, -15000),
                         (13000, 2000, 24000, 2000), (-14000, 6000, -30000, 9000),
                         (-20000, -2000, -20000, -14000), (16000, -2000, 16000, -14000), (-9000, -9000, -9000, -15000)]:
    L = math.hypot(bx - ax, by - ay); n = int(L // 320); run = []
    for k in range(n + 1):
        x, y = ax + (bx - ax) * k / n, ay + (by - ay) * k / n
        good = chunk_of(x, y) in BARE and dry(x, y, 12) and not LIMP.contains(Point(x, y)) and road_dist(x, y) > 15 and free(x, y, 10)
        if good: run.append([round(x, 1), round(y, 1)]); take(x, y, 10)
        else:
            if len(run) > 1: POWER.append(run)
            run = []
    if len(run) > 1: POWER.append(run)

json.dump({"_about": __doc__.split("\n\n")[0], "fields": FIELDS, "items": ITEMS, "powerlines": POWER, "trees": TREES},
          open(OUT, "w"), separators=(",", ":"))
from collections import Counter
print("fields", len(FIELDS), "items", Counter(i["k"] for i in ITEMS), "power runs", len(POWER), sum(len(r) for r in POWER), "towers", "trees", len(TREES))
