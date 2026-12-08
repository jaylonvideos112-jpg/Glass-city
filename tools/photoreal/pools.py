"""Swimming pools (owner, 2026-12-08: map leftovers, "pools"). Pure helpers used by add_pools.py (built cells, in place)
and build_downtown.py (new builds).

The aerial was flown leaf-off (pools covered or drained), so the study found pools in only 19 cells, and no builder
drew pools at all. Now:
  * every OSM leisure=swimming_pool (336 in the map area, mostly access=private backyard pools) and every pool the
    aerial did show (row_cell.py, source=aerial) is built where it is: small round ones (under 45 m2, near-circular)
    as above-ground pools, the rest in-ground;
  * houses get backyard pools at a stable per-house rate (Toledo suburbs: in-ground pools mostly behind the bigger
    houses, round above-ground pools behind smaller ones): in-ground on 7% of houses over 170 m2 and 1.5% of smaller
    ones, above-ground on 2% / 3.5%; no new pool within 30 m of a known one;
  * a pool goes behind its house (away from the nearest road), parallel to the back wall, 5 m off it, and only where it
    clears every building by 1.2 m, the roads by 3 m beyond their edge, LiDAR tree trunks and other pools.
pool_sites() gives [{"poly", "kind": "inground"|"above", "src", "seed"}]; pool_parts() turns one into
(material key, triangles or quads with z) for any mesh builder; POOL_MATS lists the materials.
"""
import math, random, zlib
from shapely.geometry import Polygon, Point, LineString, box
from shapely.affinity import rotate, translate
from shapely.ops import unary_union, nearest_points

_W_RD = {"motorway": 22, "trunk": 18, "primary": 16, "secondary": 14, "tertiary": 12, "residential": 10, "unclassified": 10,
         "service": 6, "living_street": 7, "motorway_link": 8, "trunk_link": 8, "primary_link": 8, "secondary_link": 8}
HOUSE = ("house", "detached", "residential", "yes", "semidetached_house", "bungalow")
POOL_MATS = {  # key: (rgb, roughness, metallic)
    "water": ((0.02, 0.30, 0.40), 0.03, 0.0), "plaster": ((0.50, 0.74, 0.86), 0.45, 0.0), "deck": ((0.70, 0.68, 0.64), 0.85, 0.0),
    "coping": ((0.84, 0.82, 0.78), 0.6, 0.0), "rail": ((0.82, 0.82, 0.82), 0.35, 0.4),
    "side_blue": ((0.07, 0.20, 0.42), 0.5, 0.2), "side_grey": ((0.42, 0.44, 0.47), 0.5, 0.2), "side_white": ((0.78, 0.78, 0.76), 0.5, 0.1),
    "side_tan": ((0.55, 0.47, 0.36), 0.6, 0.1)}


def _rrect(cx, cy, L, W, ang, r):
    r = min(r, W / 2 - 0.05)
    g = box(-L / 2 + r, -W / 2 + r, L / 2 - r, W / 2 - r).buffer(r, 8) if r > 0.05 else box(-L / 2, -W / 2, L / 2, W / 2)
    return translate(rotate(g, ang, origin=(0, 0), use_radians=True), cx, cy)


