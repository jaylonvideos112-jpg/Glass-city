"""Weiler Homes rows (the real complex behind the story's Eastport Homes), exec'd by build_downtown.py before its
building loop (shares its globals). The "weiler_row" typology of the photoreal pilot (tools/photoreal/build_area.py),
matched by hand to the county parcel photos: two-storey buff-brick townhouse rows, low hip roof in brown shingles with
white aluminium fascia, paired brown entry doors under copper-green canopies on black iron posts, bronze sliders with
stone sills (curtains, blinds, some boarded or sheet-covered), recessed brown panels with white downspouts between
units, concrete stoops and steps, wall lamps, window AC units. The functions below are copied from build_area.py
unchanged; a small adapter (WBatch) maps its material names onto build_downtown materials and lifts everything onto the
terrain. Applies to rectangular two-storey footprints inside WEILER_ZONE (plan metres)."""
import random as _wr
from mathutils import Vector
import shapely
if "unary_union" not in globals(): from shapely.ops import unary_union   # keep the builder's safe merge when exec'd

WEILER_ZONE = Polygon([(1335, -2300), (1745, -2300), (1745, -2650), (1335, -2650)])
WRNG = _wr.Random(7)
W_DIRTY = True
W_GRIME, W_WEEP, W_WALKS, W_SHRUBS = [], [], [], []


def _wmat():
    g = glass("weiler_window_glass", (0.08, 0.09, 0.09), 0.03)
    return {
        "brick": plain_mat("weiler_buff_brick", "yellow_brick", (1.0, 0.96, 0.88), 0.85, 0.0, 1.7),
        "roof": plain_mat("weiler_shingle", "grey_roof_01", (0.4, 0.27, 0.21), 0.85, 0.0, 6.0),
        "curb": plain_mat("weiler_concrete", "brushed_concrete", (0.85, 0.84, 0.8), 0.85, 0.0, 2.5),
        "fascia": plain_mat("weiler_fascia", "", (0.82, 0.82, 0.8), 0.35, 0.1, 1.0),
        "door": plain_mat("weiler_door", "", (0.13, 0.07, 0.045), 0.45, 0.0, 1.0),
        "panel": plain_mat("weiler_panel", "", (0.16, 0.09, 0.06), 0.6, 0.0, 1.0),
        "frame": plain_mat("weiler_frame", "", (0.05, 0.04, 0.035), 0.4, 0.3, 1.0),
        "glass": g,
        "sill": plain_mat("weiler_sill", "", (0.62, 0.6, 0.55), 0.7, 0.0, 1.0),
        "copper": plain_mat("weiler_copper", "", (0.22, 0.42, 0.36), 0.55, 0.4, 1.0),
        "iron": plain_mat("weiler_iron", "", (0.02, 0.02, 0.02), 0.5, 0.6, 1.0),
        "curtain": plain_mat("weiler_curtain", "", (0.55, 0.5, 0.42), 0.9, 0.0, 1.0),
        "blind": plain_mat("weiler_blind", "", (0.8, 0.78, 0.72), 0.6, 0.0, 1.0),
        "sheet": plain_mat("weiler_sheet", "", (0.6, 0.35, 0.4), 0.9, 0.0, 1.0),
        "foil": plain_mat("weiler_foil", "", (0.8, 0.8, 0.8), 0.15, 1.0, 1.0),
        "flag": plain_mat("weiler_flagsheet", "", (0.12, 0.15, 0.35), 0.8, 0.0, 1.0),
        "dark": plain_mat("weiler_dark", "", (0.03, 0.028, 0.025), 0.9, 0.0, 1.0),
        "room": plain_mat("weiler_room", "", (0.32, 0.29, 0.25), 0.9, 0.0, 1.0),
        "room_floor": plain_mat("weiler_room_floor", "", (0.12, 0.09, 0.07), 0.7, 0.0, 1.0),
        "chrome": plain_mat("weiler_brass", "", (0.6, 0.5, 0.3), 0.3, 1.0, 1.0),
        "ac": plain_mat("weiler_ac", "", (0.7, 0.7, 0.68), 0.5, 0.2, 1.0),
        "plywood": plain_mat("weiler_plywood", "plywood", (0.75, 0.68, 0.6), 0.85, 0.0, 1.2),
    }


