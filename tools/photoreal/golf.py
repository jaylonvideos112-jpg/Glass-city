"""Golf courses from the OSM golf tags (exec'd by build_downtown.py before the grass drape; owner 2026-12-04 after the
Detwiler Park check: the courses built as plain lawn). Real courses (Detwiler, Ottawa Park, Highland Meadows ...) are
mapped in detail: golf=fairway / green / tee / bunker / water_hazard / lateral_water_hazard / rough.
  fairways   mown in alternating light and dark stripes (8 m bands along the hole's long axis), a touch above the rough
  greens     short bright turf with a collar, a cup and a flagstick with a yellow flag at the middle
  tees       level mown boxes with two tee markers
  bunkers    pale raked sand, sunk a little into the ground with a lip of rough
  water      ponds and creeks of the course: still water a little below the surrounding ground
None of them get the tall 3D grass (they go into NOGRASS); the rough around them keeps the normal lawn.
Needs: D, area, drape, plain_mat, MB, TZ, NOGRASS, Polygon, Point, unary_union, polys, math."""
from shapely.affinity import rotate as _g_rot


def _golf():
    G = {}
    for a_ in D["areas"]:
        k = a_["tags"].get("golf")
        if k in ("fairway", "green", "tee", "bunker", "water_hazard", "lateral_water_hazard", "driving_range"):
            g = Polygon(a_["ring"]).buffer(0).intersection(area)
            if not g.is_empty and g.area > 4: G.setdefault(k, []).append(g)
    if not G: return {}
    m_fair = (plain_mat("golf_fairway_a", "grass_ground", (0.42, 0.62, 0.3), 0.85, 0.0, 1.2),
              plain_mat("golf_fairway_b", "grass_ground", (0.33, 0.52, 0.24), 0.85, 0.0, 1.2))
    m_green = plain_mat("golf_green", "grass_ground", (0.36, 0.66, 0.28), 0.75, 0.0, 0.6)
    m_tee = plain_mat("golf_tee", "grass_ground", (0.4, 0.6, 0.28), 0.8, 0.0, 0.8)
    m_sand = plain_mat("golf_sand", "", (0.78, 0.7, 0.55), 0.95, 0.0, 1.0)
    m_pond = MAT_WATER
    sand = unary_union(G.get("bunker", []) or [Polygon()])
    water_ = unary_union(G.get("water_hazard", []) + G.get("lateral_water_hazard", []) or [Polygon()])
    greens = unary_union(G.get("green", []) or [Polygon()]).difference(sand)
    tees = unary_union(G.get("tee", []) or [Polygon()]).difference(sand).difference(greens)
    fair = unary_union(G.get("fairway", []) + G.get("driving_range", []) or [Polygon()]).difference(sand).difference(greens).difference(tees).difference(water_)
    n = 0
    for f in polys(fair):                    # stripes along each fairway's long axis
        mr = f.minimum_rotated_rectangle; cs = list(mr.exterior.coords)
        e1 = math.hypot(cs[1][0] - cs[0][0], cs[1][1] - cs[0][1]); e2 = math.hypot(cs[2][0] - cs[1][0], cs[2][1] - cs[1][1])
        a, b = (cs[0], cs[1]) if e1 >= e2 else (cs[1], cs[2])
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        c = f.centroid; fr = _g_rot(f, -ang, origin=c); x0, y0, x1, y1 = fr.bounds
        band = [[], []]
        k = 0; y = y0
        while y < y1:
            band[k % 2].append(_g_rot(fr.intersection(sbox(x0 - 1, y, x1 + 1, y + 8.0)), ang, origin=c)); y += 8.0; k += 1
        for m, bl in zip(m_fair, band):
            g = unary_union([q for q in bl if not q.is_empty] or [Polygon()])
            if not g.is_empty: drape("golf_fairway", g, m, "ground", dz=0.06)
        n += 1
    if not greens.is_empty: drape("golf_green", greens, m_green, "ground", dz=0.07)
    if not tees.is_empty: drape("golf_tee", tees, m_tee, "ground", dz=0.09)
    if not sand.is_empty: drape("golf_bunker", sand, m_sand, "ground", dz=-0.05)
    for p in polys(water_):                  # still water just below the ground round it
        zs = [TZ(x, y) for x, y in list(p.exterior.coords)[::max(1, len(p.exterior.coords) // 24)]]
        drape("golf_water", p, m_pond, "ground", flat=min(zs) - 0.35)
    B = MB(); m_pin = plain_mat("golf_pin", "", (0.95, 0.95, 0.95), 0.4, 0.0, 1.0); m_flag = plain_mat("golf_flag", "", (0.95, 0.8, 0.05), 0.6, 0.0, 1.0)
    m_mark = plain_mat("golf_marker", "", (0.85, 0.12, 0.1), 0.5, 0.0, 1.0)
    for g in polys(greens):                   # cup + flagstick + flag
        q = g.representative_point(); z = TZ(q.x, q.y) + 0.07
        B.add(m_pin, [(q.x - 0.012, q.y, z), (q.x + 0.012, q.y, z), (q.x + 0.012, q.y, z + 2.3), (q.x - 0.012, q.y, z + 2.3)], [[0, 1, 2, 3], [3, 2, 1, 0]])
        B.add(m_pin, [(q.x, q.y - 0.012, z), (q.x, q.y + 0.012, z), (q.x, q.y + 0.012, z + 2.3), (q.x, q.y - 0.012, z + 2.3)], [[0, 1, 2, 3], [3, 2, 1, 0]])
        B.add(m_flag, [(q.x, q.y, z + 2.3), (q.x + 0.5, q.y, z + 2.17), (q.x, q.y, z + 2.0)], [[0, 1, 2], [2, 1, 0]])
    for g in polys(tees):                    # two tee markers
        mr = list(g.minimum_rotated_rectangle.exterior.coords)
        for t_ in (0.35, 0.65):
            x = mr[0][0] + (mr[1][0] - mr[0][0]) * t_ + (mr[3][0] - mr[0][0]) * 0.5; y = mr[0][1] + (mr[1][1] - mr[0][1]) * t_ + (mr[3][1] - mr[0][1]) * 0.5
            z = TZ(x, y) + 0.09
            B.add(m_mark, [(x - 0.06, y - 0.06, z), (x + 0.06, y - 0.06, z), (x + 0.06, y + 0.06, z), (x - 0.06, y + 0.06, z), (x, y, z + 0.14)], [[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
    B.done("golf_furniture", "street")
    for g in (fair, greens, tees, sand, water_):
        if not g.is_empty: NOGRASS.append(g)
    return {k: len(v) for k, v in G.items()}


print("golf", _golf())
