"""Lake Erie and Maumee shore revetments for the photoreal builder (exec'd by build_downtown.py right after the water
drape). Owner (2026-12-02): "making everything photo real ... I want this to look like real life".

Real life (Point Place, Shoreland, the Maumee Bay shore; OSIP aerial and street-level photos): almost no lakefront lot
meets the water on a grass slope. The shore is armoured with quarried limestone riprap (angular pale-grey blocks about
0.4-1.2 m, darker and green-stained below the waterline), here and there with concrete or steel seawalls. Before this,
the lawns simply ran down into the water.

What it builds, along every shore of a big water body (lake or river reach over 15 ha in the cell; small ponds keep their
natural banks; skipped within 2.5 km of downtown, where the Maumee has docks and walls built by the landmark code; only where houses or roads
are within about 60 m, so wooded islands and marsh keep their natural edge):
  * a stone bed (gray_rocks texture) from 4 m out in the water to 2.6 m up the bank, following the LiDAR ground on
    land, so gaps show stone; no grass is grown on it (SHORE_BAND, cut from the lawn by build_downtown);
  * angular armour stones (jittered 12-vertex blocks, 6 variants) in staggered rows across the slope, dry pale grey above
    the waterline and wet, darker, algae-tinted at and below it; none on roads or under buildings.
Needs from build_downtown: water, roads, foot, area, TZ, MB, plain_mat, polys, WATER_Z, coll."""
import math, random
import numpy as np
from shapely.geometry import Point, LineString, Polygon
from shapely.ops import unary_union as _sh_uu
from shapely.prepared import prep as _sh_prep


def _shore_rock_variants(n=6, seed=11):
    """angular armour-stone shapes: a jittered icosahedron squashed to a block (unit size)"""
    t = (1 + 5 ** 0.5) / 2
    V0 = np.array([(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
                   (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)], float)
    V0 /= np.linalg.norm(V0, axis=1)[:, None]
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
         (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    r = np.random.default_rng(seed); out = []
    for _ in range(n):
        V = V0 * r.uniform(0.75, 1.15, (12, 1))
        V *= (r.uniform(0.9, 1.3), r.uniform(0.7, 1.0), r.uniform(0.45, 0.7))     # blocky, flatter than tall
        V[:, 2] = np.maximum(V[:, 2], -0.35)                                     # flat-ish bottom bedded in the slope
        out.append(V * 0.5)
    return out, F


def build_shore():
    global SHORE_BAND
    SHORE_BAND = Polygon()
    big = [p for p in polys(water) if p.area > 150000]
    if not big: return 0
    land_bad = _sh_prep(roads.buffer(0.6).union(foot.buffer(0.4)))
    WP_ = _sh_prep(water)
    DEV_ = _sh_prep(foot.buffer(60).union(roads.buffer(40)))   # developed shore only: wooded islands and marsh stay natural
    rocks, F = _shore_rock_variants()
    m_dry = plain_mat("riprap_dry", "gray_rocks", (0.92, 0.9, 0.86), 0.85, 0.0, 1.4)
    m_wet = plain_mat("riprap_wet", "gray_rocks", (0.42, 0.44, 0.36), 0.35, 0.0, 1.4)
    m_bed = plain_mat("riprap_bed", "gray_rocks", (0.42, 0.41, 0.38), 0.8, 0.0, 2.0)
    B = MB(); rng = random.Random(int(X0 * 7 + Y0 * 13)); n = 0; band = []
    edge = area.exterior.buffer(1.5)
    for p in big:
        for ring in [p.exterior] + list(p.interiors):
            ln = LineString(ring.coords).difference(edge)
            for seg in (ln.geoms if hasattr(ln, "geoms") else [ln]):
                if seg.is_empty or seg.length < 3: continue
                L = seg.length; ns = int(L / 0.6)
                prev = None
                for k in range(ns + 1):
                    s = k * L / ns; pt = seg.interpolate(s); a = seg.interpolate(max(0, s - 0.5)); b = seg.interpolate(min(L, s + 0.5))
                    tx, ty = b.x - a.x, b.y - a.y; tl = math.hypot(tx, ty) or 1; tx, ty = tx / tl, ty / tl
                    nx, ny = -ty, tx                                     # pick the normal that points onto land
                    if WP_.contains(Point(pt.x + nx * 2, pt.y + ny * 2)): nx, ny = -nx, -ny
                    if math.hypot(pt.x, pt.y) < 2500 or not DEV_.contains(Point(pt.x + nx * 8, pt.y + ny * 8)): prev = None; continue
                    def zat(x, y, d):                                     # stone bed height: terrain on land, a shelf in the water
                        return (WATER_Z - 0.3 - 0.3 * abs(d)) if d < 0 else max(WATER_Z + 0.1, TZ(x, y) + 0.05)
                    pts_ = [(pt.x + nx * d, pt.y + ny * d, d) for d in (-4.0, -1.5, 0.0, 1.3, 2.6)]
                    cur = [(x, y, zat(x, y, d)) for x, y, d in pts_]
                    band.append(LineString([(pts_[0][0], pts_[0][1]), (pts_[-1][0], pts_[-1][1])]))
                    if prev and not land_bad.contains(Point(pt.x + nx * 2.6, pt.y + ny * 2.6)):
                        for j in range(4): B.add(m_bed, [prev[j], cur[j], cur[j + 1], prev[j + 1]], [[0, 1, 2, 3]])
                    prev = cur
                    # armour stones in staggered rows across the slope (d < 0 is in the water), two layers on the bank
                    for row, d in enumerate((-3.0, -2.1, -1.2, -0.4, 0.3, 0.9, 1.5, 2.1, 0.6, 1.4)):
                        if rng.random() < 0.06: continue
                        dd = d + rng.uniform(-0.3, 0.3) + (0.3 if (k + row) % 2 else 0)
                        px, py = pt.x + nx * dd + tx * rng.uniform(-0.25, 0.25), pt.y + ny * dd + ty * rng.uniform(-0.25, 0.25)
                        if land_bad.contains(Point(px, py)): continue
                        sz = rng.uniform(0.55, 1.2) * (1.15 if d < 0 else 1.0)
                        z = zat(px, py, dd) + (0.35 * sz if row >= 8 else 0.0)
                        V = rocks[rng.randrange(len(rocks))] * sz
                        ang = rng.uniform(0, 2 * math.pi); ca, sa = math.cos(ang), math.sin(ang)
                        tilt = rng.uniform(-0.25, 0.25)
                        Vx = V[:, 0] * ca - V[:, 1] * sa; Vy = V[:, 0] * sa + V[:, 1] * ca; Vz = V[:, 2] + Vx * tilt * 0.3
                        W_ = [(px + x, py + y, z + 0.12 * sz + zz) for x, y, zz in zip(Vx, Vy, Vz)]
                        B.add(m_wet if z + 0.15 * sz < WATER_Z + 0.25 else m_dry, W_, F); n += 1
    B.done("shore_riprap", "ground")
    SHORE_BAND = _sh_uu([b_.buffer(0.45) for b_ in band]).difference(water) if band else Polygon()   # no grass on the stone
    return n


print("shore riprap stones", build_shore())