class WBatch:
    """build_area's Batch on top of MB: material names -> materials, every vertex lifted by dz (terrain)"""
    def __init__(self, mb, mats, dz): self.mb, self.m, self.dz = mb, mats, dz

    def add(self, mat, verts, faces):
        self.mb.add(self.m[mat], [(x, y, z + self.dz) for x, y, z in verts], faces)

    def box(self, mat, c, u, v, hu, hv, z0, z1):
        cx, cy = c; pts = []
        for su, sv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            pts.append((cx + u[0] * hu * su + v[0] * hv * sv, cy + u[1] * hu * su + v[1] * hv * sv))
        verts = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
        self.add(mat, verts, [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])


WB_MB = MB()
_WMATS = None


def is_weiler_row(pg, L_):
    if not pg.centroid.within(WEILER_ZONE): return False
    r = pg.minimum_rotated_rectangle; cs = list(r.exterior.coords)[:4]
    a = math.hypot(cs[1][0] - cs[0][0], cs[1][1] - cs[0][1]); b = math.hypot(cs[2][0] - cs[1][0], cs[2][1] - cs[1][1])
    hu, hv = max(a, b) / 2, min(a, b) / 2
    return hu > 9 and hv < 10 and pg.area / max(r.area, 1e-6) > 0.8


def weiler_building(b, pg, L_, ground):
    global _WMATS
    if _WMATS is None: _WMATS = _wmat()
    del W_WALKS[:], W_SHRUBS[:]
    weiler_row(WBatch(WB_MB, _WMATS, ground), None, pg, L_)
    side_g.extend(W_WALKS)                                   # front walks from each stoop to the path, drawn as sidewalk
    sh_ = _shrubs()
    for x_, y_, k_ in W_SHRUBS:                              # foundation shrubs along the long walls
        if sh_:
            c_, h_ = sh_[WRNG.randrange(len(sh_))]
            yard_put(c_, x_, y_, WRNG.uniform(0, 6.28), s=k_ / max(h_, 0.1))


def w_orient_rect(pg):
    r = pg.minimum_rotated_rectangle
    cs = list(r.exterior.coords)[:4]
    e0 = Vector((cs[1][0] - cs[0][0], cs[1][1] - cs[0][1], 0)); e1 = Vector((cs[2][0] - cs[1][0], cs[2][1] - cs[1][1], 0))
    if e0.length < e1.length: e0, e1 = e1, e0
    c = r.centroid
    return (c.x, c.y), e0.normalized(), e1.normalized(), e0.length / 2, e1.length / 2


def w_hip_roof(B, c, u, v, hu, hv, z, rise, over, mat="roof"):
    """Hip roof over the rectangle (centre c, long axis u), eave at z, ridge `rise` higher, with overhang."""
    hu += over; hv += over
    rl = max(hu - hv, 0.0)
    P = lambda a, b, zz: (c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b, zz)
    e = [P(-hu, -hv, z), P(hu, -hv, z), P(hu, hv, z), P(-hu, hv, z)]
    r0, r1 = P(-rl, 0, z + rise), P(rl, 0, z + rise)
    B.add(mat, e + [r0, r1], [[0, 1, 5, 4], [2, 3, 4, 5], [1, 2, 5], [3, 0, 4]])
    # fascia + soffit band (white aluminium) and gutter lip
    ring = e + [e[0]]
    for a, bq in zip(ring, ring[1:]):
        B.add("fascia", [a, bq, (bq[0], bq[1], bq[2] - 0.24), (a[0], a[1], a[2] - 0.24)], [[0, 1, 2, 3]])
    P2 = lambda a, b, zz: (c[0] + u[0] * a + v[0] * b, c[1] + u[1] * a + v[1] * b, zz)
    s = [P2(-hu, -hv, z - 0.24), P2(hu, -hv, z - 0.24), P2(hu, hv, z - 0.24), P2(-hu, hv, z - 0.24)]
    B.add("fascia", s, [[0, 1, 2, 3]])