def pool_sites(D, trees, bbox):
    """D: the cell's area.json; trees: [[x, y, h, w], ...] (study); bbox: (x0, y0, x1, y1)"""
    x0, y0, x1, y1 = bbox; cell = box(x0, y0, x1, y1)
    blds = [(b, Polygon(b["ring"]).buffer(0)) for b in D["buildings"] if len(b["ring"]) >= 3]
    blocked = unary_union([P.buffer(1.2) for _, P in blds]) if blds else Polygon()
    rlines = [LineString(r["pts"]) for r in D["roads"] if r["tags"].get("highway") in _W_RD and len(r["pts"]) > 1]
    roads = unary_union([LineString(r["pts"]).buffer(_W_RD[r["tags"]["highway"]] / 2 + 3.0) for r in D["roads"]
                         if r["tags"].get("highway") in _W_RD and len(r["pts"]) > 1]) if rlines else Polygon()
    rall = unary_union(rlines) if rlines else None
    tgrid = {}
    for t in trees or []:
        tgrid.setdefault((int(t[0] // 20), int(t[1] // 20)), []).append(t)

    def near_trunk(x, y, r):
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for t in tgrid.get((int(x // 20) + i, int(y // 20) + j), []):
                    if math.hypot(t[0] - x, t[1] - y) < r: return True
        return False

    out, known = [], []
    for a in D["areas"]:
        if a.get("tags", {}).get("leisure") != "swimming_pool" or len(a["ring"]) < 3: continue
        P = Polygon(a["ring"]).buffer(0)
        if P.is_empty or not (6.0 <= P.area <= 3000.0) or not cell.contains(P.centroid): continue
        circ = 4 * math.pi * P.area / max(P.length, 1e-3) ** 2
        kind = "above" if (P.area < 45 and circ > 0.8) else "inground"
        if kind == "above": P = P.centroid.buffer(math.sqrt(P.area / math.pi), 24)
        out.append({"poly": P, "kind": kind, "src": "osm" if not str(a.get("id", "")).startswith("pool_") else "aerial",
                    "seed": zlib.crc32(str(a.get("id")).encode())}); known.append(P)
    for b, P in blds:
        t = b.get("tags", {})
        if t.get("building") not in HOUSE or not (70.0 <= P.area <= 420.0) or t.get("amenity") or t.get("shop") or t.get("name"): continue
        seed = zlib.crc32(str(b.get("id")).encode()); rng = random.Random(seed); big = P.area > 170.0
        r = rng.random(); pin, pab = (0.07, 0.02) if big else (0.015, 0.035)
        kind = "inground" if r < pin else ("above" if r < pin + pab else None)
        if kind is None or rall is None: continue
        c = P.centroid
        if any(k.distance(c) < 30.0 for k in known): continue
        q = nearest_points(c, rall)[1]; dx, dy = c.x - q.x, c.y - q.y; L = math.hypot(dx, dy)
        if L < 2.0: continue
        dx, dy = dx / L, dy / L
        depth = max((x - c.x) * dx + (y - c.y) * dy for x, y in P.exterior.coords)
        if kind == "inground":
            pl, pw = rng.choice([(9.1, 4.6), (10.4, 5.0), (8.2, 4.3), (12.0, 6.0), (7.3, 3.7)])
            d = depth + 5.0 + pw / 2; cx, cy = c.x + dx * d, c.y + dy * d
            shape = _rrect(cx, cy, pl, pw, math.atan2(dy, dx) + math.pi / 2, rng.choice([0.3, 0.3, 0.3, 1.8])); reach = pl / 2 + 1.0; foot = shape.buffer(1.4)
        else:
            rad = rng.choice([2.3, 2.75, 3.05, 3.65, 4.6]); d = depth + 4.0 + rad; cx, cy = c.x + dx * d, c.y + dy * d
            shape = Point(cx, cy).buffer(rad, 24); reach = rad + 1.0; foot = shape.buffer(0.6)
        if not cell.contains(foot) or foot.intersects(blocked) or foot.intersects(roads) or near_trunk(cx, cy, reach): continue
        if any(foot.distance(k) < 2.0 for k in known): continue
        out.append({"poly": shape, "kind": kind, "src": "yard", "seed": seed}); known.append(shape)
    return out


def pool_parts(s, z0):
    """one pool as (material key, polygon with z) parts; z0 = the deck / ground level it sits at"""
    P = s["poly"]; rng = random.Random(s["seed"]); parts = []

    def flat(mk, g, z):
        for q in getattr(g, "geoms", [g]):
            if q.is_empty or q.area < 1e-4: continue
            import shapely
            for t in shapely.constrained_delaunay_triangles(q).geoms:
                if t.area > 1e-5: parts.append((mk, [(x, y, z) for x, y in list(t.exterior.coords)[:3]]))

    def wall(mk, ring, za, zb, inward=False):
        cs = list(ring.coords)
        for (ax, ay), (bx, by) in zip(cs, cs[1:]):
            quad = [(ax, ay, za), (bx, by, za), (bx, by, zb), (ax, ay, zb)]
            parts.append((mk, quad[::-1] if inward else quad))

    if s["kind"] == "inground":
        deck = P.buffer(1.3, join_style=2).difference(P.buffer(0.25)); flat("deck", deck, z0 + 0.04)
        flat("coping", P.buffer(0.25).difference(P), z0 + 0.07)
        flat("water", P.buffer(-0.02), z0 - 0.14)
        wall("plaster", P.exterior, z0 - 1.5, z0 + 0.07, inward=True)
        flat("plaster", P, z0 - 1.5)
    else:
        c = P.centroid; r = math.sqrt(P.area / math.pi); h = rng.choice([1.2, 1.3, 1.37])
        side = rng.choice(["side_blue", "side_blue", "side_grey", "side_white", "side_tan"])
        ring = Point(c.x, c.y).buffer(r, 32).exterior
        wall(side, ring, z0, z0 + h); wall("plaster", Point(c.x, c.y).buffer(r - 0.04, 32).exterior, z0 + 0.05, z0 + h, inward=True)
        flat("rail", Point(c.x, c.y).buffer(r + 0.12, 32).difference(Point(c.x, c.y).buffer(r - 0.06, 32)), z0 + h + 0.03)
        flat("water", Point(c.x, c.y).buffer(r - 0.05, 32), z0 + h - 0.18)
        a = rng.uniform(0, 2 * math.pi); lx, ly = c.x + math.cos(a) * (r + 0.45), c.y + math.sin(a) * (r + 0.45)
        flat("rail", box(lx - 0.3, ly - 0.25, lx + 0.3, ly + 0.25), z0 + h + 0.25)         # the ladder's top step
        for k in (-0.26, 0.26):
            px, py = lx - math.sin(a) * k, ly + math.cos(a) * k
            wall("rail", Point(px, py).buffer(0.03, 6).exterior, z0, z0 + h + 0.25)        # ladder legs
    return parts


def pool_material(bpy, key):
    """pool_<key> material (as add_pools.py makes them)"""
    n = "pool_" + key
    if n in bpy.data.materials: return bpy.data.materials[n]
    rgb, rough, metal = POOL_MATS[key]
    m = bpy.data.materials.new(n); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if key == "water":
        tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.2
        L.new(tc.outputs["Object"], nz.inputs["Vector"]); bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.08
        L.new(nz.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
        b.inputs["Transmission Weight"].default_value = 0.35; b.inputs["IOR"].default_value = 1.33
    elif key in ("deck", "plaster"):
        tc = N.new("ShaderNodeTexCoord"); nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.6
        L.new(tc.outputs["Object"], nz.inputs["Vector"]); mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"
        mx.inputs["A"].default_value = (*rgb, 1); mx.inputs["B"].default_value = (*(c * 0.72 for c in rgb), 1)
        L.new(nz.outputs["Fac"], mx.inputs["Factor"]); L.new(mx.outputs["Result"], b.inputs["Base Color"])
    return m


def build_pool_object(bpy, sites, TZ, col):
    """all pools of a cell as one `pools` mesh linked into col (new builds: build_downtown.py)"""
    V, F, M, mats = [], [], [], []
    for s in sites:
        P = s["poly"]; c = P.centroid
        z0 = (min([TZ(x, y) for x, y in list(P.exterior.coords)[::3]] + [TZ(c.x, c.y)]) if s["kind"] == "inground"
              else min(TZ(x, y) for x, y in list(P.exterior.coords)[::4]) - 0.02)
        for mk, pts in pool_parts(s, z0):
            if mk not in mats: mats.append(mk)
            o = len(V); V.extend(pts); F.append(list(range(o, o + len(pts)))); M.append(mats.index(mk))
    if not F: return None
    me = bpy.data.meshes.new("pools"); me.from_pydata(V, [], F)
    for mk in mats: me.materials.append(pool_material(bpy, mk))
    for p, mi in zip(me.polygons, M): p.material_index = mi
    me.validate(); ob = bpy.data.objects.new("pools", me); col.objects.link(ob)
    return ob