def w_walls(B, pg, z0, z1, mat):
    cs = list(shapely.geometry.polygon.orient(pg, 1.0).exterior.coords)
    for (ax, ay), (bx, by) in zip(cs, cs[1:]):
        B.add(mat, [(ax, ay, z0), (bx, by, z0), (bx, by, z1), (ax, ay, z1)], [[0, 1, 2, 3]])


def w_wall_feature(B, c, u, n, s, z, w, h, depth, mat):
    """a thin box on the wall plane: centre along wall s, bottom z, width w, height h, standing out `depth` along n"""
    cc = (c[0] + u[0] * s + n[0] * depth / 2, c[1] + u[1] * s + n[1] * depth / 2)
    B.box(mat, cc, u, n, w / 2, abs(depth) / 2, z, z + h)


def w_P3(c, u, n, s, d, z):
    """point on a wall: centre c, along-wall s (axis u), out of the wall d (axis n), height z"""
    return (c[0] + u[0] * s + n[0] * d, c[1] + u[1] * s + n[1] * d, z)


def w_window(B, c, u, n, s, z, w, h, ac=False, ops=None, R=0.11):
    """A real opening: the hole is cut by wall_with_holes (recorded in ops); here the frame sits R deep in it,
    slider glass in two panes, curtains or blinds behind, and a stone sill that sticks out past the brick."""
    if ops is not None: ops.append((s, z, w, h))
    fw = 0.045
    for (a0, a1, b0, b1) in ((-w / 2, -w / 2 + fw, 0, h), (w / 2 - fw, w / 2, 0, h), (-w / 2, w / 2, 0, fw), (-w / 2, w / 2, h - fw, h)):
        cc = (c[0] + u[0] * (s + (a0 + a1) / 2) - n[0] * (R - 0.03), c[1] + u[1] * (s + (a0 + a1) / 2) - n[1] * (R - 0.03))
        B.box("frame", cc, u, n, (a1 - a0) / 2, 0.03, z + b0, z + b1)
    for k, off in ((-1, -0.075), (1, -0.095)):        # the two slider sashes, one in front of the other
        cc = (c[0] + u[0] * (s + k * w / 4) + n[0] * (off - R + 0.11), c[1] + u[1] * (s + k * w / 4) + n[1] * (off - R + 0.11))
        B.box("glass", cc, u, n, w / 4 - 0.01, 0.004, z + fw, z + h - fw)
        cc2 = (c[0] + u[0] * (s + k * (w / 2 - fw / 2) * 0 + 0) + n[0] * (off - R + 0.11), c[1] + u[1] * s + n[1] * (off - R + 0.11))
    cc = (c[0] + u[0] * s - n[0] * (R - 0.02), c[1] + u[1] * s - n[1] * (R - 0.02))
    B.box("frame", cc, u, n, 0.022, 0.035, z, z + h)                                     # meeting rail
    kind = WRNG.random()
    if W_DIRTY and kind < 0.06:                                                             # boarded up
        cc = (c[0] + u[0] * s + n[0] * 0.02, c[1] + u[1] * s + n[1] * 0.02)
        B.box("plywood", cc, u, n, w / 2 + 0.04, 0.012, z - 0.03, z + h + 0.03)
        kind = 2.0
    elif W_DIRTY and kind < 0.14:                                                           # bedsheet / foil
        c2 = (c[0] + u[0] * s - n[0] * (R + 0.05), c[1] + u[1] * s - n[1] * (R + 0.05))
        B.box(WRNG.choice(["sheet", "foil", "flag"]), c2, u, n, w / 2 - 0.05, 0.005, z + 0.05, z + h - 0.05)
        kind = 2.0
    if kind < 0.45:                                                                       # curtains
        k = WRNG.uniform(0.35, 1.0)
        for side_ in (-1, 1):
            c2 = (c[0] + u[0] * (s + side_ * w * 0.3) - n[0] * (R + 0.08), c[1] + u[1] * (s + side_ * w * 0.3) - n[1] * (R + 0.08))
            B.box("curtain", c2, u, n, w * 0.2 * k, 0.01, z + 0.02, z + h - 0.02)
    elif kind < 0.8:                                                                      # mini blinds, part down
        k = WRNG.uniform(0.2, 0.9)
        c2 = (c[0] + u[0] * s - n[0] * (R + 0.06), c[1] + u[1] * s - n[1] * (R + 0.06))
        B.box("blind", c2, u, n, w / 2 - 0.05, 0.006, z + h * (1 - k), z + h - 0.04)    # one panel, slats in the shader
        if W_DIRTY and WRNG.random() < 0.35:                                                # bent / missing slats
            B.box("dark", c2, u, n, w * 0.12, 0.008, z + h * (1 - k) + 0.1, z + h * (1 - k) + 0.25)
    # stone sill: below the opening, out past the wall face, a little wider than the opening
    cc = (c[0] + u[0] * s + n[0] * (0.05 - R / 2), c[1] + u[1] * s + n[1] * (0.05 - R / 2))
    B.box("sill", cc, u, n, w / 2 + 0.08, 0.05 + R / 2, z - 0.09, z)
    if ac:
        cc = (c[0] + u[0] * (s + w * 0.25) + n[0] * 0.18, c[1] + u[1] * (s + w * 0.25) + n[1] * 0.18)
        B.box("ac", cc, u, n, 0.31, 0.3, z + 0.02, z + 0.4)
        cc = (c[0] + u[0] * (s + w * 0.25) + n[0] * 0.49, c[1] + u[1] * (s + w * 0.25) + n[1] * 0.49)
        B.box("frame", cc, u, n, 0.28, 0.005, z + 0.05, z + 0.37)                       # fan grille
        W_WEEP.append((w_P3(c, u, n, s + w * 0.25, 0.2, z), 1.6))                          # drip stain under it


def w_wall_with_holes(B, c, u, n, s0, s1, z0, z1, ops, mat="brick", R=0.11):
    """flat wall from s0..s1, z0..z1 with every opening in ops cut out, plus brick reveals R deep"""
    from shapely.geometry import box as _b
    g = _b(s0, z0, s1, z1)
    holes = [_b(s - w / 2, z, s + w / 2, z + h) for s, z, w, h in ops]
    if holes: g = g.difference(unary_union(holes))
    nn = Vector((n[0], n[1], 0))
    for pgn in polys(g):
        V2, F = w_tri_poly(pgn)
        V = [w_P3(c, u, n, a, 0.0, b) for a, b in V2]
        for f in F:
            a_, b_, c_ = (Vector(V[i]) for i in f)
            if (b_ - a_).cross(c_ - a_).dot(nn) < 0: f[1], f[2] = f[2], f[1]
        B.add(mat, V, F)
    for s, z, w, h in ops:          # reveals: jambs, head, and the brick floor of the opening under the sill
        a, b = s - w / 2, s + w / 2
        for q in (((a, z), (a, z + h)), ((b, z + h), (b, z)), ((a, z + h), (b, z + h)), ((b, z), (a, z))):
            (sa, za), (sb, zb) = q
            B.add(mat, [w_P3(c, u, n, sa, 0, za), w_P3(c, u, n, sb, 0, zb), w_P3(c, u, n, sb, -R, zb), w_P3(c, u, n, sa, -R, za)], [[0, 1, 2, 3]])
        dd = -R - 2.4
        B.add("room", [w_P3(c, u, n, a - 0.8, dd, z - 1.0), w_P3(c, u, n, b + 0.8, dd, z - 1.0), w_P3(c, u, n, b + 0.8, dd, z + h + 0.6), w_P3(c, u, n, a - 0.8, dd, z + h + 0.6)], [[0, 1, 2, 3]])
        B.add("room_floor", [w_P3(c, u, n, a - 0.8, -R, z - 0.9), w_P3(c, u, n, b + 0.8, -R, z - 0.9), w_P3(c, u, n, b + 0.8, dd, z - 0.9), w_P3(c, u, n, a - 0.8, dd, z - 0.9)], [[0, 1, 2, 3]])
        for sd_ in (a - 0.8, b + 0.8):
            B.add("room", [w_P3(c, u, n, sd_, -R, z - 1.0), w_P3(c, u, n, sd_, dd, z - 1.0), w_P3(c, u, n, sd_, dd, z + h + 0.6), w_P3(c, u, n, sd_, -R, z + h + 0.6)], [[0, 1, 2, 3]])


def weiler_row(B, Bg, pg, L_):
    c, u, v, hu, hv = w_orient_rect(pg)
    g = 0.0
    eave = max(5.4, min(6.4, L_.get("eave", 5.9) - 0.1))
    floor = 0.45
    # short end walls (plain brick); the long walls are built with their openings below
    for sd in (1, -1):
        e0 = (c[0] + u[0] * hu * sd + v[0] * hv * sd, c[1] + u[1] * hu * sd + v[1] * hv * sd)
        e1 = (c[0] + u[0] * hu * sd - v[0] * hv * sd, c[1] + u[1] * hu * sd - v[1] * hv * sd)
        B.add("brick", [(e0[0], e0[1], g), (e1[0], e1[1], g), (e1[0], e1[1], eave), (e0[0], e0[1], eave)], [[0, 1, 2, 3]])
        W_GRIME.append((e0, e1))
    w_hip_roof(B, c, u, v, hu, hv, eave, min(2.6, hv * 0.42), 0.45)
    # foundation band
    w_walls(B, pg.buffer(0.03, join_style="mitre"), g - 0.2, floor - 0.1, "curb")
    bay = 10.6
    nb = max(1, int(round(2 * hu / bay)))
    bay = 2 * hu / nb
    for side in (1, -1):         # front (+v) and back (-v): both get entries; Weiler rows face walks on both sides
        n = (v[0] * side, v[1] * side)
        wc = (c[0] + v[0] * hv * side, c[1] + v[1] * hv * side)
        uu = (u[0] * side, u[1] * side)          # keep features reading left-to-right from outside
        ops = []
        W_GRIME.append(((wc[0] - uu[0] * hu, wc[1] - uu[1] * hu), (wc[0] + uu[0] * hu, wc[1] + uu[1] * hu)))
        for i in range(nb):
            s0 = -hu + (i + 0.5) * bay
            if side < 0: s0 = -s0
            front = side > 0
            # paired entry in the middle of the bay
            if front or i % 2 == 0:
                ops.append((s0, floor, 1.96, 2.2))
                for ds in (-0.49, 0.49):     # two brown steel doors set into the opening, each with a lite
                    cc = (wc[0] + uu[0] * (s0 + ds) - n[0] * 0.09, wc[1] + uu[1] * (s0 + ds) - n[1] * 0.09)
                    B.box("door", cc, uu, n, 0.46, 0.025, floor, floor + 2.16)
                    cc = (wc[0] + uu[0] * (s0 + ds) - n[0] * 0.062, wc[1] + uu[1] * (s0 + ds) - n[1] * 0.062)
                    B.box("glass", cc, uu, n, 0.15, 0.004, floor + 1.25, floor + 1.85)
                    B.box("door", cc, uu, n, 0.17, 0.003, floor + 1.22, floor + 1.25)
                    cc = (wc[0] + uu[0] * (s0 + ds - 0.3) - n[0] * 0.055, wc[1] + uu[1] * (s0 + ds - 0.3) - n[1] * 0.055)
                    B.box("iron", cc, uu, n, 0.08, 0.02, floor + 0.95, floor + 1.15)                   # mail slot box
                    cc = (wc[0] + uu[0] * (s0 + ds + 0.36 * (1 if ds < 0 else -1)) - n[0] * 0.05, wc[1] + uu[1] * (s0 + ds + 0.36 * (1 if ds < 0 else -1)) - n[1] * 0.05)
                    B.box("chrome", cc, uu, n, 0.02, 0.03, floor + 0.98, floor + 1.08)                  # knob
                cc = (wc[0] + uu[0] * s0 - n[0] * 0.08, wc[1] + uu[1] * s0 - n[1] * 0.08)
                B.box("door", cc, uu, n, 0.035, 0.03, floor, floor + 2.2)                               # centre mullion
                for hn, hs in ((-1, -1.18), (1, 1.18)):                                                  # house numbers
                    cc = (wc[0] + uu[0] * (s0 + hs) + n[0] * 0.01, wc[1] + uu[1] * (s0 + hs) + n[1] * 0.01)
                    B.box("iron", cc, uu, n, 0.07, 0.006, floor + 1.55, floor + 1.7)
                # canopy: flat copper-green hood on iron posts
                cc = (wc[0] + n[0] * 0.55 + uu[0] * s0, wc[1] + n[1] * 0.55 + uu[1] * s0)
                B.box("copper", cc, uu, n, 1.4, 0.55, floor + 2.35, floor + 2.5)
                for ps in (-1.3, 1.3):
                    pc = (wc[0] + n[0] * 1.02 + uu[0] * (s0 + ps), wc[1] + n[1] * 1.02 + uu[1] * (s0 + ps))
                    B.box("iron", pc, uu, n, 0.025, 0.025, 0.0, floor + 2.35)
                # stoop + steps
                sc = (wc[0] + n[0] * 0.75 + uu[0] * s0, wc[1] + n[1] * 0.75 + uu[1] * s0)
                B.box("curb", sc, uu, n, 1.3, 0.75, -0.1, floor)
                for k in range(2):
                    sc2 = (wc[0] + n[0] * (1.65 + k * 0.3) + uu[0] * s0, wc[1] + n[1] * (1.65 + k * 0.3) + uu[1] * s0)
                    B.box("curb", sc2, uu, n, 0.75, 0.15, -0.1, floor - 0.15 * (k + 1))
                # lamps either side
                for ls in (-1.15, 1.15):
                    w_wall_feature(B, wc, uu, n, s0 + ls, floor + 1.95, 0.12, 0.22, 0.12, "iron")
                # walk from the steps out to the sidewalk / lawn edge
                a = Point(wc[0] + n[0] * 2.4 + uu[0] * s0, wc[1] + n[1] * 2.4 + uu[1] * s0)
                bpt = Point(wc[0] + n[0] * 9.0 + uu[0] * s0, wc[1] + n[1] * 9.0 + uu[1] * s0)
                W_WALKS.append(LineString([a, bpt]).buffer(0.6, cap_style="flat"))
                for ws in (-2.35, 2.35):
                    w_window(B, wc, uu, n, s0 + ws, floor + 0.85, 1.55, 1.05, ac=False, ops=ops)
            else:
                for ws in (-2.3, 0.0, 2.3):
                    w_window(B, wc, uu, n, s0 + ws, floor + 0.85, 1.25, 1.05, ops=ops)
            # upper floor windows
            for ws in (-2.35, 0.0, 2.35):
                w_window(B, wc, uu, n, s0 + ws, floor + 3.35, 1.15 if ws else 1.0, 1.05, ac=WRNG.random() < 0.25, ops=ops)
            # recessed brown panel + white downspouts at the bay boundary
            if i < nb - 1:
                sb = s0 + bay / 2
                w_wall_feature(B, wc, uu, n, sb, 0.5, 0.48, eave - 0.7, 0.012, "panel")
                for d in (-0.38, 0.38):
                    pc = (wc[0] + n[0] * 0.07 + uu[0] * (sb + d), wc[1] + n[1] * 0.07 + uu[1] * (sb + d))
                    B.box("fascia", pc, uu, n, 0.04, 0.035, 0.05, eave - 0.2)
                    W_WEEP.append(((pc[0], pc[1], 0.05), 0.0))
        w_wall_with_holes(B, wc, uu, n, -hu, hu, g, eave, ops)
    # shrubs along the fronts
    for side in (1, -1):
        for i in range(int(hu * 2 / 1.6)):
            s = -hu + 0.8 + i * 1.6 + WRNG.uniform(-0.3, 0.3)
            if WRNG.random() < 0.75:
                W_SHRUBS.append((c[0] + u[0] * s + v[0] * (hv + 0.9) * side, c[1] + u[1] * s + v[1] * (hv + 0.9) * side,
                               WRNG.uniform(0.6, 1.0)))


def w_tri_poly(geom):
    """shapely (Multi)Polygon -> (verts2d, tris) via constrained Delaunay."""
    V, F = [], []
    tris = shapely.constrained_delaunay_triangles(geom)
    for t in getattr(tris, "geoms", [tris]):
        if t.is_empty: continue
        c = list(t.exterior.coords)[:3]
        o = len(V); V.extend(c); F.append([o, o + 1, o + 2])
    return V, F
