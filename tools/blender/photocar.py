"""Photoreal car builder (owner, 2026-12-06: "Let's do the cars now"; the earlier fleet_cars.py models were paused on
2026-12-01 as not good enough). Parody makes and models only (tools/pipeline/fleet_names.py), never real badges.

A car is a parameter set (SPECS): side silhouette (top / belt / bottom lines along the length), plan width, wheelbase,
tyre size, greenhouse and lamp shapes. The body is one smooth surface lofted through ~220 cross-sections (each a
resampled spline from the rocker over the shoulder and greenhouse to the roof centre), mirrored, with wheel arches cut
by booleans and black wheel-house liners behind them. Detail parts are 2D outlines (side or front / rear view)
projected onto that surface: side glass (with the body cut away behind it and a black rubber / trim ring), shut-line
grooves, lamps (clear lens over a chrome reflector), grille, badges-free trim; plus mirrors, handles, plates, wheels
(tyre with sidewall bulge and tread, alloy rim, brake disc) and a simple interior seen through the glass.
Car paint: base colour + metallic flake normal + clear coat; grime by model year.

usage: bpyenv/bin/python tools/blender/photocar.py -- MODEL OUT.glb [preview=PNG] [paint=#rrggbb] [year=2010]"""
import bpy, bmesh, math, sys, os, random
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree


# ------------------------------------------------------------------ small helpers
def lerp(a, b, t): return a + (b - a) * t
def sstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t)


def interp(pts, s):
    """piecewise-smooth interpolation through (s, v) key points (monotone cubic, no overshoot)"""
    if s <= pts[0][0]: return pts[0][1]
    if s >= pts[-1][0]: return pts[-1][1]
    for i in range(len(pts) - 1):
        (s0, v0), (s1, v1) = pts[i], pts[i + 1]
        if s0 <= s <= s1:
            t = (s - s0) / (s1 - s0)
            # tangents (finite differences, clamped for monotone pieces)
            def tan(k):
                if k <= 0: return (pts[1][1] - pts[0][1]) / (pts[1][0] - pts[0][0])
                if k >= len(pts) - 1: return (pts[-1][1] - pts[-2][1]) / (pts[-1][0] - pts[-2][0])
                d0 = (pts[k][1] - pts[k - 1][1]) / (pts[k][0] - pts[k - 1][0]); d1 = (pts[k + 1][1] - pts[k][1]) / (pts[k + 1][0] - pts[k][0])
                return 0.0 if d0 * d1 <= 0 else 2 / (1 / d0 + 1 / d1)
            m0, m1 = tan(i) * (s1 - s0), tan(i + 1) * (s1 - s0)
            h00, h10, h01, h11 = 2 * t ** 3 - 3 * t ** 2 + 1, t ** 3 - 2 * t ** 2 + t, -2 * t ** 3 + 3 * t ** 2, t ** 3 - t ** 2
            return h00 * v0 + h10 * m0 + h01 * v1 + h11 * m1
    return pts[-1][1]


def catmull(points, sub=6):
    """open Catmull-Rom through 2D points -> dense polyline"""
    out = []; P = [points[0]] + points + [points[-1]]
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(sub):
            t = k / sub; t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in range(2)))
    out.append(points[-1]); return out


def resample(poly, n):
    d = [0.0]
    for i in range(1, len(poly)): d.append(d[-1] + math.dist(poly[i - 1], poly[i]))
    if d[-1] < 1e-6: return [poly[0]] * n
    out = []; j = 0
    for k in range(n):
        t = d[-1] * k / (n - 1)
        while j < len(d) - 2 and d[j + 1] < t: j += 1
        f = (t - d[j]) / max(d[j + 1] - d[j], 1e-9)
        out.append((lerp(poly[j][0], poly[j + 1][0], f), lerp(poly[j][1], poly[j + 1][1], f)))
    return out


# ------------------------------------------------------------------ the models (parody makes, real-world segment proportions)
FACE_DEFAULT = dict(      # the Halden Fairway's face; other sedans override pieces in their spec's "face"
    grille=(-0.40, 0.555, 0.40, 0.745, 0.05), grille_mesh=(-0.37, 0.575, 0.37, 0.725, 0.035), bars=(0.608, 0.65, 0.692), bar_half=0.355,
    split_bar=None, badge=None,
    hl=[(0.43, 0.60), (0.56, 0.595), (0.70, 0.62), (0.80, 0.67), (0.855, 0.74), (0.84, 0.79), (0.70, 0.775), (0.55, 0.755), (0.44, 0.735), (0.42, 0.68)],
    proj=[(0.52, 0.69), (0.655, 0.69)], proj_r=0.029,
    drl=[(0.45, 0.735), (0.60, 0.752), (0.74, 0.765), (0.82, 0.772), (0.82, 0.760), (0.74, 0.752), (0.60, 0.74), (0.45, 0.724)],
    amber=(0.735, 0.655, 0.815, 0.69, 0.012), intake=(-0.55, 0.27, 0.55, 0.42, 0.05), fog=(0.66, 0.355, 0.045),
    tail=[(0.46, 0.82), (0.84, 0.83), (0.895, 0.88), (0.89, 0.97), (0.80, 0.99), (0.50, 0.985), (0.45, 0.94)],
    tail_white=(0.58, 0.85, 0.70, 0.90, 0.012), tail_round=None,
    tail_side=[(0.005, 0.83), (0.14, 0.86), (0.17, 0.95), (0.03, 0.985), (0.0, 0.97)],
    rear_line=0.80, rear_line_w=0.86, hood_z=0.80, trunk_z=1.005, doors=((1.73, 2.78), (2.80, 3.70)), door_z=(0.62, 0.30),
    handles=(2.60, 3.52), handle_z=0.90, rocker=(1.85, 3.75, 0.255, 0.29), fuel=(4.05, 0.86), lid=(4.3, 4.62),
    valance=(-0.78, 0.25, 0.78, 0.42, 0.05), reflector=(0.70, 0.4625), exhaust=(-0.55, 0.27))


SPECS = {
    # Halden Fairway: 2006-12 mid-size front-drive sedan style (fleet rank 9). 4.83 x 1.83 x 1.45 m, wheelbase 2.73 m,
    # 225/50R17 (tyre 0.67 m). Wedgy three-box: long hood, fast windscreen, short high deck.
    "halden_fairway": dict(
        L=4.83, W=1.83, front_oh=0.96, wb=2.73, tyre_r=0.338, rim_r=0.229, tyre_w=0.225, track_in=0.13,
        top=[(0, 0.57), (0.035, 0.67), (0.16, 0.76), (0.6, 0.84), (1.15, 0.92), (1.50, 0.975), (1.75, 1.10), (2.05, 1.32),
             (2.35, 1.435), (2.75, 1.45), (3.15, 1.43), (3.55, 1.30), (3.92, 1.10), (4.05, 1.075), (4.55, 1.07), (4.76, 1.06), (4.805, 1.035), (4.825, 0.98), (4.83, 0.93)],
        belt=[(0, 0.58), (0.3, 0.76), (1.5, 0.94), (2.4, 0.985), (3.9, 1.04), (4.6, 1.035), (4.83, 0.92)],
        bot=[(0, 0.28), (0.12, 0.20), (0.5, 0.165), (4.35, 0.165), (4.7, 0.25), (4.83, 0.34)],
        plan_p=(6.5, 11.0),            # plan superellipse exponents (front, rear): rounder nose, squarer tail
        roof_w=0.735,                 # roof edge half width as a share of the body
        cowl=1.50, deck=3.92,         # where the windscreen and the rear screen meet the body
        dlo=[(1.78, 1.00), (2.10, 1.31), (2.40, 1.395), (3.25, 1.375), (3.62, 1.17), (3.72, 1.03)],   # side glass outline (s, z), top run
        b_pillar=2.78, c_pillar_w=0.10,
    ),
    # Corvane Dutchess: 2006-13 full-size front-drive sedan style (fleet rank 2). 5.09 x 1.85 x 1.49 m, wheelbase 2.81 m,
    # 225/60R16 (tyre 0.68 m). Soft rounded three-box, long front and rear overhangs, high round tail with a decklid lip;
    # split grille (chrome-framed upper bar grille, body-colour bar with an original shield badge, lower mesh),
    # big swept headlamps, wide tail lamps each with two round elements.
    "corvane_dutchess": dict(
        L=5.09, W=1.85, front_oh=1.05, wb=2.81, tyre_r=0.338, rim_r=0.203, tyre_w=0.225, track_in=0.13,
        top=[(0, 0.62), (0.04, 0.71), (0.18, 0.79), (0.6, 0.86), (1.2, 0.92), (1.62, 0.975), (1.85, 1.12), (2.15, 1.36),
             (2.45, 1.475), (2.9, 1.49), (3.3, 1.47), (3.72, 1.32), (4.10, 1.12), (4.25, 1.105), (4.80, 1.10), (4.98, 1.085), (5.05, 1.03), (5.08, 0.97), (5.09, 0.92)],
        belt=[(0, 0.60), (0.3, 0.77), (1.6, 0.95), (2.5, 0.995), (4.1, 1.05), (4.85, 1.05), (5.09, 0.90)],
        bot=[(0, 0.30), (0.12, 0.22), (0.55, 0.175), (4.55, 0.175), (4.95, 0.26), (5.09, 0.36)],
        plan_p=(5.5, 8.5), roof_w=0.745, cowl=1.62, deck=4.10, flare=0.014, crease_dz=0.10,
        dlo=[(1.88, 1.00), (2.20, 1.33), (2.50, 1.425), (3.38, 1.41), (3.80, 1.20), (3.92, 1.04)], b_pillar=2.92,
        mirror_s=1.97, seat_f=2.55, seat_r=3.45, dash_s=1.98, plate="GLC 6031", spokes=7, twin=False, wrap=1.2,
        face=dict(
            grille=(-0.46, 0.60, 0.46, 0.76, 0.05), grille_frame_mat="chrome", grille_mesh=(-0.43, 0.62, 0.43, 0.74, 0.03), bars=(0.655, 0.705), bar_half=0.42,
            split_bar=(-0.50, 0.53, 0.50, 0.595, 0.03), badge=(0.0, 0.565, 0.055),
            hl=[(0.50, 0.62), (0.64, 0.615), (0.78, 0.64), (0.87, 0.69), (0.90, 0.76), (0.86, 0.80), (0.70, 0.79), (0.55, 0.78), (0.48, 0.73)],
            proj=[(0.60, 0.71), (0.74, 0.715)], proj_r=0.033, drl=None, amber=(0.80, 0.68, 0.875, 0.73, 0.012),
            intake=(-0.48, 0.30, 0.48, 0.48, 0.05), fog=(0.68, 0.40, 0.042),
            tail=[(0.48, 0.86), (0.86, 0.865), (0.905, 0.92), (0.90, 1.02), (0.80, 1.045), (0.52, 1.04), (0.47, 0.98)],
            tail_white=None, tail_round=None, tail_rings=[(0.60, 0.955, 0.055), (0.78, 0.955, 0.055)],
            tail_side=[(0.005, 0.87), (0.15, 0.89), (0.18, 0.99), (0.03, 1.03), (0.0, 1.01)],
            rear_line=0.84, rear_line_w=0.88, hood_z=0.81, trunk_z=1.06, doors=((1.83, 2.92), (2.94, 3.85)), door_z=(0.62, 0.30),
            handles=(2.72, 3.65), handle_z=0.92, rocker=(1.95, 3.90, 0.26, 0.295), fuel=(4.25, 0.89), lid=(4.5, 4.85),
            valance=(-0.80, 0.27, 0.80, 0.44, 0.05), reflector=(0.72, 0.49), exhaust=(-0.58, 0.28)),
    ),
    # Corvane Stockman 1500: 2007-13 full-size crew-cab pickup style, short bed (fleet rank 1). 5.84 x 2.03 x 1.88 m,
    # wheelbase 3.65 m, 265/70R17 (tyre 0.79 m). Tall flat nose, upright two-tier chrome grille with a body-height bar,
    # stacked square lamps, crew cab with a near-vertical back, separate bed with vertical tail lamps on the corners.
    "corvane_stockman": dict(
        type="pickup", L=5.84, W=2.03, front_oh=0.93, wb=3.65, tyre_r=0.392, rim_r=0.216, tyre_w=0.265, track_in=0.13,
        cab_len=3.80, bed_gap=0.05,
        top=[(0, 0.98), (0.03, 1.17), (0.10, 1.265), (0.5, 1.30), (1.1, 1.315), (1.50, 1.335), (1.72, 1.50), (2.0, 1.76), (2.25, 1.865),
             (2.6, 1.885), (3.50, 1.88), (3.70, 1.865), (3.77, 1.80), (3.80, 1.45)],
        belt=[(0, 0.97), (0.15, 1.24), (1.5, 1.30), (2.0, 1.33), (3.8, 1.345)],
        bot=[(0, 0.44), (0.12, 0.42), (0.45, 0.50), (3.8, 0.52)],
        plan_p=(9.0, 16.0), roof_w=0.82, cowl=1.50, deck=3.78, flare=0.028, crease_dz=0.16,
        dlo=[(1.80, 1.37), (2.10, 1.74), (2.32, 1.81), (3.52, 1.81), (3.66, 1.76), (3.67, 1.37)], b_pillar=2.79,
        bed=dict(top=[(0, 1.34), (1.99, 1.34)], belt=[(0, 1.30), (1.99, 1.30)], bot=[(0, 0.56), (1.99, 0.60)], plan_p=(16.0, 14.0), roof_w=0.9),
        ws_half=0.80, mirror_s=1.95, mirror_scale=1.45, mirror_tall=1.5, floor=0.66, dash_z=1.22, dash_s=1.86, seat_f=2.55, seat_r=3.35, wheel_y=0.42,
        plate_f=0.60, plate_r=0.52, details="pickup", plate="GLC 2290", lugs=6, spokes=6, twin=False, chrome_wheels=True, belt_trim="black",
    ),
    # Halden Workhorse 150: 2009-14 full-size crew-cab pickup style (fleet rank 3). 5.89 x 2.01 x 1.93 m, wheelbase
    # 3.68 m, 265/60R18 (tyre 0.79 m). Very tall upright nose, a big grille of three thick chrome bars, tall lamps with
    # a stepped lower edge, chrome bumper with a body-colour upper, stepped hood power dome, vertical tail lamps.
    "halden_workhorse": dict(
        type="pickup", L=5.89, W=2.01, front_oh=0.95, wb=3.68, tyre_r=0.394, rim_r=0.229, tyre_w=0.265, track_in=0.13,
        cab_len=3.85, bed_gap=0.05,
        top=[(0, 1.02), (0.03, 1.24), (0.09, 1.34), (0.5, 1.37), (1.1, 1.385), (1.52, 1.40), (1.74, 1.56), (2.02, 1.82), (2.28, 1.915),
             (2.6, 1.93), (3.55, 1.925), (3.74, 1.91), (3.82, 1.84), (3.85, 1.48)],
        belt=[(0, 1.01), (0.12, 1.31), (1.5, 1.36), (2.0, 1.38), (3.85, 1.395)],
        bot=[(0, 0.46), (0.12, 0.44), (0.45, 0.52), (3.85, 0.54)],
        plan_p=(10.0, 16.0), roof_w=0.82, cowl=1.52, deck=3.83, flare=0.03, crease_dz=0.17,
        dlo=[(1.82, 1.42), (2.12, 1.79), (2.34, 1.86), (3.57, 1.86), (3.71, 1.81), (3.72, 1.42)], b_pillar=2.81,
        bed=dict(top=[(0, 1.39), (1.99, 1.39)], belt=[(0, 1.35), (1.99, 1.35)], bot=[(0, 0.58), (1.99, 0.62)], plan_p=(16.0, 14.0), roof_w=0.9),
        ws_half=0.80, mirror_s=1.97, mirror_scale=1.5, mirror_tall=1.55, floor=0.70, dash_z=1.27, dash_s=1.88, seat_f=2.58, seat_r=3.38, wheel_y=0.42,
        plate_f=0.62, plate_r=0.54, details="pickup", plate="GLC 7715", lugs=6, spokes=6, twin=True, chrome_wheels=False, belt_trim="black",
        face=dict(grille=(-0.56, 0.72, 0.56, 1.25, 0.04), surround="chrome", grille_mesh=(-0.52, 0.75, 0.52, 1.22, 0.025),
                  bars=[(-0.55, 0.79, 0.55, 0.855, 0.025), (-0.55, 0.955, 0.55, 1.035, 0.03), (-0.55, 1.13, 0.55, 1.195, 0.025)], badge=(0.0, 0.995, 0.07),
                  hl=[(0.585, 0.97), (0.70, 0.90), (0.96, 0.875), (0.975, 1.25), (0.585, 1.25)],
                  cells=[(0.63, 1.10, 0.84, 1.22), (0.66, 0.96, 0.84, 1.07)], amber=(0.865, 1.06, 0.955, 1.235, 0.02),
                  bumper_z=0.61, bumper_h=0.32, tail=(0.82, 0.86, 0.99, 1.36, 0.025), tail_white=(0.85, 1.02, 0.96, 1.10, 0.012),
                  tailgate=(0.80, 0.70, 1.37), handle_z=1.25, door_handle_z=1.23, hood_z=1.31),
    ),
}


def variant(base, **kw):
    """a model year generation built from another spec: copy it and change what differs"""
    v = dict(SPECS[base]); f = dict(v.get("face", {})); f.update(kw.pop("face", {})); v.update(kw); v["face"] = f
    return v


# Halden Workhorse 150, 2004-08 (fleet rank 4): squarer, slightly lower cab, a tall chrome-framed grille with one heavy
# centre bar and a mesh inside, plain rectangular lamps, a deeper chrome bumper.
SPECS["halden_workhorse_04"] = variant("halden_workhorse", L=5.69, wb=3.53, tyre_r=0.38, rim_r=0.216, cab_len=3.75,
    top=[(0, 1.00), (0.03, 1.22), (0.09, 1.31), (0.5, 1.335), (1.1, 1.35), (1.50, 1.36), (1.72, 1.52), (2.0, 1.78), (2.25, 1.875),
         (2.6, 1.89), (3.45, 1.885), (3.64, 1.87), (3.72, 1.80), (3.75, 1.45)],
    belt=[(0, 0.99), (0.12, 1.28), (1.5, 1.33), (2.0, 1.355), (3.75, 1.37)],
    dlo=[(1.80, 1.40), (2.10, 1.75), (2.32, 1.82), (3.47, 1.82), (3.61, 1.78), (3.62, 1.40)], b_pillar=2.76, plate="GLC 3308", twin=False, chrome_wheels=True,
    bed=dict(top=[(0, 1.365), (1.89, 1.365)], belt=[(0, 1.33), (1.89, 1.33)], bot=[(0, 0.58), (1.89, 0.62)], plan_p=(16.0, 14.0), roof_w=0.9),
    face=dict(grille=(-0.55, 0.74, 0.55, 1.22, 0.06), grille_mesh=(-0.50, 0.78, 0.50, 1.18, 0.03),
              bars=[(-0.55, 0.95, 0.55, 1.04, 0.035)], badge=(0.0, 0.995, 0.075),
              hl=(0.58, 0.88, 0.95, 1.21, 0.03), cells=[(0.61, 0.99, 0.80, 1.18), (0.61, 0.90, 0.80, 0.975)], amber=(0.83, 0.90, 0.93, 1.18, 0.02),
              bumper_z=0.60, bumper_h=0.34, tail=(0.82, 0.84, 0.99, 1.33, 0.03), tailgate=(0.80, 0.69, 1.34), handle_z=1.22, door_handle_z=1.21, hood_z=1.285))

# Corvane Stockman 1500, 1999-2006 (fleet rank 5): rounder, lower nose, a two-tier grille split by a wide body-height
# chrome bar, composite lamps above amber parking lamps, a smaller chrome bumper, softer cab corners.
SPECS["corvane_stockman_99"] = variant("corvane_stockman", L=5.71, W=1.99, wb=3.65, tyre_r=0.375, rim_r=0.203, cab_len=3.72,
    top=[(0, 0.96), (0.04, 1.13), (0.14, 1.215), (0.5, 1.25), (1.1, 1.27), (1.50, 1.29), (1.74, 1.47), (2.02, 1.73), (2.28, 1.83),
         (2.6, 1.85), (3.45, 1.845), (3.64, 1.83), (3.70, 1.76), (3.72, 1.42)],
    belt=[(0, 0.95), (0.18, 1.20), (1.5, 1.26), (2.0, 1.29), (3.72, 1.31)],
    plan_p=(6.5, 14.0), flare=0.02,
    dlo=[(1.82, 1.34), (2.12, 1.71), (2.34, 1.78), (3.46, 1.78), (3.60, 1.73), (3.60, 1.34)], b_pillar=2.74, plate="GLC 1964", spokes=5,
    bed=dict(top=[(0, 1.31), (1.94, 1.31)], belt=[(0, 1.27), (1.94, 1.27)], bot=[(0, 0.55), (1.94, 0.59)], plan_p=(16.0, 12.0), roof_w=0.9),
    face=dict(grille=(-0.55, 0.76, 0.55, 1.13, 0.05), grille_mesh=(-0.51, 0.79, 0.51, 1.10, 0.03),
              bars=[(-0.62, 0.915, 0.62, 0.985, 0.025)], badge=(0.0, 0.95, 0.06),
              hl=(0.58, 0.96, 0.93, 1.14, 0.03), cells=[(0.61, 0.98, 0.76, 1.12), (0.77, 0.98, 0.90, 1.12)], amber=(0.60, 0.80, 0.92, 0.94, 0.02),
              bumper_z=0.58, bumper_h=0.27, tail=(0.83, 0.78, 0.985, 1.25, 0.03), tailgate=(0.80, 0.64, 1.28), handle_z=1.15, door_handle_z=1.15, hood_z=1.20))


# Overmark Trailhand: 2007-18 four-door off-roader style (fleet rank 6). 4.75 x 1.88 x 1.80 m, wheelbase 2.95 m,
# 255/75R17 (tyre 0.79 m). Slab-sided box, near-vertical flat windscreen, flat hood with latches, black hardtop.
SPECS["overmark_trailhand"] = dict(
    type="jeep", L=4.60, W=1.80, front_oh=0.72, wb=2.95, tyre_r=0.392, rim_r=0.216, tyre_w=0.255, track_in=0.12,
    top=[(0, 1.00), (0.015, 1.17), (0.06, 1.22), (0.8, 1.225), (1.38, 1.24), (1.43, 1.42), (1.50, 1.70), (1.56, 1.80), (1.7, 1.815),
         (4.40, 1.81), (4.55, 1.80), (4.59, 1.70), (4.60, 1.40)],
    belt=[(0, 0.98), (0.10, 1.20), (1.4, 1.235), (4.5, 1.25), (4.60, 1.22)],
    bot=[(0, 0.62), (0.08, 0.58), (0.5, 0.58), (4.3, 0.60), (4.6, 0.64)],
    plan_p=(14.0, 16.0), roof_w=0.93, cowl=1.40, deck=4.58, flare=0.0, crease_dz=0.12, ws_half=0.80, ws_nz_min=0.0, ws_curve=0.0, ws_base=0.035,
    dlo=[(1.58, 1.29), (1.60, 1.70), (1.66, 1.75), (4.30, 1.75), (4.42, 1.72), (4.43, 1.29)], b_pillar=2.62,
    grille_z=(0.70, 1.10), lamp=(0.62, 0.92, 0.085), hood_z=1.22, belt_z=1.25, hinges=(1.62, 2.64), doors=((1.60, 2.62), (2.64, 3.52)), handles=(2.45, 3.35), handle_z=1.18,
    mirror_s=1.70, mirror_scale=1.1, floor=0.78, dash_z=1.15, dash_s=1.60, seat_f=2.25, seat_r=3.15, wheel_y=0.40,
    plate_f=0.55, plate_r=0.55, details="jeep", plate="GLC 5512", lugs=5, spokes=5, twin=False, chrome_wheels=False, belt_trim="black",
    hardtop=True, spare_z=1.0)


# Swerve Grand Convoy: 2008-20 minivan style (fleet rank 7). 5.15 x 1.95 x 1.75 m, wheelbase 3.08 m, 225/65R17
# (tyre 0.72 m). A tall box: short sloping hood, long roof, near-vertical lift gate; three side windows (front door,
# sliding door, quarter), sliding-door track, a three-bar chrome grille, tall lamps up the rear pillars.
SPECS["swerve_grand_convoy"] = dict(
    L=5.15, W=1.95, front_oh=0.97, wb=3.08, tyre_r=0.36, rim_r=0.216, tyre_w=0.225, track_in=0.13,
    top=[(0, 0.66), (0.04, 0.78), (0.2, 0.90), (0.7, 1.00), (1.08, 1.06), (1.30, 1.22), (1.62, 1.52), (1.88, 1.70), (2.1, 1.745),
         (4.6, 1.75), (4.95, 1.735), (5.08, 1.70), (5.13, 1.55), (5.15, 1.05)],
    belt=[(0, 0.64), (0.3, 0.82), (1.05, 1.04), (2.2, 1.08), (4.6, 1.11), (5.15, 1.08)],
    bot=[(0, 0.30), (0.12, 0.22), (0.55, 0.18), (4.7, 0.19), (5.05, 0.28), (5.15, 0.40)],
    plan_p=(5.5, 12.0), roof_w=0.86, cowl=1.08, deck=5.16, flare=0.012, crease_dz=0.10, ws_half=0.76, ws_base=0.12, ws_curve=0.05,
    dlo=[(1.32, 1.10), (1.64, 1.50), (1.90, 1.66), (4.62, 1.67), (4.90, 1.60), (4.98, 1.14)], b_pillar=2.30, pillars=[2.30, 3.62],
    mirror_s=1.42, seat_f=2.05, seat_r=3.30, dash_s=1.40, floor=0.42, dash_z=1.00, plate="GLC 8126", spokes=5, twin=True,
    face=dict(grille=(-0.42, 0.56, 0.42, 0.78, 0.05), grille_frame_mat="chrome", grille_mesh=(-0.39, 0.58, 0.39, 0.76, 0.03),
              bars=(0.62, 0.67, 0.72), bar_half=0.38, split_bar=None, badge=(0.0, 0.67, 0.05),
              hl=[(0.45, 0.66), (0.60, 0.65), (0.76, 0.68), (0.86, 0.75), (0.90, 0.84), (0.84, 0.86), (0.66, 0.82), (0.50, 0.79), (0.44, 0.74)],
              proj=[(0.58, 0.74), (0.72, 0.76)], proj_r=0.032, drl=None, amber=(0.78, 0.76, 0.86, 0.81, 0.012),
              intake=(-0.55, 0.30, 0.55, 0.46, 0.05), fog=(0.70, 0.39, 0.04),
              tail=[(0.80, 0.98), (0.955, 1.00), (0.965, 1.58), (0.88, 1.60), (0.80, 1.52)], tail_white=(0.83, 1.10, 0.94, 1.18, 0.012), tail_side=None,
              rear_line=0.70, rear_line_w=0.90, hood_z=0.83, trunk_z=1.08, doors=((1.30, 2.28), (2.32, 3.60)), door_z=(0.60, 0.30),
              handles=(2.10, 2.45), handle_z=0.98, rocker=(1.40, 4.10, 0.27, 0.305), fuel=(4.30, 0.95), lid=(4.3, 4.6),
              valance=(-0.80, 0.28, 0.80, 0.46, 0.05), reflector=(0.74, 0.52), exhaust=(-0.60, 0.29),
              hatch=(0.78, 0.62, 1.70), slider=(3.62, 4.70, 1.06)),
)


# Bulward Haul 1500: 2009-18 full-size crew-cab pickup style (fleet rank 8). 5.82 x 2.02 x 1.96 m, wheelbase 3.57 m,
# 275/55R20 (tyre 0.81 m). Big-rig look: the hood stands well above the dropped fenders, a huge chrome-framed grille
# split into upper and lower halves by a heavy body-height bar (no crosshair), tall lamps with an inboard notch.
SPECS["bulward_haul"] = variant("corvane_stockman", L=5.82, W=2.02, front_oh=0.96, wb=3.57, tyre_r=0.405, rim_r=0.254, tyre_w=0.275, cab_len=3.80,
    top=[(0, 1.02), (0.03, 1.26), (0.10, 1.38), (0.5, 1.42), (1.1, 1.43), (1.50, 1.44), (1.72, 1.60), (2.0, 1.85), (2.25, 1.945),
         (2.6, 1.96), (3.50, 1.955), (3.70, 1.94), (3.77, 1.87), (3.80, 1.47)],
    belt=[(0, 1.00), (0.15, 1.24), (1.0, 1.29), (1.5, 1.33), (2.0, 1.37), (3.8, 1.39)],
    bot=[(0, 0.48), (0.12, 0.46), (0.45, 0.54), (3.8, 0.56)],
    plan_p=(9.0, 16.0), flare=0.035, crease_dz=0.15,
    dlo=[(1.80, 1.42), (2.10, 1.81), (2.32, 1.88), (3.52, 1.88), (3.66, 1.83), (3.67, 1.42)], b_pillar=2.78,
    bed=dict(top=[(0, 1.39), (1.99, 1.39)], belt=[(0, 1.35), (1.99, 1.35)], bot=[(0, 0.60), (1.99, 0.64)], plan_p=(16.0, 14.0), roof_w=0.9),
    floor=0.72, dash_z=1.30, plate="GLC 4480", plate_f=0.62, plate_r=0.56, spokes=6, twin=True, chrome_wheels=False,
    face=dict(grille=(-0.56, 0.70, 0.56, 1.30, 0.06), grille_mesh=(-0.51, 0.75, 0.51, 1.25, 0.03),
              bars=[(-0.56, 0.96, 0.56, 1.06, 0.03)], badge=(0.0, 1.01, 0.075),
              hl=[(0.59, 0.95), (0.97, 0.93), (0.975, 1.24), (0.70, 1.245), (0.66, 1.19), (0.59, 1.18)],
              cells=[(0.71, 1.09, 0.92, 1.21), (0.62, 0.97, 0.80, 1.08)], amber=(0.83, 0.97, 0.95, 1.10, 0.02),
              bumper_z=0.62, bumper_h=0.30, tail=(0.83, 0.86, 0.99, 1.36, 0.025), tail_white=(0.86, 1.00, 0.96, 1.08, 0.012),
              tailgate=(0.80, 0.70, 1.37), handle_z=1.26, door_handle_z=1.24, hood_z=1.36))


def scaled(base, L=None, W=None, H=None, **kw):
    """a new model from a proven body: lengths along the car scale with L, heights with H, widths with W (silhouette,
    glass, seats, and every outline in the face), then the given keys override"""
    B = SPECS[base]; kL = (L or B["L"]) / B["L"]; kW = (W or B["W"]) / B["W"]; kH = H / max(z for _, z in B["top"]) if H else 1.0
    v = dict(B); v["L"], v["W"] = B["L"] * kL, B["W"] * kW
    for k in ("top", "belt", "bot", "dlo"): v[k] = [(a * kL, b * kH) for a, b in B[k]]
    for k in ("cowl", "deck", "b_pillar", "mirror_s", "seat_f", "seat_r", "dash_s", "front_oh", "wb"):
        if k in B: v[k] = B[k] * kL
    if "pillars" in B: v["pillars"] = [q * kL for q in B["pillars"]]
    for k in ("floor", "dash_z", "plate_f", "plate_r"):
        if k in B: v[k] = B[k] * kH
    if "ws_half" in B: v["ws_half"] = B["ws_half"] * kW
    F = dict(FACE_DEFAULT); F.update(B.get("face", {})); G = {}
    for k, val in F.items():
        if val is None or isinstance(val, str): G[k] = val
        elif k in ("doors",): G[k] = tuple((a * kL, b * kL) for a, b in val)
        elif k in ("handles",): G[k] = tuple(a * kL for a in val)
        elif k == "rocker": G[k] = (val[0] * kL, val[1] * kL, val[2] * kH, val[3] * kH)
        elif k in ("fuel",): G[k] = (val[0] * kL, val[1] * kH)
        elif k == "lid": G[k] = tuple(a * kL for a in val)
        elif k == "slider": G[k] = (val[0] * kL, val[1] * kL, val[2] * kH)
        elif k in ("tail_side",): G[k] = [(a * kL, b * kH) for a, b in val]
        elif k in ("bars",): G[k] = tuple(z * kH for z in val)
        elif k in ("bar_half", "rear_line_w"): G[k] = val * kW
        elif k in ("hood_z", "trunk_z", "handle_z", "rear_line"): G[k] = val * kH
        elif k in ("door_z",): G[k] = tuple(z * kH for z in val)
        elif k in ("proj_r",): G[k] = val * min(kW, kH)
        elif k == "hatch": G[k] = (val[0] * kW, val[1] * kH, val[2] * kH)
        elif k == "slots": G[k] = (val[0], val[1] * kW)
        elif k in ("fog", "badge"): G[k] = (val[0] * kW, val[1] * kH, val[2])
        elif k in ("reflector", "exhaust"): G[k] = (val[0] * kW, val[1] * kH)
        elif isinstance(val, (tuple, list)) and val and isinstance(val[0], (tuple, list)):
            G[k] = [tuple([q[0] * kW, q[1] * kH] + [x * min(kW, kH) for x in q[2:]]) for q in val]
        elif isinstance(val, (tuple, list)) and len(val) in (4, 5):   # rounded box (u0, v0, u1, v1[, r])
            G[k] = (val[0] * kW, val[1] * kH, val[2] * kW, val[3] * kH) + tuple(val[4:])
        else: G[k] = val
    face = kw.pop("face", {}); G.update(face); v["face"] = G; v.update(kw)
    return v


# Overmark Freedom: 2002-07 compact SUV style (fleet rank 10; the 2008-12 years share it). 4.50 x 1.82 x 1.82 m,
# wheelbase 2.65 m, 235/70R16 (tyre 0.73 m). Rounded box, round lamps beside a five-slot grille, black flares, the
# spare on the swing gate. Built with the off-roader parts, but a body-colour roof.
SPECS["overmark_freedom"] = dict(
    type="jeep", L=4.42, W=1.78, front_oh=0.80, wb=2.65, tyre_r=0.365, rim_r=0.203, tyre_w=0.235, track_in=0.12,
    top=[(0, 0.86), (0.03, 1.00), (0.12, 1.08), (0.8, 1.13), (1.15, 1.16), (1.32, 1.30), (1.60, 1.58), (1.85, 1.75), (2.1, 1.80),
         (4.10, 1.79), (4.28, 1.76), (4.38, 1.66), (4.42, 1.30)],
    belt=[(0, 0.84), (0.12, 1.05), (1.15, 1.13), (2.0, 1.16), (4.3, 1.20), (4.42, 1.15)],
    bot=[(0, 0.46), (0.10, 0.42), (0.5, 0.42), (4.1, 0.44), (4.42, 0.50)],
    plan_p=(7.0, 12.0), roof_w=0.84, cowl=1.15, deck=4.40, flare=0.0, crease_dz=0.10, ws_half=0.74, ws_base=0.10, ws_curve=0.05,
    dlo=[(1.35, 1.20), (1.62, 1.55), (1.88, 1.70), (3.95, 1.70), (4.20, 1.62), (4.25, 1.22)], b_pillar=2.38, pillars=[2.38, 3.40],
    grille_z=(0.74, 1.02), lamp=(0.58, 0.95, 0.085), hood_z=1.10, belt_z=1.16, hinges=(), doors=((1.36, 2.38), (2.40, 3.38)), handles=(2.25, 3.25), handle_z=1.06,
    mirror_s=1.45, floor=0.60, dash_z=1.05, dash_s=1.45, seat_f=2.10, seat_r=3.05, wheel_y=0.38, chrome_bezel=True,
    plate_f=0.50, plate_r=0.62, details="jeep", plate="GLC 0277", lugs=5, spokes=5, twin=True, chrome_wheels=False, belt_trim="black", spare_z=1.05)

# Overmark Grand Ridgeback: 2011-21 mid-size SUV style (fleet rank 11). 4.82 x 1.94 x 1.76 m, wheelbase 2.92 m,
# 265/60R18 (tyre 0.77 m). Smooth wedge, a chrome-framed grille of six tall slots, swept lamps, a lift gate.
SPECS["overmark_grand_ridgeback"] = dict(
    L=4.82, W=1.94, front_oh=0.92, wb=2.92, tyre_r=0.385, rim_r=0.229, tyre_w=0.265, track_in=0.13,
    top=[(0, 0.80), (0.04, 0.95), (0.15, 1.04), (0.7, 1.10), (1.30, 1.15), (1.55, 1.36), (1.82, 1.62), (2.05, 1.73), (2.3, 1.765),
         (3.9, 1.745), (4.40, 1.68), (4.66, 1.55), (4.76, 1.30), (4.82, 1.06)],
    belt=[(0, 0.78), (0.2, 1.02), (1.3, 1.12), (2.2, 1.16), (4.4, 1.22), (4.82, 1.05)],
    bot=[(0, 0.40), (0.12, 0.33), (0.55, 0.30), (4.4, 0.32), (4.82, 0.48)],
    plan_p=(6.5, 9.5), roof_w=0.82, cowl=1.30, deck=4.79, flare=0.02, crease_dz=0.11, ws_half=0.76,
    dlo=[(1.58, 1.18), (1.86, 1.55), (2.10, 1.68), (3.85, 1.66), (4.30, 1.50), (4.42, 1.24)], b_pillar=2.58, pillars=[2.58, 3.65],
    mirror_s=1.68, seat_f=2.30, seat_r=3.25, dash_s=1.65, floor=0.52, dash_z=1.07, plate="GLC 9154", spokes=5, twin=True,
    face=dict(grille=(-0.40, 0.74, 0.40, 1.02, 0.04), grille_frame_mat="chrome", grille_mesh=(-0.37, 0.76, 0.37, 1.00, 0.03), bars=(), bar_half=0.36,
              slots=(6, 0.040), slot_panel="body", badge=None,
              hl=[(0.44, 0.88), (0.62, 0.87), (0.82, 0.90), (0.93, 0.97), (0.93, 1.03), (0.80, 1.03), (0.60, 1.02), (0.45, 1.00)],
              proj=[(0.62, 0.955), (0.76, 0.96)], proj_r=0.03, drl=[(0.46, 0.885), (0.62, 0.878), (0.82, 0.905), (0.82, 0.893), (0.62, 0.866), (0.46, 0.873)],
              amber=None, intake=(-0.55, 0.40, 0.55, 0.62, 0.05), fog=(0.72, 0.52, 0.045),
              tail=[(0.62, 1.10), (0.92, 1.10), (0.95, 1.20), (0.90, 1.24), (0.62, 1.22)], tail_white=(0.66, 1.13, 0.78, 1.17, 0.01), tail_side=[(0.01, 1.10), (0.20, 1.12), (0.22, 1.22), (0.02, 1.24)],
              rear_line=0.92, rear_line_w=0.90, hood_z=1.06, trunk_z=1.22, doors=((1.56, 2.58), (2.60, 3.62)), door_z=(0.70, 0.40),
              handles=(2.42, 3.45), handle_z=1.06, rocker=(1.60, 3.70, 0.36, 0.40), fuel=(4.05, 1.08), lid=(4.3, 4.6),
              valance=(-0.80, 0.36, 0.80, 0.56, 0.05), reflector=(0.75, 0.62), exhaust=(-0.62, 0.38), hatch=(0.74, 0.70, 1.62)))

# Grand Ridgeback 2005-10 (fleet rank 12): boxier, upright, round-cornered square lamps, chrome slot grille.
SPECS["overmark_grand_ridgeback_05"] = variant("overmark_grand_ridgeback", L=4.75, W=1.87, wb=2.78, tyre_r=0.37, rim_r=0.216,
    top=[(0, 0.82), (0.03, 0.98), (0.12, 1.07), (0.7, 1.12), (1.28, 1.16), (1.48, 1.34), (1.75, 1.63), (1.98, 1.74), (2.2, 1.765),
         (4.2, 1.755), (4.55, 1.72), (4.70, 1.58), (4.74, 1.30), (4.75, 1.06)],
    plan_p=(9.0, 12.0), dlo=[(1.52, 1.18), (1.78, 1.56), (2.02, 1.70), (4.15, 1.69), (4.48, 1.58), (4.55, 1.24)], b_pillar=2.50, pillars=[2.50, 3.55], plate="GLC 2116",
    face=dict(grille=(-0.40, 0.72, 0.40, 1.04, 0.05), slots=(6, 0.042), slot_panel="chrome",
              hl=(0.45, 0.86, 0.80, 1.04, 0.04), proj=[(0.55, 0.95), (0.70, 0.95)], drl=None, amber=(0.73, 0.88, 0.79, 1.02, 0.015),
              tail=[(0.70, 0.98), (0.88, 0.98), (0.90, 1.40), (0.72, 1.40)], tail_side=None, hatch=(0.68, 0.70, 1.66)))

# Bulward Haul 1500, 2002-08 (fleet rank 13): the same big-rig layout, a little smaller and older (amber lamps below).
SPECS["bulward_haul_02"] = variant("bulward_haul", L=5.70, wb=3.56, tyre_r=0.39, rim_r=0.229, plate="GLC 3047", chrome_wheels=True, twin=False,
    face=dict(hl=(0.60, 1.00, 0.96, 1.22, 0.03), cells=[(0.62, 1.03, 0.78, 1.20), (0.80, 1.03, 0.94, 1.20)], amber=(0.62, 0.93, 0.94, 0.99, 0.015)))


# Corvane Drifter: 2011-16 compact sedan style (fleet rank 14). 4.60 x 1.80 x 1.48 m, wheelbase 2.69 m, 215/60R16.
# Two-port face: a slim upper grille with a chrome bar and badge over a big lower grille; lamps sweeping into the fenders.
SPECS["corvane_drifter"] = scaled("halden_fairway", L=4.60, W=1.80, H=1.48, tyre_r=0.33, rim_r=0.203, tyre_w=0.215, plate="GLC 5730", spokes=5, twin=False,
    face=dict(grille=(-0.36, 0.64, 0.36, 0.735, 0.03), grille_mesh=(-0.34, 0.65, 0.34, 0.725, 0.02), bars=(0.688,), bar_half=0.36, badge=(0.0, 0.688, 0.05),
              split_bar=None, intake=(-0.46, 0.30, 0.46, 0.55, 0.06), fog=(0.62, 0.40, 0.04),
              hl=[(0.40, 0.64), (0.58, 0.635), (0.74, 0.66), (0.86, 0.72), (0.88, 0.80), (0.80, 0.80), (0.62, 0.77), (0.44, 0.75), (0.39, 0.70)]))

# Corvane Halcyon: 2010-17 compact crossover style (fleet rank 15). 4.77 x 1.84 x 1.76 m, wheelbase 2.86 m, 235/65R17.
SPECS["corvane_halcyon"] = scaled("overmark_grand_ridgeback", L=4.77, W=1.84, H=1.76, tyre_r=0.37, rim_r=0.216, tyre_w=0.235, plate="GLC 6658", spokes=6, twin=False,
    face=dict(slots=None, grille=(-0.36, 0.86, 0.36, 1.00, 0.03), grille_mesh=(-0.34, 0.87, 0.34, 0.99, 0.02), bars=(0.93,), bar_half=0.36, badge=(0.0, 0.93, 0.055),
              intake=(-0.50, 0.42, 0.50, 0.78, 0.06), fog=(0.66, 0.55, 0.045),
              hl=[(0.40, 0.86), (0.60, 0.85), (0.80, 0.88), (0.92, 0.96), (0.92, 1.03), (0.78, 1.03), (0.58, 1.01), (0.41, 1.00)],
              tail=[(0.60, 1.02), (0.88, 1.02), (0.92, 1.12), (0.92, 1.32), (0.80, 1.34), (0.62, 1.18)], tail_side=None))

# Halden Wayfarer: 2002-10 mid-size body-on-frame SUV style (fleet rank 16). 4.81 x 1.87 x 1.82 m, wheelbase 2.89 m.
# Upright box, a chrome two-bar grille, tall tail lamps up the D-pillars, black lower cladding.
SPECS["halden_wayfarer"] = scaled("overmark_grand_ridgeback_05", L=4.81, W=1.87, H=1.82, tyre_r=0.375, rim_r=0.216, tyre_w=0.235, plate="GLC 2941", spokes=5, twin=True,
    face=dict(slots=None, grille=(-0.40, 0.74, 0.40, 1.08, 0.05), grille_frame_mat="chrome", grille_mesh=(-0.37, 0.77, 0.37, 1.05, 0.03), bars=(0.86, 0.96), bar_half=0.39,
              badge=(0.0, 0.91, 0.06), hl=(0.44, 0.86, 0.82, 1.06, 0.03), proj=[(0.54, 0.96), (0.68, 0.96)], amber=(0.74, 0.88, 0.80, 1.04, 0.015),
              tail=[(0.74, 0.98), (0.90, 0.98), (0.91, 1.45), (0.76, 1.45)]))

# Corvane Sandbar: 2008-12 mid-size sedan style (fleet rank 17). 4.87 x 1.78 x 1.45 m, wheelbase 2.85 m, 215/55R17.
SPECS["corvane_sandbar"] = scaled("halden_fairway", L=4.87, W=1.78, H=1.45, tyre_r=0.335, rim_r=0.216, tyre_w=0.215, plate="GLC 4402", spokes=10, twin=False,
    face=dict(grille=(-0.38, 0.62, 0.38, 0.73, 0.03), grille_mesh=(-0.36, 0.63, 0.36, 0.72, 0.02), bars=(0.675,), bar_half=0.38, badge=(0.0, 0.675, 0.05),
              intake=(-0.45, 0.30, 0.45, 0.53, 0.06),
              hl=[(0.42, 0.63), (0.60, 0.625), (0.76, 0.65), (0.86, 0.70), (0.88, 0.77), (0.80, 0.78), (0.62, 0.755), (0.44, 0.74), (0.41, 0.69)],
              tail=[(0.50, 0.84), (0.86, 0.85), (0.89, 0.91), (0.87, 0.99), (0.52, 0.99)], tail_white=None,
              tail_rings=[(0.62, 0.92, 0.05), (0.77, 0.92, 0.05)]))

# Takumi Corsa: 2007-11 mid-size sedan style (fleet rank 18). 4.81 x 1.82 x 1.47 m, wheelbase 2.78 m, 215/60R16.
SPECS["takumi_corsa"] = scaled("halden_fairway", L=4.81, W=1.82, H=1.47, tyre_r=0.335, rim_r=0.203, tyre_w=0.215, plate="GLC 7703", spokes=5, twin=True,
    face=dict(grille=(-0.33, 0.58, 0.33, 0.73, 0.06), bars=(0.62, 0.655, 0.69), bar_half=0.31, badge=(0.0, 0.655, 0.045),
              intake=(-0.52, 0.28, 0.52, 0.43, 0.05),
              hl=[(0.38, 0.62), (0.56, 0.61), (0.74, 0.63), (0.86, 0.69), (0.88, 0.77), (0.78, 0.78), (0.58, 0.75), (0.40, 0.73)]))

# Kreisler 400: 2005-10 full-size rear-drive sedan style (fleet rank 19). 5.02 x 1.88 x 1.48 m, wheelbase 3.05 m,
# 225/60R18. Slab sides, a high belt and a low chopped greenhouse, a big upright chrome egg-crate grille, square lamps.
SPECS["kreisler_400"] = scaled("corvane_dutchess", L=5.02, W=1.88, H=1.48, tyre_r=0.355, rim_r=0.229, tyre_w=0.225, plate="GLC 4000", spokes=7, twin=True,
    belt=[(0, 0.66), (0.3, 0.85), (1.6, 1.02), (2.5, 1.06), (4.0, 1.10), (4.8, 1.09), (5.02, 0.95)], plan_p=(9.0, 10.0),
    face=dict(split_bar=None, badge=(0.0, 0.83, 0.05), grille=(-0.38, 0.52, 0.38, 0.82, 0.04), grille_frame_mat="chrome", grille_mesh=(-0.35, 0.54, 0.35, 0.80, 0.03),
              bars=(0.60, 0.67, 0.74), bar_half=0.35, hl=(0.44, 0.68, 0.84, 0.80, 0.025), proj=[(0.56, 0.74), (0.72, 0.74)], amber=(0.78, 0.70, 0.83, 0.78, 0.01),
              tail=[(0.54, 0.90), (0.90, 0.90), (0.92, 1.04), (0.56, 1.04)], tail_rings=None))

# Corvane Garnet: 2005-10 compact sedan style (fleet rank 20). 4.58 x 1.73 x 1.45 m, wheelbase 2.63 m, 195/65R15.
SPECS["corvane_garnet"] = scaled("halden_fairway", L=4.58, W=1.73, H=1.45, tyre_r=0.315, rim_r=0.19, tyre_w=0.195, plate="GLC 1182", spokes=5, twin=False,
    face=dict(grille=(-0.34, 0.60, 0.34, 0.70, 0.03), bars=(0.65,), bar_half=0.34, badge=(0.0, 0.65, 0.045), split_bar=None,
              intake=(-0.44, 0.30, 0.44, 0.50, 0.06), fog=None,
              hl=[(0.40, 0.62), (0.58, 0.615), (0.74, 0.64), (0.84, 0.70), (0.85, 0.76), (0.76, 0.76), (0.58, 0.735), (0.41, 0.72)],
              tail_rings=[(0.66, 0.92, 0.055)]))


# ------------------------------------------------------------------ body
def body_surface(S, M=230, N=40):
    L, W = S["L"], S["W"]; pf, pr = S["plan_p"]
    stations = [L * (1 - math.cos(math.pi * k / (M - 1))) / 2 for k in range(M)]
    rows = []
    for s in stations:
        t = (s - L / 2) / (L / 2); p = pf if t < 0 else pr
        w = (W / 2) * max(0.0, 1 - abs(t) ** p) ** (1 / p)
        top, zb = interp(S["top"], s), interp(S["bot"], s)
        belt = min(interp(S["belt"], s), top - 0.035)
        u = top - belt; g = sstep(0.03, 0.16, u)                # 0 on hood / deck, 1 along the greenhouse
        wr = w * S["roof_w"]
        zm = zb + 0.45 * (belt - zb)
        # fender flares: the lower body swells a little round each wheel (sculpted wheel arches)
        sf, sr = S["front_oh"] - S.get("s0", 0.0), S["front_oh"] + S["wb"] - S.get("s0", 0.0)
        fl = 1 + S.get("flare", 0.02) * (math.exp(-((s - sf) / 0.55) ** 2) + math.exp(-((s - sr) / 0.55) ** 2))
        zc = belt - S.get("crease_dz", 0.11)            # a character line along the side, just above the door handles
        low = [(0.0, zb), (0.80 * w, zb), (0.965 * w * fl, zb + 0.045), (w * 0.992 * fl, zb + min(0.17, 0.33 * (belt - zb))), (w * fl, zm),
               (w * 1.002 * min(fl, 1.004), zc - 0.025), (w * 0.993, zc + 0.022), (0.988 * w, belt - 0.022), (0.962 * w, belt)]
        hood = [(0.915 * w, lerp(belt, top, 0.45)), (0.62 * w, lerp(belt, top, 0.86)), (0.32 * w, lerp(belt, top, 0.97)), (0.12 * w, top - 0.002), (0.0, top)]
        gh = [(0.905 * w, belt + 0.03), (lerp(0.90 * w, wr, 0.55), belt + 0.55 * u), (wr, top - 0.045), (wr * 0.62, top - 0.008), (0.0, top)]
        up = [(lerp(a[0], b[0], g), lerp(a[1], b[1], g)) for a, b in zip(hood, gh)]
        sec = catmull(low + up, 7)      # fixed points per key segment: row j means the same feature on every section
        rows.append([(s, y, z) for y, z in sec])
    return rows


def mesh_from_rows(name, rows, front_x):
    """rows of (s, y, z) -> mirrored quad mesh, car frame: x forward (front at +front_x), y left, z up"""
    bm = bmesh.new(); M, N = len(rows), len(rows[0])
    V = [[bm.verts.new((front_x - s, y, z)) for (s, y, z) in r] for r in rows]
    for i in range(M - 1):
        for j in range(N - 1):
            q = (V[i][j], V[i + 1][j], V[i + 1][j + 1], V[i][j + 1])
            if len({v.co.to_tuple(5) for v in q}) >= 3:
                try: bm.faces.new(q)
                except ValueError: pass
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    mm = ob.modifiers.new("mirror", "MIRROR"); mm.use_axis = (False, True, False); mm.use_clip = True; mm.merge_threshold = 1e-4
    apply_all(ob)
    return ob


def apply_all(ob):
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        with bpy.context.temp_override(object=ob, active_object=ob): bpy.ops.object.modifier_apply(modifier=m.name)


def outward(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free()
    # the shell is open underneath: make sure the roof points up
    top = max(ob.data.polygons, key=lambda p: p.center.z)
    if top.normal.z < 0:
        bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.reverse_faces(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free()


def smooth(ob, angle=35):
    for p in ob.data.polygons: p.use_smooth = True
    try:
        with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], selected_editable_objects=[ob]):
            bpy.ops.object.shade_auto_smooth(angle=math.radians(angle))
    except Exception:
        pass


def liners(S, xf, xr):
    """black wheel-house liners behind the arch openings, so the hollow shell never shows"""
    R = S["tyre_r"] + 0.06; obs = []
    for x in (xf, xr):
        for sgn in (-1, 1):
            bm = bmesh.new(); segs = 48; yo, yi = sgn * (S["W"] / 2 - 0.04), sgn * (S["W"] / 2 - 0.36)
            ring = []
            for k in range(segs + 1):
                a = math.pi * (0.02 + 0.96 * k / segs)        # the upper arc only (nothing hangs below the body)
                ring.append((x + R * math.cos(a), S["tyre_r"] + 0.03 + R * math.sin(a)))
            vo = [bm.verts.new((px, yo, pz)) for px, pz in ring]; vi = [bm.verts.new((px, yi, pz)) for px, pz in ring]
            for k in range(segs): bm.faces.new((vo[k], vo[k + 1], vi[k + 1], vi[k]))
            me = bpy.data.meshes.new("liner"); bm.to_mesh(me); bm.free()
            ob = bpy.data.objects.new("liner", me); bpy.context.scene.collection.objects.link(ob); obs.append(ob)
    return obs


def cut_arches(body, S, front_x):
    """wheel openings: a boolean cylinder per axle, slightly bigger than the tyre and raised (real arch gap)"""
    xf = front_x - S["front_oh"]; xr = xf - S["wb"]; R = S["tyre_r"] + 0.055
    real_half = max(abs(v.co.y) for v in body.data.vertices)        # flares make the body a touch wider than W
    cut = []
    for x in (xf, xr):
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=R, depth=S["W"] + 0.4, location=(x, 0, S["tyre_r"] + 0.03), rotation=(math.pi / 2, 0, 0))
        c = bpy.context.active_object; cut.append(c)
        bo = body.modifiers.new("arch", "BOOLEAN"); bo.operation = "DIFFERENCE"; bo.object = c; bo.solver = "EXACT"
        apply_all(body); bpy.data.objects.remove(c)
    # the exact boolean adds the cutter's walls: drop anything outside the body sides, mark the arch walls as liner
    bm = bmesh.new(); bm.from_mesh(body.data); half = real_half
    def wall(f):          # a face of the cutter's cylinder: on the radius, facing the axle, normal across the car
        c = f.calc_center_median()
        for x in (xf, xr):
            d = Vector((c.x - x, 0, c.z - (S["tyre_r"] + 0.03)))
            if abs(d.length - R) < 0.01 and abs(f.normal.y) < 0.2: return True
        return False
    out = [f for f in bm.faces if abs(f.calc_center_median().y) > half + 0.004 or (wall(f) and abs(f.calc_center_median().y) < half - 0.34)]
    bmesh.ops.delete(bm, geom=out, context="FACES")
    for f in bm.faces:
        if wall(f): f.material_index = 1
    bm.to_mesh(body.data); bm.free()
    return xf, xr


# ------------------------------------------------------------------ glass: holes in the body, glass panes, rubber trim
def inside(poly, x, y):
    c = False; n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-12) + x1: c = not c
    return c


def ws_bottom(S, y):
    """the windscreen's lower edge: a gentle curve, further back at the sides"""
    return S["cowl"] + S.get("ws_base", 0.10) + S.get("ws_curve", 0.08) * (y / S.get("ws_half", 0.72)) ** 2


def glass_regions(body, S, front_x):
    """classify body faces: side windows (inside the daylight opening, split by the B-pillar), windscreen, rear screen,
    blacked-out pillar. Returns {region: [face indices]}"""
    me = body.data; R = {"side": [], "pillar": [], "front": [], "rear": []}
    dlo_top = S["dlo"]; s0, s1 = dlo_top[0][0], dlo_top[-1][0]
    bottom = [(s, interp(S["belt"], s) + 0.035) for s in [s1 - (s1 - s0) * k / 20 for k in range(21)]]
    poly = dlo_top + bottom
    bp = S["b_pillar"]
    for f in me.polygons:
        c = f.center; s = front_x - c.x; n = f.normal
        top = interp(S["top"], s); belt = interp(S["belt"], s)
        if c.z < belt + 0.02: continue
        if abs(n.y) > 0.45 and inside(poly, s, c.z):
            R["pillar" if any(abs(s - q) < 0.04 for q in S.get("pillars", [bp])) else "side"].append(f.index)
        elif n.x > 0.22 and ws_bottom(S, c.y) < s < dlo_top[2][0] - 0.02 and abs(n.y) < 0.5 and S.get("ws_nz_min", 0.3) < n.z < 0.93 and abs(c.y) < S.get("ws_half", 0.72):
            R["front"].append(f.index)
        elif n.x < -0.22 and dlo_top[-3][0] + 0.02 < s < S["deck"] - 0.03 and abs(n.y) < 0.55 and n.z < 0.93:
            R["rear"].append(f.index)
    return R


def split_region(body, idx, name, mat, inset=0.004, delete=True):
    """copy faces into their own object (pushed in along the normal), optionally cut them out of the body; returns the
    new object and its boundary loops (smoothed) for trim"""
    bm = bmesh.new(); bm.from_mesh(body.data); bm.faces.ensure_lookup_table()
    sel = set(idx)
    nb = bmesh.new(); vmap = {}
    for i in idx:
        f = bm.faces[i]; vs = []
        for v in f.verts:
            if v.index not in vmap: vmap[v.index] = nb.verts.new(v.co - v.normal * inset)
            vs.append(vmap[v.index])
        try: nb.faces.new(vs)
        except ValueError: pass
    loops = []
    nb.edges.ensure_lookup_table()
    bnd = [e for e in nb.edges if len(e.link_faces) == 1]
    # chain boundary edges into loops
    adj = {}
    for e in bnd:
        a, b = e.verts; adj.setdefault(a, []).append(b); adj.setdefault(b, []).append(a)
    seen = set()
    for v0 in list(adj):
        if v0 in seen: continue
        loop = [v0]; seen.add(v0); prev, cur = None, v0
        while True:
            nxt = [w for w in adj[cur] if w is not prev and w not in seen]
            if not nxt: break
            prev, cur = cur, nxt[0]; loop.append(cur); seen.add(cur)
        if len(loop) > 8: loops.append([v.co.copy() for v in loop])
    me = bpy.data.meshes.new(name); nb.to_mesh(me); nb.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    if delete:
        bmesh.ops.delete(bm, geom=[bm.faces[i] for i in idx], context="FACES")
        bm.to_mesh(body.data)
    bm.free()
    return ob, loops


def smooth_loop(pts, it=6):
    P = [p.copy() for p in pts]
    for _ in range(it):
        P = [(P[i - 1] + P[i] * 2 + P[(i + 1) % len(P)]) / 4 for i in range(len(P))]
    return P


def trim_tube(name, loops, mat, r=0.012):
    """a rubber seal / black trim around each opening: a flattened tube along the smoothed boundary"""
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 2
    for L in loops:
        P = smooth_loop(L); sp = cu.splines.new("POLY"); sp.points.add(len(P) - 1)
        for i, p in enumerate(P): sp.points[i].co = (p.x, p.y, p.z, 1)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu); bpy.context.scene.collection.objects.link(ob); cu.materials.append(mat)
    return ob


def mat_glass():
    m = bpy.data.materials.new("car_glass"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.20, 0.24, 0.23, 1); b.inputs["Roughness"].default_value = 0.0
    b.inputs["Transmission Weight"].default_value = 0.92; b.inputs["IOR"].default_value = 1.52     # light green-grey tint, sharp reflections
    return m


def mat_plain(name, rgb, rough, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    return m


# ------------------------------------------------------------------ projected detail patches (lamps, grille, shut lines)
_BVH = {}
def bvh(body):
    if body.name not in _BVH:
        bm = bmesh.new(); bm.from_mesh(body.data); _BVH[body.name] = BVHTree.FromBMesh(bm); bm.free()
    _BVH["t"] = _BVH[body.name]
    return _BVH[body.name]


def rrect(u0, v0, u1, v1, r, n=6):
    """rounded rectangle in a 2D view"""
    pts = []
    for (cu, cv, a0) in ((u1 - r, v1 - r, 0), (u0 + r, v1 - r, 90), (u0 + r, v0 + r, 180), (u1 - r, v0 + r, 270)):
        for k in range(n + 1):
            a = math.radians(a0 + 90 * k / n); pts.append((cu + r * math.cos(a), cv + r * math.sin(a)))
    return pts


WRAP = [0.75]     # how far (m) a front / rear outline may wrap round the corner; set per car in build()


def patch(body, name, poly, view, mat, off=0.002, res=0.008, bulge=0.0, mirror=False):
    """a 2D outline in a view ('front': (y, z) seen from +x; 'rear': (y, z) from -x; 'side': (x, z) from +y) laid onto
    the body surface. The outline itself (resampled) plus a grid of points inside it are triangulated (Delaunay), so
    the edge follows the outline exactly; every point is dropped onto the body along the view and lifted off it by
    off (+ bulge towards the middle, for lenses). mirror: also the copy on the other side (y -> -y)"""
    from scipy.spatial import Delaunay
    T = bvh(body)
    ring = resample(list(poly) + [poly[0]], max(12, int(sum(math.dist(poly[k - 1], poly[k]) for k in range(len(poly))) / (res * 0.7))))[:-1]
    us = [p[0] for p in ring]; vs = [p[1] for p in ring]
    cu, cv = (max(us) + min(us)) / 2, (max(vs) + min(vs)) / 2; ru, rv = (max(us) - min(us)) / 2, (max(vs) - min(vs)) / 2
    pts = list(ring)
    nu, nv = max(2, int(2 * ru / res)), max(2, int(2 * rv / res))
    for i in range(1, nu):
        for j in range(1, nv):
            u, v = min(us) + 2 * ru * i / nu, min(vs) + 2 * rv * j / nv
            if inside(ring, u, v) and min(math.dist((u, v), q) for q in ring[::3]) > res * 0.6: pts.append((u, v))
    tri = Delaunay(pts).simplices
    obs = []
    for side in ((1, -1) if mirror else (1,)):
        bm = bmesh.new(); V = []
        if view in ("front", "rear"):       # an outline may wrap round a corner, but never smear far along the body side
            xs = []
            for (u, v) in pts:
                h = T.ray_cast(Vector((5 if view == "front" else -5, u * side, v)), Vector((-1 if view == "front" else 1, 0, 0)))[0]
                if h is not None: xs.append(h.x)
            xlim = (max(xs) - WRAP[0]) if view == "front" and xs else (min(xs) + WRAP[0]) if xs else None
        for (u, v) in pts:
            if view == "front": o, d = Vector((5, u * side, v)), Vector((-1, 0, 0))
            elif view == "rear": o, d = Vector((-5, u * side, v)), Vector((1, 0, 0))
            elif view == "top": o, d = Vector((u, v * side, 4)), Vector((0, 0, -1))
            else: o, d = Vector((u, 3 * side, v)), Vector((0, -side, 0))
            hit, nrm, _, _ = T.ray_cast(o, d)
            # only the near surface counts: a ray that slips past an edge must not land on the far side
            if hit is None or (view == "side" and hit.y * side < 0.1) or (view == "front" and hit.x < 0) or (view == "rear" and hit.x > 0):
                V.append(None); continue
            if view in ("front", "rear") and xlim is not None and ((view == "front" and hit.x < xlim) or (view == "rear" and hit.x > xlim)):
                V.append(None); continue
            b = bulge * max(0.0, 1 - ((u - cu) / max(ru, 1e-3)) ** 2) * max(0.0, 1 - ((v - cv) / max(rv, 1e-3)) ** 2)
            V.append(bm.verts.new(hit + nrm * (off + b)))
        for a, b_, c in tri:
            ctr = ((pts[a][0] + pts[b_][0] + pts[c][0]) / 3, (pts[a][1] + pts[b_][1] + pts[c][1]) / 3)
            if V[a] and V[b_] and V[c] and inside(ring, *ctr):
                try: bm.faces.new((V[a], V[b_], V[c]))
                except ValueError: pass
        loose = [v for v in bm.verts if not v.link_faces]; bmesh.ops.delete(bm, geom=loose, context="VERTS")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); me.materials.append(mat)
        for pp in me.polygons: pp.use_smooth = True
        obs.append(ob)
    return obs


def line_patch(body, name, pts, view, mat, w=0.004, off=0.0015, mirror=False):
    """a thin groove / shut line along a 2D polyline in a view (a closed outline is drawn as open pieces, so it is
    never filled in)"""
    if len(pts) > 3 and math.dist(pts[0], pts[-1]) < 1e-6:
        n = len(pts) - 1; k = max(2, n // 4); out = []
        for a in range(0, n, k): out += line_patch(body, name, pts[a:min(n, a + k) + 1], view, mat, w, off, mirror)
        return out
    poly = []
    L = len(pts)
    left, right = [], []
    for i in range(L):
        a, b = pts[max(0, i - 1)], pts[min(L - 1, i + 1)]
        du, dv = b[0] - a[0], b[1] - a[1]; n = math.hypot(du, dv) or 1
        left.append((pts[i][0] - dv / n * w / 2, pts[i][1] + du / n * w / 2)); right.append((pts[i][0] + dv / n * w / 2, pts[i][1] - du / n * w / 2))
    return patch(body, name, left + right[::-1], view, mat, off=off, res=w / 2.2, mirror=mirror)


def mat_lens(rgb=(0.95, 0.95, 0.95), tint=0.0):
    m = bpy.data.materials.new("lens"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = 0.02
    b.inputs["Transmission Weight"].default_value = 1.0 - tint; b.inputs["IOR"].default_value = 1.49
    return m


def cowl_wipers(body, S, front_x, TEX, BLK):
    sx = lambda sd: front_x - sd
    # cowl: black plastic grille strip along the base of the windscreen, two wiper arms parked on the glass
    cs = S["cowl"]
    T = bvh(body)
    hw_ = S.get("ws_half", 0.72) - 0.06
    ys = [-hw_ + 2 * hw_ * k / 30 for k in range(31)]
    poly = [(sx(ws_bottom(S, y) - S.get("cowl_d", 0.13)), y) for y in ys]     # cowl_d: plan depth (short on a steep van windscreen) + [(sx(ws_bottom(S, y) - 0.006), y) for y in reversed(ys)]
    patch(body, "cowl", poly, "top", TEX, off=0.006, res=0.012)
    gfront = bpy.data.objects.get("glass_front")
    if gfront is not None:
        bmg = bmesh.new(); bmg.from_mesh(gfront.data); TG = BVHTree.FromBMesh(bmg); bmg.free()
    else:
        TG = T
    T_body = T; T = TG
    kw_ = S.get("ws_half", 0.72) / 0.72
    for yy0, yy1 in ((-0.62 * kw_, 0.02), (0.02, 0.66 * kw_)):     # wiper arms resting along the bottom of the glass
        pts = []
        for k in range(12):
            yy = lerp(yy0, yy1, k / 11); hit, nrm, _, _ = T.ray_cast(Vector((sx(ws_bottom(S, yy) + 0.05 + 0.10 * k / 11), yy, 3.0)), Vector((0, 0, -1)))
            if hit: pts.append(hit + nrm * 0.008)
        if len(pts) > 2:
            cu = bpy.data.curves.new("wiper", "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = 0.005; sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
            for i2, p2 in enumerate(pts): sp.points[i2].co = (p2.x, p2.y, p2.z, 1)
            wo = bpy.data.objects.new("wiper", cu); bpy.context.scene.collection.objects.link(wo); cu.materials.append(BLK)
    T = T_body


def front_rear(body, S, front_x):
    """sedan face and tail from the spec's "face" (Halden Fairway defaults): grille (bars or a split grille with a body
    bar and badge), headlamps (housing, reflector rings, projectors, light strip, amber, clear lens), lower intake with
    fogs; tail lamps (or round twin lamps), bumper seams, shut lines, handles, rocker, valance, reflectors, exhaust"""
    F = dict(FACE_DEFAULT); F.update(S.get("face", {})); sx = lambda sd: front_x - sd
    BLK = mat_plain("trim_black", (0.012, 0.012, 0.013), 0.35); TEX = mat_plain("plastic_textured", (0.02, 0.02, 0.022), 0.75)
    CHR = mat_plain("chrome_trim", (0.9, 0.9, 0.92), 0.05, metal=1.0); GAP = mat_plain("shut_line", (0.005, 0.005, 0.005), 0.9)
    LENS = mat_lens(); RED = mat_lens((0.75, 0.015, 0.01), tint=0.35); AMB = mat_lens((0.9, 0.5, 0.05), tint=0.4)
    BOWL = mat_plain("lamp_bowl", (0.8, 0.8, 0.82), 0.12, metal=1.0)
    HON = mat_plain("honeycomb", (0.015, 0.015, 0.016), 0.5)
    nt = HON.node_tree; vo = nt.nodes.new("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = 90
    tcn = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tcn.outputs["Object"], vo.inputs["Vector"])
    bpn = nt.nodes.new("ShaderNodeBump"); bpn.inputs["Strength"].default_value = 0.9; bpn.invert = True
    nt.links.new(vo.outputs["Distance"], bpn.inputs["Height"]); nt.links.new(bpn.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    circ = lambda yc, zc, r, n=28: [(yc + r * math.cos(a), zc + r * math.sin(a)) for a in [2 * math.pi * k / n for k in range(n)]]
    # grille
    shp = lambda q: rrect(*q) if not isinstance(q[0], (tuple, list)) else list(q)
    gframe = shp(F["grille"])
    if F["grille_mesh"] is None:        # an outline grille: the mesh is the outline inset by a thin surround
        us = [q[0] for q in gframe]; vs = [q[1] for q in gframe]; cu, cv = (max(us) + min(us)) / 2, (max(vs) + min(vs)) / 2
        t = F.get("surround_w", 0.014); ku, kv = 1 - 2 * t / (max(us) - min(us)), 1 - 2 * t / (max(vs) - min(vs))
        gmesh = [(cu + (u - cu) * ku, cv + (v - cv) * kv) for u, v in gframe]
    else: gmesh = shp(F["grille_mesh"])
    def half_at(poly, z):               # how far the grille reaches sideways at height z (so bars stop at its edge)
        xs = [poly[k - 1][0] + (z - poly[k - 1][1]) * (poly[k][0] - poly[k - 1][0]) / (poly[k][1] - poly[k - 1][1])
              for k in range(len(poly)) if (poly[k - 1][1] - z) * (poly[k][1] - z) < 0]
        return max(xs) if xs else 0.0
    patch(body, "grille_frame", gframe, "front", F.get("grille_frame_mat") == "chrome" and CHR or BLK, off=0.004)
    patch(body, "grille_mesh", gmesh, "front", HON, off=0.006)
    for zc in F["bars"]:
        bh = F["bar_half"] if F["grille_mesh"] is not None else half_at(gmesh, zc) - 0.012
        if bh > 0.05: patch(body, "grille_bar", rrect(-bh, zc - 0.0075, bh, zc + 0.0075, 0.006), "front", CHR, off=0.012, bulge=0.003)
    if F.get("slots"):           # vertical slots (an original count: never seven) in a body-colour or chrome panel
        n, sw = F["slots"]; g0, gz0, g1, gz1, _ = F["grille_mesh"]
        patch(body, "slot_panel", rrect(*F["grille_mesh"]), "front", CHR if F.get("slot_panel") == "chrome" else body.data.materials[0], off=0.008)
        for k in range(n):
            yc = g0 + (g1 - g0) * (k + 0.5) / n
            patch(body, "grille_slot", rrect(yc - sw / 2, gz0 + 0.02, yc + sw / 2, gz1 - 0.02, min(sw / 2, 0.03)), "front", HON, off=0.011)
    if F["split_bar"]:          # a body-colour bar splitting the grille, carrying a plain original badge
        u0, v0, u1, v1, r = F["split_bar"]
        patch(body, "split_bar", rrect(u0, v0, u1, v1, r), "front", body.data.materials[0], off=0.010, bulge=0.004)
    if F["badge"]:
        bu, bv, bw = F["badge"]
        patch(body, "badge", [(bu - bw, bv + bw * 0.45), (bu + bw, bv + bw * 0.45), (bu + bw * 1.1, bv), (bu, bv - bw * 0.6), (bu - bw * 1.1, bv)], "front",
              mat_plain("badge", (0.25, 0.26, 0.28), 0.12, metal=1.0), off=0.016, bulge=0.003)
    # headlamps (an outline, or a rounded box (u0, v0, u1, v1, r))
    asp = lambda q: rrect(*q) if not isinstance(q[0], (tuple, list)) else q
    hl = asp(F["hl"]); F["tail"] = asp(F["tail"])
    HOUS = mat_plain("lamp_housing", (0.05, 0.05, 0.055), 0.35, metal=0.6)
    patch(body, "headlamp_housing", hl, "front", HOUS, off=0.002, mirror=True)
    PROJ = mat_plain("projector_lens", (0.02, 0.022, 0.025), 0.03); PROJ.node_tree.nodes["Principled BSDF"].inputs["Coat Weight"].default_value = 1.0
    for yc, zc in F["proj"]:
        patch(body, "reflector_ring", circ(yc, zc, F["proj_r"] * 1.6), "front", BOWL, off=0.0035, bulge=0.002, mirror=True)
        patch(body, "projector", circ(yc, zc, F["proj_r"]), "front", PROJ, off=0.006, bulge=0.006, mirror=True)
    if F["drl"]: patch(body, "drl_strip", F["drl"], "front", BOWL, off=0.004, mirror=True)
    if F["amber"]: patch(body, "turn_amber", rrect(*F["amber"]), "front", AMB, off=0.0045, mirror=True)
    patch(body, "headlamp_lens", hl, "front", LENS, off=0.011, bulge=0.008, mirror=True)
    # lower intake with fogs
    if F["intake"]: patch(body, "lower_intake", rrect(*F["intake"]), "front", HON, off=0.004)
    if F["fog"]:
        fy, fz, fr = F["fog"]
        patch(body, "fog_bezel", circ(fy, fz, fr * 1.4), "front", BLK, off=0.004, mirror=True)
        patch(body, "fog_bowl", circ(fy, fz, fr), "front", BOWL, off=0.005, mirror=True)
        patch(body, "fog_lens", circ(fy, fz, fr), "front", LENS, off=0.007, bulge=0.004, mirror=True)
    # tail lamps
    if F["tail_round"]:          # twin round lamps (a big-sedan signature)
        for yc, zc, r in F["tail_round"]:
            patch(body, "tail_bowl", circ(yc, zc, r * 1.12), "rear", BOWL, off=0.002, mirror=True)
            patch(body, "tail_red", circ(yc, zc, r), "rear", RED, off=0.009, bulge=0.006, mirror=True)
            patch(body, "tail_ring", circ(yc, zc, r * 0.45), "rear", BOWL, off=0.010, mirror=True)
    else:
        patch(body, "tail_bowl", F["tail"], "rear", BOWL, off=0.002, mirror=True)
        patch(body, "tail_red", F["tail"], "rear", RED, off=0.008, bulge=0.004, mirror=True)
        if F["tail_white"]: patch(body, "tail_white", rrect(*F["tail_white"]), "rear", LENS, off=0.0075, mirror=True)
        for yc, zc, r in F.get("tail_rings") or []:      # round elements inside the lamp: a chrome ring round a deeper red disc
            patch(body, "tail_ring", circ(yc, zc, r), "rear", BOWL, off=0.0045, mirror=True)
            patch(body, "tail_core", circ(yc, zc, r * 0.78), "rear", mat_lens((0.5, 0.01, 0.01), tint=0.6), off=0.0055, mirror=True)
    Lb = S["L"]
    if F["tail_side"]: patch(body, "tail_side", [(-Lb / 2 + u, v) for u, v in F["tail_side"]], "side", RED, off=0.005, mirror=True)
    rz, rw = F["rear_line"], F["rear_line_w"]
    line_patch(body, "rear_bumper_line", [(-rw, rz), (-0.4, rz + 0.005), (0.0, rz + 0.006), (0.4, rz + 0.005), (rw, rz)], "rear", GAP, w=0.0035)
    line_patch(body, "rear_bumper_side", [(-Lb / 2 + 0.01, rz), (-Lb / 2 + 0.30, rz - 0.01), (-Lb / 2 + 0.55, rz - 0.10)], "side", GAP, w=0.0035, mirror=True)
    cowl_wipers(body, S, front_x, TEX, BLK)
    patch(body, "rear_valance", rrect(*F["valance"]), "rear", TEX, off=0.003)
    ry, rzz = F["reflector"]
    patch(body, "reflector", rrect(ry - 0.06, rzz - 0.0125, ry + 0.06, rzz + 0.0125, 0.01), "rear", RED, off=0.004, mirror=True)
    ey, ez = F["exhaust"]
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.038, depth=0.12, location=(-S["L"] / 2 + 0.03, ey, ez), rotation=(0, math.pi / 2, 0))
    ex = bpy.context.active_object; ex.name = "exhaust"; ex.data.materials.append(CHR)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.03, depth=0.125, location=(-S["L"] / 2 + 0.03, ey, ez), rotation=(0, math.pi / 2, 0))
    ei = bpy.context.active_object; ei.name = "exhaust_in"; ei.data.materials.append(BLK)
    # shut lines
    hz = F["hood_z"]; W2 = S["W"] / 2
    line_patch(body, "hood_line", [(-0.70, hz - 0.01), (-0.35, hz), (0.0, hz + 0.005), (0.35, hz), (0.70, hz - 0.01)], "front", GAP)
    tz = F["trunk_z"]
    if F.get("hatch"):           # a lift gate: its outline on the back instead of a trunk lid
        hw_, hz0, hz1 = F["hatch"]
        line_patch(body, "hatch_line", [(-hw_, hz0), (-hw_ - 0.01, hz1), (hw_ + 0.01, hz1), (hw_, hz0), (-hw_, hz0)], "rear", GAP)
        if F.get("barn"):        # two swing-out back doors: a centre split and a handle each side of it
            line_patch(body, "barn_split", [(0.0, hz0), (0.0, hz1)], "rear", GAP)
            for hy in (-0.09, 0.09): patch(body, "barn_handle", rrect(hy - 0.025, hz0 + 0.45, hy + 0.025, hz0 + 0.60, 0.01), "rear", CHR, off=0.006, bulge=0.003)
        else: patch(body, "hatch_handle", rrect(-0.12, hz0 + 0.12, 0.12, hz0 + 0.16, 0.012), "rear", CHR, off=0.006, bulge=0.004)
    else:
        line_patch(body, "trunk_line", [(-0.66, tz), (0.0, tz + 0.005), (0.66, tz)], "rear", GAP)
    dm, db = F["door_z"]
    for d0, d1 in F["doors"]:
        doors = [(sx(d0), interp(S["belt"], d0) + 0.01), (sx(d0) - 0.01, dm), (sx(d0) + 0.03, db), (sx(d1) - 0.02, db - 0.01), (sx(d1), dm), (sx(d1) + 0.01, interp(S["belt"], d1) + 0.01)]
        line_patch(body, "door_line", doors, "side", GAP, mirror=True)
    hood = [(sx(0.30), W2 - 0.10)] + [(sx(d), W2 - 0.085) for d in (0.6, 1.0, 1.3, S["cowl"] - 0.04)]
    line_patch(body, "hood_side_line", hood, "top", GAP, w=0.0035, mirror=True)
    if not F.get("hatch"):
        deck0 = S["deck"] + 0.06; l0, l1 = F["lid"]
        lid = [(sx(deck0), W2 - 0.11), (sx(l0), W2 - 0.10), (sx(l1), W2 - 0.10), (sx(S["L"] - 0.012), W2 - 0.16)]
        line_patch(body, "trunk_side_line", lid, "top", GAP, w=0.0035, mirror=True)
        line_patch(body, "trunk_front_line", [(sx(deck0), -(W2 - 0.11)), (sx(deck0 - 0.004), 0.0), (sx(deck0), W2 - 0.11)], "top", GAP, w=0.0035)
    if F.get("slider"):          # sliding-door track along the rear quarter, under the back side window
        t0, t1, tz_ = F["slider"]
        line_patch(body, "slider_track", [(sx(t0), tz_), (sx(t1), tz_ + 0.005)], "side", BLK, w=0.012, off=0.004, mirror=True)
    fs, fz = F["fuel"]
    line_patch(body, "fuel_door", [(sx(fs) + 0.08 * math.cos(a), fz + 0.08 * math.sin(a)) for a in [2 * math.pi * k / 24 for k in range(25)]], "side", GAP, w=0.003)
    hz2 = F["handle_z"]
    for d in F["handles"]:
        patch(body, "handle", rrect(sx(d) - 0.075, hz2 - 0.015, sx(d) + 0.075, hz2 + 0.015, 0.012), "side", CHR, off=0.008, bulge=0.006, mirror=True)
    r0, r1, rz0, rz1 = F["rocker"]
    patch(body, "rocker", [(sx(r0), rz0), (sx(r1), rz0), (sx(r1), rz1), (sx(r0), rz1)], "side", TEX, off=0.003, mirror=True)


def jeep_details(body, S, front_x):
    """Overmark Trailhand: a flat body-colour grille panel with five tall slots (an original count) and round lamps
    beside them, black flared fenders standing off the body, a steel bumper with tow hooks, hood latches, exposed door
    hinges, tube steps, a black hardtop, square tail lamps and the spare wheel on the tailgate"""
    sx = lambda sd: front_x - sd; W2 = S["W"] / 2; L = S["L"]
    BLK = mat_plain("trim_black", (0.012, 0.012, 0.013), 0.35); TEX = mat_plain("plastic_textured", (0.025, 0.025, 0.027), 0.8)
    CHR = mat_plain("chrome_trim", (0.9, 0.9, 0.92), 0.05, metal=1.0); GAP = mat_plain("shut_line", (0.005, 0.005, 0.005), 0.9)
    LENS = mat_lens(); RED = mat_lens((0.75, 0.015, 0.01), tint=0.35); AMB = mat_lens((0.9, 0.5, 0.05), tint=0.4)
    BOWL = mat_plain("lamp_bowl", (0.8, 0.8, 0.82), 0.12, metal=1.0); STEEL = mat_plain("steel_black", (0.02, 0.02, 0.022), 0.55, metal=0.4)
    circ = lambda yc, zc, r, n=32: [(yc + r * math.cos(a), zc + r * math.sin(a)) for a in [2 * math.pi * k / n for k in range(n)]]
    gz0, gz1 = S["grille_z"]
    for k in range(5):                      # five tall slots
        yc = (k - 2) * 0.115
        patch(body, "grille_slot", rrect(yc - 0.042, gz0, yc + 0.042, gz1, 0.035), "front", TEX, off=0.003)
    hy, hz, hr = S["lamp"]
    patch(body, "lamp_bezel", circ(hy, hz, hr * 1.25), "front", CHR if S.get("chrome_bezel") else BLK, off=0.004, bulge=0.004, mirror=True)
    patch(body, "lamp_bowl", circ(hy, hz, hr), "front", BOWL, off=0.006, bulge=0.008, mirror=True)
    patch(body, "lamp_lens", circ(hy, hz, hr), "front", LENS, off=0.012, bulge=0.014, mirror=True)
    patch(body, "parking_amber", circ(0.42, gz0 + 0.04, 0.03, 20), "front", AMB, off=0.004, mirror=True)
    # fender flares: black bands standing off the body round each wheel, with a downward lip
    xf = front_x - S["front_oh"]; xr = xf - S["wb"]; R = S["tyre_r"] + 0.07
    for x in (xf, xr):
        for sgn in (1, -1):
            bm = bmesh.new(); segs = 40; rows = []
            for k in range(segs + 1):
                a = math.pi * (0.0 + 1.0 * k / segs); ca, sa = math.cos(a), math.sin(a)
                ring = []
                for rr_, yy in ((R, W2 - 0.06), (R, W2 + 0.09), (R + 0.13, W2 + 0.11), (R + 0.16, W2 - 0.01)):
                    ring.append(bm.verts.new((x + rr_ * ca, sgn * yy, S["tyre_r"] + 0.05 + rr_ * sa)))
                rows.append(ring)
            for k in range(segs):
                for j in range(3): bm.faces.new((rows[k][j], rows[k + 1][j], rows[k + 1][j + 1], rows[k][j + 1]))
            me = bpy.data.meshes.new("flare"); bm.to_mesh(me); bm.free(); ob = bpy.data.objects.new("fender_flare", me)
            bpy.context.scene.collection.objects.link(ob); me.materials.append(TEX)
            for pp in me.polygons: pp.use_smooth = True
    # steel bumpers, tow hooks, tube steps
    box("front_bumper", (front_x + 0.05, 0, 0.55), (0.24, S["W"] - 0.05, 0.20), STEEL, bevel=0.02, sub=1)
    box("rear_bumper", (-L / 2 - 0.02, 0, 0.55), (0.20, S["W"] - 0.25, 0.18), STEEL, bevel=0.02, sub=1)
    for sgn in (1, -1):
        box("tow_hook", (front_x + 0.18, sgn * 0.48, 0.55), (0.08, 0.035, 0.10), mat_plain("tow_red", (0.5, 0.04, 0.03), 0.4), bevel=0.01, sub=0)
        box("step_tube", (front_x - S["front_oh"] - S["wb"] / 2, sgn * (W2 + 0.03), 0.44), (S["wb"] - 0.95, 0.07, 0.06), STEEL, bevel=0.03, sub=2)
        box("hood_latch", (sx(S["cowl"] - 0.25), sgn * (W2 - 0.02), S["hood_z"] - 0.02), (0.05, 0.03, 0.09), BLK, bevel=0.01, sub=1)
        for d in S["hinges"]:
            box("door_hinge", (sx(d), sgn * (W2 + 0.005), 1.0), (0.07, 0.02, 0.05), BLK, bevel=0.005, sub=0)
            box("door_hinge", (sx(d), sgn * (W2 + 0.005), 0.70), (0.07, 0.02, 0.05), BLK, bevel=0.005, sub=0)
    # doors, handles
    for d0, d1 in S["doors"]:
        line_patch(body, "door_line", [(sx(d0), S["belt_z"] + 0.02), (sx(d0), 0.62), (sx(d1), 0.62), (sx(d1), S["belt_z"] + 0.02)], "side", GAP, mirror=True)
    for d in S["handles"]:
        patch(body, "handle", rrect(sx(d) - 0.07, S["handle_z"] - 0.02, sx(d) + 0.07, S["handle_z"] + 0.02, 0.012), "side", BLK, off=0.008, bulge=0.005, mirror=True)
    # square tail lamps on the rear corners, tailgate seam
    patch(body, "tail_red", rrect(0.78, 0.70, 0.92, 0.95, 0.015), "rear", RED, off=0.008, bulge=0.004, mirror=True)
    patch(body, "tail_white", rrect(0.80, 0.72, 0.90, 0.78, 0.01), "rear", LENS, off=0.0095, mirror=True)
    line_patch(body, "tailgate_line", [(-0.72, 0.62), (-0.72, S["belt_z"] + 0.03), (0.70, S["belt_z"] + 0.03), (0.70, 0.62), (-0.72, 0.62)], "rear", GAP)
    # the spare wheel on the tailgate
    M = wheel_mats(S); spare = wheel(S, M); spare.name = "spare_wheel"
    spare.location = (-L / 2 - S["tyre_w"] / 2 - 0.06, 0.0, S.get("spare_z", 1.0)); spare.rotation_euler = (0, 0, math.pi / 2)
    cowl_wipers(body, S, front_x, TEX, BLK)


PICKUP_FACE_DEFAULT = dict(     # the Corvane Stockman 1500's face (2007-13 style)
    grille=(-0.58, 0.74, 0.58, 1.19, 0.05), surround="chrome", grille_mesh=(-0.535, 0.78, 0.535, 1.15, 0.03),
    bars=[(-0.60, 0.925, 0.60, 1.005, 0.02)], badge=(0.0, 0.965, 0.055),
    hl=(0.60, 0.83, 0.96, 1.18, 0.035), cells=[(0.63, 0.995, 0.82, 1.15), (0.63, 0.855, 0.82, 0.98)], amber=(0.845, 0.86, 0.94, 1.15, 0.02),
    bumper_z=0.60, bumper_h=0.30, tail=(0.80, 0.80, 0.985, 1.30, 0.025), tail_white=(0.83, 0.96, 0.95, 1.05, 0.012),
    tailgate=(0.78, 0.66, 1.31), handle_z=1.19, door_handle_z=1.19, hood_z=1.258)


# ------------------------------------------------------------------ fleet ranks 21-100 (owner 2026-12-07: "Cap at 100 but make variety of those ones")
def _sface(F, kL, kW, kH):
    """scale every outline in a face: u (across) with W, z (up) with H, s (along) with L"""
    G = {}
    for k, val in F.items():
        if val is None or isinstance(val, (str, bool)): G[k] = val
        elif k == "doors": G[k] = tuple((a * kL, b * kL) for a, b in val)
        elif k in ("handles", "lid"): G[k] = tuple(a * kL for a in val)
        elif k == "rocker": G[k] = (val[0] * kL, val[1] * kL, val[2] * kH, val[3] * kH)
        elif k == "fuel": G[k] = (val[0] * kL, val[1] * kH)
        elif k == "slider": G[k] = (val[0] * kL, val[1] * kL, val[2] * kH)
        elif k == "tail_side": G[k] = [(a * kL, b * kH) for a, b in val]
        elif k == "bars" and val and not isinstance(val[0], (tuple, list)): G[k] = tuple(z * kH for z in val)
        elif k in ("bar_half", "rear_line_w"): G[k] = val * kW
        elif isinstance(val, (int, float)) and (k.endswith("_z") or k.endswith("_h") or k == "rear_line"): G[k] = val * kH
        elif k == "door_z": G[k] = tuple(z * kH for z in val)
        elif k == "proj_r": G[k] = val * min(kW, kH)
        elif k == "hatch": G[k] = (val[0] * kW, val[1] * kH, val[2] * kH)
        elif k == "tailgate": G[k] = (val[0] * kW, val[1] * kH, val[2] * kH)
        elif k == "slots": G[k] = (val[0], val[1] * kW)
        elif isinstance(val, (tuple, list)) and val and isinstance(val[0], (tuple, list)):
            G[k] = [(q[0] * kW, q[1] * kH, q[2] * kW, q[3] * kH) + tuple(q[4:]) if len(q) in (4, 5)
                    else tuple([q[0] * kW, q[1] * kH] + [x * min(kW, kH) for x in q[2:]]) for q in val]
        elif isinstance(val, (tuple, list)) and len(val) in (4, 5): G[k] = (val[0] * kW, val[1] * kH, val[2] * kW, val[3] * kH) + tuple(val[4:])
        elif isinstance(val, (tuple, list)) and len(val) in (2, 3): G[k] = (val[0] * kW, val[1] * kH) + tuple(x * min(kW, kH) for x in val[2:])
        else: G[k] = val
    return G


def rescale(base, L=None, W=None, H=None, kit=(), **kw):
    """scaled() for every kind of body (sedan, SUV, pickup, off-roader): a proven body resized to a new model's length,
    width and height. kit: face dicts in the BASE car's coordinates (merged, then scaled with the body); face=: final values"""
    B = SPECS[base]; kL = (L or B["L"]) / B["L"]; kW = (W or B["W"]) / B["W"]; kH = H / max(z for _, z in B["top"]) if H else 1.0
    v = dict(B); v["L"], v["W"] = B["L"] * kL, B["W"] * kW
    for k in ("top", "belt", "bot", "dlo"): v[k] = [(a * kL, b * kH) for a, b in B[k]]
    for k in ("cowl", "deck", "b_pillar", "mirror_s", "seat_f", "seat_r", "dash_s", "front_oh", "wb", "cab_len", "bed_gap"):
        if k in B: v[k] = B[k] * kL
    for k in ("pillars", "hinges", "handles"):
        if k in B: v[k] = tuple(q * kL for q in B[k])
    if "doors" in B: v["doors"] = tuple((a * kL, b * kL) for a, b in B["doors"])
    for k in ("floor", "dash_z", "plate_f", "plate_r", "hood_z", "belt_z", "handle_z", "spare_z"):
        if k in B: v[k] = B[k] * kH
    if "grille_z" in B: v["grille_z"] = tuple(z * kH for z in B["grille_z"])
    if "lamp" in B: v["lamp"] = (B["lamp"][0] * kW, B["lamp"][1] * kH, B["lamp"][2] * min(kW, kH))
    if "ws_half" in B: v["ws_half"] = B["ws_half"] * kW
    if "bed" in B:
        bd = dict(B["bed"])
        for k in ("top", "belt", "bot"): bd[k] = [(a * kL, b * kH) for a, b in bd[k]]
        v["bed"] = bd
    if B.get("details") != "jeep" or B.get("face"):
        F = dict(PICKUP_FACE_DEFAULT if B.get("type") == "pickup" else FACE_DEFAULT); F.update(B.get("face", {}))
        for k in kit: F.update(k)
        G = _sface(F, kL, kW, kH); G.update(kw.pop("face", {})); v["face"] = G
    v.update(kw)
    return v


def _shift(d, dz=0.0, ku=1.0):
    """move a sedan face kit (Halden Fairway coordinates) onto another sedan body: lift by dz, widen by ku"""
    o = {}
    for k, val in d.items():
        if k == "bars" and val and not isinstance(val[0], (tuple, list)): o[k] = tuple(z + dz for z in val)
        elif k == "bar_half": o[k] = val * ku
        elif isinstance(val, (tuple, list)) and val and isinstance(val[0], (tuple, list)): o[k] = [(q[0] * ku, q[1] + dz) + tuple(q[2:]) if len(q) in (2, 3) else (q[0] * ku, q[1] + dz, q[2] * ku, q[3] + dz) + tuple(q[4:]) for q in val]
        elif isinstance(val, (tuple, list)) and len(val) in (4, 5): o[k] = (val[0] * ku, val[1] + dz, val[2] * ku, val[3] + dz) + tuple(val[4:])
        elif isinstance(val, (tuple, list)) and len(val) == 3: o[k] = (val[0] * ku, val[1] + dz, val[2])
        else: o[k] = val
    return o


# sedan kits (Halden Fairway coordinates: grille band 0.55-0.75 m, lamp band 0.59-0.80 m, half width ~0.9 m)
SG = dict(
    wide3=dict(),
    trap=dict(grille=[(-0.30, 0.71), (0.30, 0.71), (0.34, 0.70), (0.45, 0.45), (0.44, 0.41), (0.40, 0.39), (-0.40, 0.39), (-0.44, 0.41), (-0.45, 0.45), (-0.34, 0.70)],
              grille_mesh=None, grille_frame_mat="chrome", surround_w=0.012, bars=(0.47, 0.54, 0.61), intake=None, badge=(0.0, 0.735, 0.045)),
    slim=dict(grille=(-0.34, 0.66, 0.34, 0.74, 0.03), grille_mesh=(-0.32, 0.67, 0.32, 0.73, 0.02), bars=(0.70,), bar_half=0.34, badge=(0.0, 0.70, 0.045), intake=(-0.46, 0.28, 0.46, 0.55, 0.06)),
    chrome=dict(grille=(-0.38, 0.58, 0.38, 0.75, 0.04), grille_frame_mat="chrome", grille_mesh=(-0.35, 0.60, 0.35, 0.73, 0.03), bars=(0.63, 0.665, 0.70), bar_half=0.35, badge=(0.0, 0.665, 0.05)),
    waterfall=dict(grille=(-0.32, 0.52, 0.32, 0.76, 0.06), grille_frame_mat="chrome", grille_mesh=(-0.29, 0.54, 0.29, 0.74, 0.03), bars=(0.57, 0.61, 0.65, 0.69, 0.73), bar_half=0.29, badge=(0.0, 0.72, 0.05)),
    split=dict(grille=(-0.40, 0.63, 0.40, 0.74, 0.04), grille_mesh=(-0.38, 0.64, 0.38, 0.73, 0.03), split_bar=(-0.46, 0.55, 0.46, 0.62, 0.03), bars=(0.685,), bar_half=0.38, badge=(0.0, 0.585, 0.05)),
    hexa=dict(grille=[(-0.26, 0.72), (0.26, 0.72), (0.42, 0.61), (0.40, 0.46), (0.31, 0.42), (-0.31, 0.42), (-0.40, 0.46), (-0.42, 0.61)],
              grille_mesh=None, grille_frame_mat="chrome", surround_w=0.012, bars=(0.50, 0.57, 0.64), intake=None, badge=(0.0, 0.69, 0.045)),
    oval=dict(grille=(-0.30, 0.56, 0.30, 0.72, 0.08), grille_mesh=(-0.28, 0.575, 0.28, 0.705, 0.07), bars=(0.64,), bar_half=0.28, badge=(0.0, 0.64, 0.045), intake=(-0.52, 0.27, 0.52, 0.46, 0.05)),
)
SH = dict(
    swept=dict(),
    box=dict(hl=(0.44, 0.62, 0.84, 0.77, 0.03), proj=[(0.54, 0.695), (0.70, 0.695)], drl=None, amber=(0.76, 0.64, 0.82, 0.75, 0.012)),
    tall=dict(hl=[(0.48, 0.60), (0.70, 0.60), (0.85, 0.66), (0.87, 0.80), (0.74, 0.80), (0.50, 0.75)], proj=[(0.58, 0.69), (0.74, 0.71)], drl=None),
    slit=dict(hl=[(0.42, 0.66), (0.60, 0.66), (0.78, 0.69), (0.86, 0.74), (0.85, 0.785), (0.70, 0.765), (0.52, 0.735), (0.43, 0.715)], proj=[(0.58, 0.71), (0.72, 0.73)], proj_r=0.024, drl=None),
    round2=dict(hl=(0.44, 0.63, 0.86, 0.77, 0.06), proj=[(0.53, 0.70), (0.72, 0.70)], proj_r=0.040, drl=None, amber=None),
)
ST = dict(
    std=dict(),
    wide=dict(tail=[(0.30, 0.84), (0.86, 0.85), (0.90, 0.92), (0.88, 0.99), (0.32, 0.99)], tail_white=(0.40, 0.86, 0.52, 0.90, 0.01), tail_rings=None),
    vert=dict(tail=[(0.66, 0.80), (0.88, 0.82), (0.90, 0.98), (0.70, 0.99)], tail_white=(0.72, 0.84, 0.84, 0.88, 0.01), tail_rings=None),
    rings=dict(tail_white=None, tail_rings=[(0.60, 0.915, 0.05), (0.76, 0.915, 0.05)]),
    round=dict(tail_white=None, tail_rings=[(0.70, 0.915, 0.055)]),
)
# SUV kits (Overmark Grand Ridgeback coordinates: grille 0.74-1.02 m, lamps 0.86-1.03 m, half width ~0.97 m)
UG = dict(
    bar2=dict(slots=None, grille=(-0.42, 0.80, 0.42, 1.02, 0.04), grille_frame_mat="chrome", grille_mesh=(-0.39, 0.82, 0.39, 1.00, 0.03), bars=(0.87, 0.95), bar_half=0.40, badge=(0.0, 0.91, 0.06)),
    split=dict(slots=None, grille=(-0.40, 0.89, 0.40, 1.02, 0.03), grille_mesh=(-0.38, 0.90, 0.38, 1.01, 0.02), split_bar=(-0.46, 0.80, 0.46, 0.875, 0.03), bars=(0.955,), bar_half=0.38, badge=(0.0, 0.8375, 0.06)),
    trap=dict(slots=None, grille=[(-0.34, 0.97), (0.34, 0.97), (0.38, 0.96), (0.50, 0.63), (0.49, 0.59), (0.45, 0.57), (-0.45, 0.57), (-0.49, 0.59), (-0.50, 0.63), (-0.38, 0.96)],
              grille_mesh=None, grille_frame_mat="chrome", surround_w=0.013, bars=(0.66, 0.76, 0.86), intake=None, badge=(0.0, 0.99, 0.05)),
    chrome_big=dict(slots=None, grille=(-0.48, 0.66, 0.48, 1.04, 0.05), grille_frame_mat="chrome", grille_mesh=(-0.45, 0.69, 0.45, 1.01, 0.03), bars=(0.78, 0.90), bar_half=0.46, badge=(0.0, 0.84, 0.07), intake=(-0.55, 0.40, 0.55, 0.58, 0.05)),
    slim=dict(slots=None, grille=(-0.36, 0.92, 0.36, 1.02, 0.03), grille_mesh=(-0.34, 0.93, 0.34, 1.01, 0.02), bars=(0.97,), bar_half=0.36, badge=(0.0, 0.97, 0.05), intake=(-0.52, 0.44, 0.52, 0.82, 0.07)),
    slots=dict(),
)
UH = dict(
    swept=dict(),
    box=dict(hl=(0.48, 0.88, 0.88, 1.04, 0.035), proj=[(0.58, 0.96), (0.76, 0.96)], amber=(0.80, 0.89, 0.86, 1.02, 0.012)),
    tall=dict(hl=[(0.50, 0.86), (0.80, 0.86), (0.93, 0.93), (0.93, 1.05), (0.52, 1.04)], proj=[(0.62, 0.95), (0.78, 0.95)]),
    slit=dict(hl=[(0.44, 0.95), (0.66, 0.95), (0.86, 0.98), (0.93, 1.03), (0.80, 1.045), (0.46, 1.02)], proj=[(0.62, 0.99), (0.76, 1.00)], proj_r=0.024),
)
UT = dict(
    std=dict(),
    tall=dict(tail=[(0.72, 0.98), (0.90, 0.98), (0.92, 1.42), (0.74, 1.42)]),
    wide=dict(tail=[(0.50, 1.08), (0.92, 1.08), (0.94, 1.20), (0.52, 1.22)]),
)
# pickup kits (Corvane Stockman coordinates: grille 0.74-1.19 m, lamps 0.83-1.18 m)
PG = dict(
    bar=dict(),
    big=dict(grille=(-0.62, 0.70, 0.62, 1.26, 0.05), grille_mesh=(-0.57, 0.74, 0.57, 1.22, 0.03), bars=[(-0.62, 0.95, 0.62, 1.03, 0.03)], badge=(0.0, 0.99, 0.07)),
    mesh=dict(grille=(-0.54, 0.76, 0.54, 1.16, 0.06), grille_mesh=(-0.50, 0.79, 0.50, 1.13, 0.04), bars=[], badge=(0.0, 1.10, 0.05)),
    three=dict(grille=(-0.56, 0.74, 0.56, 1.20, 0.04), grille_mesh=(-0.52, 0.77, 0.52, 1.17, 0.025),
               bars=[(-0.55, 0.80, 0.55, 0.86, 0.02), (-0.55, 0.94, 0.55, 1.01, 0.025), (-0.55, 1.08, 0.55, 1.14, 0.02)], badge=(0.0, 0.975, 0.065)),
)
PH = dict(
    box=dict(),
    tall=dict(hl=[(0.60, 0.82), (0.96, 0.82), (0.97, 1.21), (0.66, 1.21), (0.60, 1.10)], cells=[(0.66, 0.86, 0.92, 1.01), (0.68, 1.04, 0.92, 1.17)], amber=None),
    wide=dict(hl=(0.60, 0.92, 0.97, 1.16, 0.04), cells=[(0.63, 0.95, 0.78, 1.13), (0.80, 0.95, 0.94, 1.13)], amber=(0.62, 0.84, 0.94, 0.90, 0.015)),
)


def _plate(rank): return "GLC %04d" % ((rank * 7919) % 9000 + 1000)


def sedan(rank, base, L, W, H, tyre, g="wide3", h="swept", t="std", spokes=5, twin=False, **kw):
    dz, ku = {"halden_fairway": (0.0, 1.0), "corvane_dutchess": (0.035, 1.05), "kreisler_400": (0.0, 1.0)}.get(base, (0.0, 1.0))
    kits = [_shift(SG[g], dz, ku), _shift(SH[h], dz, ku), _shift(ST[t], dz, ku)] if base != "kreisler_400" else []
    if base == "corvane_dutchess": kw.setdefault("wrap", 1.2)      # its lamps sweep far back along the fenders
    return rescale(base, L, W, H, kit=kits, tyre_r=tyre[0], rim_r=tyre[1], tyre_w=tyre[2], plate=_plate(rank), spokes=spokes, twin=twin, **kw)


def suv(rank, base, L, W, H, tyre, g="bar2", h="swept", t="std", spokes=5, twin=False, **kw):
    B = SPECS[base]; kw_, kh_ = B["W"] / 1.94, max(z for _, z in B["top"]) / 1.765     # kits are in Grand Ridgeback coordinates
    kits = [_sface(k, 1.0, kw_, kh_) for k in (UG[g], UH[h], UT[t])] if B.get("details") != "jeep" else []
    return rescale(base, L, W, H, kit=kits, tyre_r=tyre[0], rim_r=tyre[1], tyre_w=tyre[2], plate=_plate(rank), spokes=spokes, twin=twin, **kw)


def pickup(rank, base, L, W, H, tyre, g="bar", h="box", spokes=6, twin=False, **kw):
    kits = [PG[g], PH[h]]
    return rescale(base, L, W, H, kit=kits, tyre_r=tyre[0], rim_r=tyre[1], tyre_w=tyre[2], plate=_plate(rank), spokes=spokes, twin=twin, **kw)


T15, T16, T17, T18, T20 = (0.315, 0.19, 0.205), (0.33, 0.203, 0.215), (0.345, 0.216, 0.225), (0.37, 0.229, 0.245), (0.40, 0.254, 0.275)
TS16, TS17, TS18 = (0.36, 0.203, 0.235), (0.375, 0.216, 0.245), (0.385, 0.229, 0.255)
TP16, TP17, TP18 = (0.37, 0.203, 0.245), (0.392, 0.216, 0.265), (0.40, 0.229, 0.275)
F = SPECS
# sedans: mid-size from the Fairway, full-size from the Dutchess / 400; dimensions are each segment's real ones
F["nasso_ultima"] = sedan(23, "halden_fairway", 4.82, 1.80, 1.47, T16, "chrome", "swept", "wide", spokes=5, twin=True)
F["hanzo_civet"] = sedan(25, "halden_fairway", 4.49, 1.75, 1.43, T15, "slim", "slit", "wide", spokes=7)
F["takumi_corsa_12"] = sedan(28, "halden_fairway", 4.81, 1.82, 1.47, T16, "slim", "slit", "vert", spokes=10)
F["hanzo_harmony"] = sedan(29, "halden_fairway", 4.93, 1.84, 1.47, T17, "chrome", "tall", "std", spokes=5, twin=True)
F["halden_fairway_13"] = sedan(34, "halden_fairway", 4.87, 1.85, 1.47, T17, "trap", "slit", "wide", spokes=10)
F["pontier_p6"] = sedan(36, "halden_fairway", 4.80, 1.79, 1.46, T17, "split", "tall", "wide", spokes=5)
F["hanzo_harmony_03"] = sedan(37, "halden_fairway", 4.81, 1.82, 1.45, T16, "chrome", "box", "vert", spokes=6, twin=True)
F["nasso_ultima_13"] = sedan(43, "halden_fairway", 4.86, 1.83, 1.47, T17, "chrome", "slit", "std", spokes=10)
F["takumi_coralia"] = sedan(44, "halden_fairway", 4.53, 1.70, 1.48, T15, "oval", "box", "wide", spokes=6)
F["halden_glance"] = sedan(45, "halden_fairway", 4.54, 1.82, 1.47, T16, "trap", "slit", "vert", spokes=5, twin=True)
F["hanzo_harmony_13"] = sedan(48, "halden_fairway", 4.87, 1.85, 1.47, T17, "chrome", "slit", "wide", spokes=10)
F["hanzo_civet_12"] = sedan(49, "halden_fairway", 4.50, 1.75, 1.43, T15, "slim", "tall", "wide", spokes=5)
F["kreisler_lakeside"] = sedan(57, "halden_fairway", 4.84, 1.79, 1.47, T16, "waterfall", "tall", "wide", spokes=7, twin=True)
F["pellam_sonnet"] = sedan(60, "halden_fairway", 4.82, 1.83, 1.47, T17, "hexa", "slit", "std", spokes=5, twin=True)
F["pellam_elara"] = sedan(64, "halden_fairway", 4.55, 1.78, 1.44, T16, "hexa", "slit", "vert", spokes=5)
F["takumi_coralia_09"] = sedan(65, "halden_fairway", 4.54, 1.76, 1.47, T16, "oval", "swept", "wide", spokes=6)
F["halden_glance_08"] = sedan(66, "halden_fairway", 4.48, 1.71, 1.48, T15, "split", "box", "wide", spokes=5)
F["takumi_coralia_14"] = sedan(79, "halden_fairway", 4.64, 1.78, 1.46, T16, "trap", "slit", "wide", spokes=10)
F["swerve_nimbus"] = sedan(80, "halden_fairway", 4.85, 1.79, 1.39, T15, "split", "tall", "round", spokes=6)
F["halden_glance_00"] = sedan(81, "halden_fairway", 4.37, 1.70, 1.43, T15, "oval", "tall", "vert", spokes=5)
F["hanzo_civet_01"] = sedan(83, "halden_fairway", 4.44, 1.70, 1.43, T15, "slim", "box", "wide", spokes=4)
F["pontier_grand_tour"] = sedan(87, "halden_fairway", 4.73, 1.79, 1.40, T15, "split", "slit", "wide", spokes=5)
F["corvane_sandbar_16"] = sedan(88, "halden_fairway", 4.92, 1.85, 1.46, T17, "slim", "slit", "wide", spokes=10)
F["corvane_cadet"] = sedan(93, "halden_fairway", 4.59, 1.69, 1.38, T15, "split", "box", "round", spokes=5)
F["nasso_centro"] = sedan(96, "halden_fairway", 4.63, 1.76, 1.50, T16, "chrome", "swept", "std", spokes=5)
F["hanzo_civet_16"] = sedan(100, "halden_fairway", 4.65, 1.80, 1.42, T17, "trap", "slit", "vert", spokes=10, twin=True)
F["halden_wildhorse"] = sedan(75, "halden_fairway", 4.78, 1.88, 1.38, T18, "trap", "round2", "vert", spokes=5, twin=True,
                               b_pillar=3.30, face=dict(doors=((1.70, 3.10),), handles=(2.95,)))
F["corvane_dutchess_00"] = sedan(46, "corvane_dutchess", 5.08, 1.85, 1.43, T16, "split", "box", "wide", spokes=5)
F["bewick_lerapier"] = sedan(47, "corvane_dutchess", 5.08, 1.87, 1.45, T16, "waterfall", "box", "wide", spokes=10, chrome_wheels=True)
F["halden_bullock"] = sedan(50, "corvane_dutchess", 5.02, 1.85, 1.43, T16, "oval", "tall", "std", spokes=5)
F["pontier_grand_slam"] = sedan(52, "corvane_dutchess", 4.99, 1.85, 1.41, T16, "split", "slit", "wide", spokes=5, twin=True)
F["mercurio_grand_duke"] = sedan(61, "corvane_dutchess", 5.38, 1.98, 1.47, T16, "waterfall", "box", "vert", spokes=8, chrome_wheels=True)
F["halden_bullock_10"] = sedan(68, "corvane_dutchess", 5.15, 1.94, 1.54, T18, "trap", "slit", "wide", spokes=5, twin=True)
F["bewick_geneva"] = sedan(71, "corvane_dutchess", 5.16, 1.87, 1.47, T17, "waterfall", "tall", "wide", spokes=7)
F["bewick_centennial"] = sedan(91, "corvane_dutchess", 4.95, 1.85, 1.43, T15, "waterfall", "box", "wide", spokes=10)
F["swerve_thunderer"] = sedan(67, "kreisler_400", 5.04, 1.91, 1.48, T18, spokes=5, twin=True,
    face=dict(grille=(-0.40, 0.62, 0.40, 0.78, 0.03), grille_frame_mat=None, grille_mesh=(-0.38, 0.63, 0.38, 0.77, 0.02), bars=(0.70,), bar_half=0.38,
              hl=[(0.46, 0.64), (0.86, 0.66), (0.88, 0.78), (0.46, 0.78)], proj=[(0.58, 0.71), (0.74, 0.71)], intake=(-0.50, 0.30, 0.50, 0.52, 0.05),
              tail=[(0.20, 0.92), (0.92, 0.92), (0.93, 1.02), (0.20, 1.02)]))
F["swerve_thunderer_06"] = sedan(69, "kreisler_400", 5.08, 1.89, 1.48, T17, spokes=5,
    face=dict(grille=(-0.36, 0.52, 0.36, 0.80, 0.04), grille_frame_mat="chrome", grille_mesh=(-0.34, 0.54, 0.34, 0.78, 0.03), bars=(0.66,), bar_half=0.34,
              hl=(0.42, 0.66, 0.86, 0.80, 0.03), tail=[(0.56, 0.90), (0.92, 0.90), (0.93, 1.03), (0.58, 1.03)]))
F["kreisler_400_11"] = sedan(76, "kreisler_400", 5.04, 1.90, 1.49, T18, spokes=10, twin=True,
    face=dict(grille=(-0.40, 0.50, 0.40, 0.80, 0.06), bars=(0.58, 0.65, 0.72), hl=[(0.44, 0.68), (0.86, 0.66), (0.88, 0.80), (0.46, 0.80)],
              tail=[(0.40, 0.92), (0.92, 0.92), (0.93, 1.04), (0.42, 1.04)]))
# SUVs and crossovers: from the Grand Ridgeback (2011 smooth / 2005 boxy) and the Halcyon
F["halden_wayfarer_11"] = suv(26, "overmark_grand_ridgeback", 5.01, 2.00, 1.80, TS18, "chrome_big", "slit", "wide", spokes=6)
F["corvane_pathcutter"] = suv(27, "overmark_grand_ridgeback_05", 4.87, 1.90, 1.80, TS17, "split", "box", "tall", spokes=6, twin=True)
F["corvane_halcyon_05"] = suv(32, "overmark_grand_ridgeback", 4.80, 1.81, 1.70, TS16, "split", "swept", "tall", spokes=5)
F["hanzo_krv"] = suv(38, "corvane_halcyon", 4.55, 1.82, 1.66, TS17, "chrome_big", "slit", "tall", spokes=5, twin=True)
F["corvane_superior"] = suv(39, "overmark_grand_ridgeback_05", 5.13, 2.01, 1.95, TS18, "split", "box", "tall", spokes=6, chrome_wheels=True)
F["halden_getaway"] = suv(40, "corvane_halcyon", 4.52, 1.84, 1.68, TS17, "trap", "slit", "wide", spokes=5, twin=True)
F["halden_getaway_08"] = suv(42, "overmark_grand_ridgeback_05", 4.44, 1.81, 1.72, TS16, "bar2", "box", "tall", spokes=5)
F["overmark_grand_ridgeback_99"] = suv(51, "overmark_grand_ridgeback_05", 4.61, 1.84, 1.76, TS16, "slots", "box", "wide", spokes=5)
F["hanzo_krv_07"] = suv(53, "corvane_halcyon", 4.53, 1.82, 1.68, TS17, "bar2", "slit", "tall", spokes=5)
F["satellite_vista"] = suv(56, "corvane_halcyon", 4.55, 1.81, 1.69, TS16, "split", "tall", "tall", spokes=5)
F["kreisler_pb_cruisette"] = suv(58, "overmark_grand_ridgeback_05", 4.29, 1.71, 1.60, T16, "bar2", "tall", "tall", spokes=5)
F["halden_ledge"] = suv(62, "overmark_grand_ridgeback", 4.68, 1.93, 1.70, TS18, "bar2", "slit", "wide", spokes=7, twin=True)
F["gmt_appalachia"] = suv(70, "overmark_grand_ridgeback", 5.10, 1.98, 1.80, TS18, "chrome_big", "box", "tall", spokes=6)
F["takumi_tav4"] = suv(72, "corvane_halcyon", 4.60, 1.82, 1.68, TS17, "slim", "slit", "tall", spokes=5, twin=True)
F["nasso_bandit"] = suv(73, "corvane_halcyon", 4.64, 1.84, 1.68, TS17, "trap", "slit", "wide", spokes=10)
F["bewick_gathering"] = suv(78, "corvane_halcyon", 4.75, 1.88, 1.73, TS16, "bar2", "tall", "tall", spokes=7)
F["takumi_tav4_13"] = suv(82, "corvane_halcyon", 4.57, 1.85, 1.66, TS17, "slim", "slit", "wide", spokes=5)
F["swerve_roamer"] = suv(84, "corvane_halcyon", 4.89, 1.83, 1.69, TS17, "split", "box", "wide", spokes=5, twin=True)
F["corvane_superior_00"] = suv(85, "overmark_grand_ridgeback_05", 5.05, 1.96, 1.90, TS16, "split", "box", "tall", spokes=5)
F["corvane_crossway"] = suv(90, "overmark_grand_ridgeback", 5.21, 1.99, 1.80, TS18, "split", "slit", "tall", spokes=6, twin=True)
F["overmark_ridgeback_14"] = suv(92, "corvane_halcyon", 4.62, 1.86, 1.67, TS17, "slots", "slit", "wide", spokes=5)
F["corvane_scorcher"] = suv(94, "overmark_grand_ridgeback_05", 4.62, 1.72, 1.65, TS16, "split", "box", "tall", spokes=5)
F["gmt_emissary"] = suv(95, "overmark_grand_ridgeback_05", 4.87, 1.90, 1.82, TS17, "chrome_big", "box", "tall", spokes=6)
F["nasso_bandit_08"] = suv(98, "corvane_halcyon", 4.65, 1.80, 1.66, TS16, "chrome_big", "swept", "tall", spokes=5)
F["corvane_halcyon_18"] = suv(99, "corvane_halcyon", 4.65, 1.84, 1.66, TS17, "split", "slit", "wide", spokes=10, twin=True)
# off-roaders with the round-lamp face
F["overmark_minuteman"] = suv(55, "overmark_freedom", 4.41, 1.76, 1.66, TS16, spokes=5)
F["overmark_ridgeback"] = suv(59, "overmark_freedom", 4.24, 1.76, 1.63, (0.35, 0.19, 0.225), spokes=6, lamp=(0.55, 0.84, 0.072))
F["overmark_trailhand_97"] = rescale("overmark_trailhand", 3.88, 1.74, 1.76, tyre_r=0.38, rim_r=0.19, tyre_w=0.235, plate=_plate(24), spokes=5,
                                     wb=2.37, doors=((1.35, 2.40),), handles=(2.25,), hinges=(1.37,), b_pillar=2.40, hardtop=False, soft_top=True)
# minivans and full-size vans
F["kreisler_country_club"] = rescale("swerve_grand_convoy", 5.14, 1.95, 1.73, plate=_plate(21), spokes=7, twin=True,
    face=dict(grille=(-0.44, 0.52, 0.44, 0.78, 0.05), grille_frame_mat="chrome", bars=(0.58, 0.63, 0.68, 0.73), bar_half=0.41, badge=(0.0, 0.70, 0.05)))
F["swerve_grand_convoy_01"] = rescale("swerve_grand_convoy", 5.10, 1.99, 1.75, plate=_plate(41), spokes=5,
    face=dict(grille=(-0.30, 0.56, 0.30, 0.76, 0.06), grille_mesh=(-0.28, 0.58, 0.28, 0.74, 0.04), bars=(0.66,), bar_half=0.28,
              hl=[(0.36, 0.64), (0.80, 0.66), (0.90, 0.78), (0.40, 0.78)], tail=[(0.84, 0.98), (0.96, 1.00), (0.965, 1.40), (0.86, 1.40)]))
# full-size work vans: their own body (short sloping hood, tall slab-sided box, flat roof, vertical back with barn doors)
# Halden E-Hauler: 1992-2014 full-size van style (fleet rank 63), passenger version. 5.50 x 2.01 x 2.09 m, wheelbase 3.51 m.
F["halden_e_hauler"] = dict(
    L=5.50, W=2.01, front_oh=0.97, wb=3.51, tyre_r=0.37, rim_r=0.203, tyre_w=0.245, track_in=0.13,
    top=[(0, 0.70), (0.03, 0.86), (0.12, 1.00), (0.45, 1.12), (0.90, 1.19), (1.00, 1.28), (1.20, 1.66), (1.38, 1.92), (1.60, 2.05), (1.9, 2.09),
         (5.20, 2.09), (5.40, 2.08), (5.47, 2.03), (5.50, 1.24)],
    belt=[(0, 0.68), (0.25, 0.98), (0.95, 1.19), (1.4, 1.24), (5.5, 1.26)],
    bot=[(0, 0.38), (0.15, 0.32), (0.60, 0.40), (5.20, 0.42), (5.5, 0.50)],
    plan_p=(5.0, 18.0), roof_w=0.93, cowl=1.00, deck=5.51, flare=0.01, crease_dz=0.10, ws_half=0.80, ws_base=0.04, ws_curve=0.04, cowl_d=0.045,
    dlo=[(1.06, 1.30), (1.30, 1.78), (1.50, 1.96), (5.10, 1.96), (5.25, 1.92), (5.27, 1.30)], b_pillar=2.08, pillars=[2.08, 3.20, 4.30],
    mirror_s=1.22, mirror_scale=1.5, mirror_tall=1.7, seat_f=1.95, seat_r=3.30, dash_s=1.22, floor=0.62, dash_z=1.20,
    plate=_plate(63), spokes=8, twin=False, rim="steel", chrome_wheels=False,
    face=dict(grille=(-0.45, 0.72, 0.45, 1.02, 0.04), grille_frame_mat="chrome", grille_mesh=(-0.42, 0.75, 0.42, 0.99, 0.03), bars=(0.83, 0.92), bar_half=0.42,
              split_bar=None, badge=(0.0, 0.875, 0.06), hl=(0.50, 0.80, 0.92, 1.02, 0.025), proj=[(0.62, 0.91), (0.80, 0.91)], proj_r=0.035, drl=None,
              amber=(0.84, 0.82, 0.90, 1.00, 0.01), intake=(-0.55, 0.47, 0.55, 0.62, 0.04), fog=None,
              tail=[(0.88, 0.62), (0.985, 0.62), (0.985, 1.32), (0.88, 1.32)], tail_white=(0.90, 0.96, 0.975, 1.05, 0.01), tail_side=None, tail_rings=None,
              rear_line=0.60, rear_line_w=0.95, hood_z=1.10, trunk_z=1.90, doors=((1.04, 2.06), (2.10, 3.30)), door_z=(0.80, 0.45),
              handles=(1.90, 3.15), handle_z=1.18, rocker=(1.10, 4.80, 0.42, 0.45), fuel=(4.6, 1.00), lid=(5.0, 5.4),
              valance=(-0.90, 0.42, 0.90, 0.58, 0.03), reflector=(0.80, 0.64), exhaust=(-0.60, 0.42),
              hatch=(0.86, 0.64, 1.98), barn=True, slider=None))
# Corvane Courier: 2003-26 full-size van style (fleet rank 89), cargo version: no side glass behind the front doors.
F["corvane_courier"] = rescale("halden_e_hauler", 5.69, 2.01, 2.10, plate=_plate(89), spokes=8,
    dlo=[(1.10, 1.31), (1.34, 1.79), (1.55, 1.97), (2.12, 1.97), (2.14, 1.31)], b_pillar=2.135, pillars=[],
    face=dict(grille=(-0.50, 0.70, 0.50, 1.00, 0.05), grille_mesh=(-0.47, 0.73, 0.47, 0.97, 0.03), bars=(0.85,), bar_half=0.48, badge=(0.0, 0.85, 0.07),
              hl=(0.55, 0.76, 0.93, 1.03, 0.03), proj=[(0.66, 0.90), (0.83, 0.90)], amber=(0.86, 0.79, 0.92, 0.99, 0.01),
              doors=((1.08, 2.12), (2.16, 3.40)), handles=(1.96, 3.24)))
# pickups
F["corvane_stockman_14"] = pickup(22, "corvane_stockman", 5.84, 2.03, 1.88, TP18, "big", "tall", spokes=6, twin=True)
F["halden_workhorse_97"] = pickup(30, "corvane_stockman_99", 5.60, 2.00, 1.80, TP16, "mesh", "wide", spokes=5)
F["halden_workhorse_15"] = pickup(31, "halden_workhorse", 5.89, 2.03, 1.93, TP18, "three", "tall", spokes=6, twin=True)
F["halden_warden"] = pickup(33, "corvane_stockman_99", 5.15, 1.76, 1.72, (0.36, 0.19, 0.225), "three", "box", spokes=5)
F["gmt_summit"] = pickup(35, "corvane_stockman", 5.84, 2.03, 1.88, TP17, "big", "box", spokes=6, chrome_wheels=False)
F["takumi_rainier"] = pickup(54, "corvane_stockman_99", 5.29, 1.84, 1.78, TP16, "mesh", "wide", spokes=6, twin=True)
F["takumi_taiga"] = pickup(74, "bulward_haul", 5.81, 2.03, 1.94, TP18, "big", "wide", spokes=5, twin=True)
F["halden_workhorse_250"] = pickup(77, "halden_workhorse", 6.21, 2.03, 2.02, (0.41, 0.229, 0.275), "three", "tall", spokes=8, rim="steel")
F["corvane_s_pack"] = pickup(97, "corvane_stockman_99", 4.97, 1.73, 1.62, (0.35, 0.19, 0.225), "bar", "wide", spokes=5)
del F

def reshape(base, rake=0.0, roof_drop=0.0, hood_dz=0.0, glass_dz=0.0, kick=0.0):
    """change a body's silhouette, not just its size (so SUVs built from one body don't look alike):
    rake: the tailgate / D-pillar leans forward this far at the roof (crossover); roof_drop: the roof falls this much
    toward the back; hood_dz: a taller (or lower) hood; glass_dz: a taller (or chopped) greenhouse;
    kick: the beltline rises this much toward the back. The side glass outline follows."""
    v = dict(base); L = v["L"]; B0 = list(v["belt"]); zr = max(z for _, z in v["top"]); cw = v["cowl"]
    def move(sv, zv, glass=False):
        bz = interp(B0, sv); h = max(0.0, min(1.0, (zv - bz) / max(zr - bz, 0.1)))
        s2 = sv - rake * h * sstep(0.70 * L, L, sv)
        z2 = zv - roof_drop * h * sstep(0.45 * L, 0.98 * L, sv)
        z2 += hood_dz * sstep(0.0, 0.25, sv) * (1 - sstep(cw - 0.10, cw + 0.25, sv)) * (0 if glass else 1)
        if zv > bz + 0.12 and cw + 0.2 < sv: z2 += glass_dz * (1 - sstep(L - 0.15, L, sv))
        z2 += kick * sstep(0.55 * L, 0.90 * L, sv) * (1 if zv < bz + 0.12 else 0.4)
        return s2, z2
    def fix(pts):                           # keep the points in order along the car
        out = []
        for a, b in pts:
            if out and a < out[-1][0] + 0.004: a = out[-1][0] + 0.004
            out.append((a, b))
        return out
    v["top"] = fix([move(a, b) for a, b in v["top"]])
    v["belt"] = fix([(a, b + kick * sstep(0.55 * L, 0.90 * L, a) + hood_dz * sstep(0.0, 0.25, a) * (1 - sstep(cw - 0.10, cw + 0.25, a))) for a, b in B0])
    v["dlo"] = [move(a, b, glass=True) for a, b in v["dlo"]]
    if hood_dz and v.get("face"):           # the face moves with the hood (lamps stay just under its edge)
        F = dict(v["face"]); keys = [k for k in ("grille", "grille_mesh", "bars", "badge", "hl", "proj", "amber", "drl", "split_bar") if F.get(k)]
        F.update(_shift({k: F[k] for k in keys}, dz=hood_dz * 0.9))
        if F.get("hood_z"): F["hood_z"] += hood_dz * 0.9
        v["face"] = F
    return v


SHAPES = {   # name: (rake, roof_drop, hood_dz, glass_dz, kick)
    "corvane_halcyon": (0.12, 0.05, 0.0, 0.0, 0.03), "halden_wayfarer_11": (0.12, 0.04, 0.04, 0.0, 0.04), "corvane_pathcutter": (0.0, 0.0, 0.06, 0.02, 0.0),
    "corvane_halcyon_05": (0.15, 0.06, 0.0, 0.0, 0.02), "hanzo_krv": (0.28, 0.10, 0.0, -0.03, 0.06), "corvane_superior": (0.0, 0.0, 0.10, 0.0, 0.0),
    "halden_getaway": (0.25, 0.10, 0.0, -0.04, 0.05), "halden_getaway_08": (0.0, 0.0, 0.03, 0.03, 0.0), "overmark_grand_ridgeback_99": (0.05, 0.0, 0.02, 0.0, 0.0),
    "hanzo_krv_07": (0.22, 0.08, 0.0, -0.02, 0.03), "satellite_vista": (0.10, 0.05, -0.02, 0.0, 0.02), "kreisler_pb_cruisette": (0.10, 0.12, -0.05, 0.02, 0.0),
    "halden_ledge": (0.20, 0.08, 0.0, -0.05, 0.05), "gmt_appalachia": (0.15, 0.05, 0.0, 0.0, 0.03), "takumi_tav4": (0.05, 0.0, 0.0, 0.02, 0.0),
    "nasso_bandit": (0.30, 0.10, 0.0, -0.04, 0.06), "bewick_gathering": (0.18, 0.06, -0.03, 0.0, 0.02), "takumi_tav4_13": (0.22, 0.08, 0.0, 0.0, 0.04),
    "swerve_roamer": (0.06, 0.0, 0.0, 0.0, 0.02), "corvane_superior_00": (0.0, 0.0, 0.08, 0.0, 0.0), "corvane_crossway": (0.18, 0.06, 0.0, 0.0, 0.03),
    "overmark_ridgeback_14": (0.30, 0.12, 0.0, -0.05, 0.05), "corvane_scorcher": (0.0, 0.0, 0.0, 0.02, 0.0), "gmt_emissary": (0.0, 0.0, 0.06, 0.0, 0.0),
    "nasso_bandit_08": (0.18, 0.10, 0.0, 0.0, 0.03), "corvane_halcyon_18": (0.30, 0.10, 0.0, -0.05, 0.06),
}
for _k, _v in SHAPES.items(): SPECS[_k] = reshape(SPECS[_k], *_v)

FLEET100 = ["corvane_stockman", "corvane_dutchess", "halden_workhorse", "halden_workhorse_04", "corvane_stockman_99", "overmark_trailhand",
    "swerve_grand_convoy", "bulward_haul", "halden_fairway", "overmark_freedom", "overmark_grand_ridgeback", "overmark_grand_ridgeback_05",
    "bulward_haul_02", "corvane_drifter", "corvane_halcyon", "halden_wayfarer", "corvane_sandbar", "takumi_corsa", "kreisler_400", "corvane_garnet",
    "kreisler_country_club", "corvane_stockman_14", "nasso_ultima", "overmark_trailhand_97", "hanzo_civet", "halden_wayfarer_11", "corvane_pathcutter",
    "takumi_corsa_12", "hanzo_harmony", "halden_workhorse_97", "halden_workhorse_15", "corvane_halcyon_05", "halden_warden", "halden_fairway_13",
    "gmt_summit", "pontier_p6", "hanzo_harmony_03", "hanzo_krv", "corvane_superior", "halden_getaway", "swerve_grand_convoy_01", "halden_getaway_08",
    "nasso_ultima_13", "takumi_coralia", "halden_glance", "corvane_dutchess_00", "bewick_lerapier", "hanzo_harmony_13", "hanzo_civet_12", "halden_bullock",
    "overmark_grand_ridgeback_99", "pontier_grand_slam", "hanzo_krv_07", "takumi_rainier", "overmark_minuteman", "satellite_vista", "kreisler_lakeside",
    "kreisler_pb_cruisette", "overmark_ridgeback", "pellam_sonnet", "mercurio_grand_duke", "halden_ledge", "halden_e_hauler", "pellam_elara",
    "takumi_coralia_09", "halden_glance_08", "swerve_thunderer", "halden_bullock_10", "swerve_thunderer_06", "gmt_appalachia", "bewick_geneva",
    "takumi_tav4", "nasso_bandit", "takumi_taiga", "halden_wildhorse", "kreisler_400_11", "halden_workhorse_250", "bewick_gathering", "takumi_coralia_14",
    "swerve_nimbus", "halden_glance_00", "takumi_tav4_13", "hanzo_civet_01", "swerve_roamer", "corvane_superior_00", "corvane_dutchess_00",
    "pontier_grand_tour", "corvane_sandbar_16", "corvane_courier", "corvane_crossway", "bewick_centennial", "overmark_ridgeback_14", "corvane_cadet",
    "corvane_scorcher", "gmt_emissary", "nasso_centro", "corvane_s_pack", "nasso_bandit_08", "corvane_halcyon_18", "hanzo_civet_16"]
# fleet rank -> model (rank 86 repeats rank 46's car: it shares the body and is parked as its second trim)


def pickup_details(cab, bed, S, front_x):
    """Corvane Stockman face and pickup hardware: chrome-framed two-tier grille with a full-width bar, stacked square
    lamps, chrome bumpers (front and rear, with a step pad), running boards, tailgate with handle, vertical tail lamps"""
    sx = lambda sd: front_x - sd; W2 = S["W"] / 2; L = S["L"]
    BLK = mat_plain("trim_black", (0.012, 0.012, 0.013), 0.35); TEX = mat_plain("plastic_textured", (0.02, 0.02, 0.022), 0.75)
    CHR = mat_plain("chrome_trim", (0.9, 0.9, 0.92), 0.05, metal=1.0); GAP = mat_plain("shut_line", (0.005, 0.005, 0.005), 0.9)
    LENS = mat_lens(); RED = mat_lens((0.75, 0.015, 0.01), tint=0.35); AMB = mat_lens((0.9, 0.5, 0.05), tint=0.4)
    BOWL = mat_plain("lamp_bowl", (0.8, 0.8, 0.82), 0.12, metal=1.0); HOUS = mat_plain("lamp_housing", (0.05, 0.05, 0.055), 0.35, metal=0.6)
    HON = mat_plain("honeycomb", (0.015, 0.015, 0.016), 0.5)
    nt = HON.node_tree; vo = nt.nodes.new("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = 60
    tcn = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tcn.outputs["Object"], vo.inputs["Vector"])
    bpn = nt.nodes.new("ShaderNodeBump"); bpn.inputs["Strength"].default_value = 0.9; bpn.invert = True
    nt.links.new(vo.outputs["Distance"], bpn.inputs["Height"]); nt.links.new(bpn.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    F = dict(PICKUP_FACE_DEFAULT); F.update(S.get("face", {}))
    # grille: surround, honeycomb or slots, chrome bars, an original shield badge (no real maker's emblem)
    patch(cab, "grille_surround", rrect(*F["grille"]), "front", CHR if F["surround"] == "chrome" else BLK, off=0.005)
    patch(cab, "grille_mesh", rrect(*F["grille_mesh"]), "front", HON, off=0.010)
    for (u0, v0, u1, v1, r) in F["bars"]:
        patch(cab, "grille_bar", rrect(u0, v0, u1, v1, r), "front", CHR, off=0.016, bulge=F.get("bar_bulge", 0.0))
    bu, bv, bw = F["badge"]
    shield = [(bu - bw, bv + bw * 0.55), (bu + bw, bv + bw * 0.55), (bu + bw * 1.1, bv + bw * 0.05), (bu, bv - bw * 0.7), (bu - bw * 1.1, bv + bw * 0.05)]
    patch(cab, "badge", shield, "front", mat_plain("badge", (0.22, 0.23, 0.25), 0.15, metal=1.0), off=0.026, bulge=0.003)
    # lamps: housing, reflector cells with bulbs, amber signal, clear lens
    hl = rrect(*F["hl"]) if not isinstance(F["hl"][0], (tuple, list)) else F["hl"]
    patch(cab, "headlamp_housing", hl, "front", HOUS, off=0.003, mirror=True)
    for (u0, v0, u1, v1) in F["cells"]:
        patch(cab, "lamp_cell", rrect(u0, v0, u1, v1, 0.02), "front", BOWL, off=0.005, bulge=0.004, mirror=True)
        cr = min(u1 - u0, v1 - v0) * 0.28
        circ = [((u0 + u1) / 2 + cr * math.cos(a), (v0 + v1) / 2 + cr * math.sin(a)) for a in [2 * math.pi * k / 24 for k in range(24)]]
        patch(cab, "lamp_bulb", circ, "front", mat_plain("bulb_glass", (0.02, 0.022, 0.025), 0.03, coat=1.0), off=0.008, bulge=0.006, mirror=True)
    if F["amber"]: patch(cab, "turn_amber", rrect(*F["amber"]), "front", AMB, off=0.006, mirror=True)
    patch(cab, "headlamp_lens", hl, "front", LENS, off=0.012, bulge=0.008, mirror=True)
    # chrome bumpers as their own parts
    fb = box("front_bumper", (front_x - 0.03, 0, F["bumper_z"]), (0.32, S["W"] - 0.05, F["bumper_h"]), CHR if F.get("bumper", "chrome") == "chrome" else TEX, bevel=0.07, sub=2)
    box("air_dam", (front_x - 0.10, 0, 0.43), (0.26, S["W"] - 0.34, 0.09), TEX, bevel=0.02, sub=1)
    for sgn in (1, -1):
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.055, depth=0.03, location=(front_x + 0.13, sgn * 0.74, 0.57), rotation=(0, math.pi / 2, 0))
        fg = bpy.context.active_object; fg.name = "fog"; fg.data.materials.append(LENS)
    rb = box("rear_bumper", (-L / 2 + 0.03, 0, 0.56), (0.30, S["W"] - 0.05, 0.27), CHR, bevel=0.07, sub=2)
    box("step_pad", (-L / 2 - 0.005, 0, 0.705), (0.20, 0.70, 0.02), TEX, bevel=0.005, sub=0)
    # running boards
    for sgn in (1, -1):
        box("running_board", (front_x - 2.55, sgn * (W2 - 0.03), 0.45), (2.3, 0.20, 0.055), TEX, bevel=0.015, sub=1)
    # shut lines: hood, doors, tailgate
    line_patch(cab, "hood_line", [(-0.85, F["hood_z"] - 0.003), (0.0, F["hood_z"] + 0.004), (0.85, F["hood_z"] - 0.003)], "front", GAP)
    hood = [(sx(0.20), W2 - 0.09)] + [(sx(d), W2 - 0.07) for d in (0.6, 1.0, 1.3, S["cowl"] - 0.04)]
    line_patch(cab, "hood_side_line", hood, "top", GAP, w=0.0035, mirror=True)
    for d0, d1 in ((1.76, 2.78), (2.80, 3.68)):
        doors = [(sx(d0), interp(S["belt"], d0) + 0.01), (sx(d0) - 0.01, 0.9), (sx(d0) + 0.02, 0.58), (sx(d1) - 0.02, 0.57), (sx(d1), 0.9), (sx(d1) + 0.01, interp(S["belt"], d1) + 0.01)]
        line_patch(cab, "door_line", doors, "side", GAP, mirror=True)
    for d in (2.62, 3.52):
        patch(cab, "handle", rrect(sx(d) - 0.09, F["door_handle_z"] - 0.02, sx(d) + 0.09, F["door_handle_z"] + 0.02, 0.015), "side", CHR, off=0.009, bulge=0.006, mirror=True)
    tw, tz0, tz1 = F["tailgate"]
    line_patch(bed, "tailgate_line", [(-tw, tz0), (-tw - 0.005, tz1), (tw + 0.005, tz1), (tw, tz0), (-tw, tz0)], "rear", GAP)
    patch(bed, "tailgate_handle", rrect(-0.13, F["handle_z"] - 0.03, 0.13, F["handle_z"] + 0.035, 0.015), "rear", CHR, off=0.008, bulge=0.005)
    fc = (sx(4.25), 1.05)
    line_patch(bed, "fuel_door", [(fc[0] + 0.085 * math.cos(a), fc[1] + 0.085 * math.sin(a)) for a in [2 * math.pi * k / 24 for k in range(25)]], "side", GAP, w=0.003)
    # vertical tail lamps on the bed corners, wrapping onto the sides
    tl = rrect(*F["tail"])
    patch(bed, "tail_bowl", tl, "rear", BOWL, off=0.002, mirror=True)
    patch(bed, "tail_red", tl, "rear", RED, off=0.008, bulge=0.004, mirror=True)
    if F["tail_white"]: patch(bed, "tail_white", rrect(*F["tail_white"]), "rear", LENS, off=0.0095, mirror=True)
    # third brake light on the cab roof edge
    patch(cab, "chmsl", rrect(-0.22, 1.835, 0.22, 1.865, 0.01), "rear", RED, off=0.006)
    cowl_wipers(cab, S, front_x, TEX, BLK)


def belt_trim(body, S, front_x):
    """the strip along the bottom of the side windows (chrome on sedans, black on trucks) and a black frame along the
    top of the door glass: the window surround that makes the greenhouse read as real"""
    sx = lambda sd: front_x - sd
    m = mat_plain("belt_chrome", (0.88, 0.88, 0.9), 0.06, metal=1.0) if S.get("belt_trim", "chrome") == "chrome" else mat_plain("belt_black", (0.012, 0.012, 0.013), 0.3)
    d = S["dlo"]; s0, s1 = d[0][0], d[-1][0]
    pts = [(sx(s0 + (s1 - s0) * k / 30), interp(S["belt"], s0 + (s1 - s0) * k / 30) + 0.038) for k in range(31)]
    line_patch(body, "belt_trim", pts, "side", m, w=0.018, off=0.006, mirror=True)


def underbody(S, front_x, pickup):
    """what shows under the car: frame rails or floor pan, axles and differential, driveshaft, exhaust with muffler,
    fuel tank, suspension arms, and on a pickup the spare tyre hung under the bed"""
    U = mat_plain("undercoat", (0.025, 0.025, 0.026), 0.8); R = mat_plain("rusty_steel", (0.10, 0.07, 0.05), 0.75, metal=0.5)
    EX = mat_plain("exhaust_steel", (0.30, 0.28, 0.26), 0.5, metal=1.0)
    L = S["L"]; xf = front_x - S["front_oh"]; xr = xf - S["wb"]; r = S["tyre_r"]
    zb = min(z for _, z in S["bot"]) if not pickup else 0.50
    def cyl(name, a, b, rad, mat, v=16):
        a, b = Vector(a), Vector(b); d = b - a
        bpy.ops.mesh.primitive_cylinder_add(vertices=v, radius=rad, depth=d.length, location=(a + b) / 2)
        o = bpy.context.active_object; o.name = name; o.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); o.data.materials.append(mat)
        for pp in o.data.polygons: pp.use_smooth = True
        return o
    if pickup:
        for sgn in (1, -1):
            box("frame_rail", ((front_x - 0.45 + (-L / 2 + 0.25)) / 2, sgn * 0.50, zb - 0.06), (front_x - 0.45 - (-L / 2 + 0.25), 0.075, 0.20), U, bevel=0.01, sub=0)
            box("leaf_spring", (xr, sgn * 0.52, r - 0.02), (1.35, 0.065, 0.05), R, bevel=0.01, sub=0)
        for xc in (xf - 0.2, (xf + xr) / 2, xr + 0.55, -L / 2 + 0.35):
            box("crossmember", (xc, 0, zb - 0.06), (0.07, 1.0, 0.14), U, bevel=0.01, sub=0)
        cyl("rear_axle", (xr, -0.80, r), (xr, 0.80, r), 0.045, R)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.15, location=(xr, 0, r)); df = bpy.context.active_object; df.name = "differential"; df.scale = (1.0, 0.8, 0.9); df.data.materials.append(R)
        cyl("driveshaft", (xf - 1.30, 0, r + 0.08), (xr + 0.12, 0, r + 0.01), 0.04, EX)
        box("fuel_tank", ((xf + xr) / 2 - 0.3, -0.72, zb - 0.12), (0.9, 0.42, 0.26), U, bevel=0.03, sub=1)
        # spare tyre slung under the bed behind the axle
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r * 0.98, depth=S["tyre_w"], location=(-L / 2 + 0.62, 0, zb - 0.05))
        sp = bpy.context.active_object; sp.name = "spare"; sp.data.materials.append(mat_plain("spare_rubber", (0.025, 0.025, 0.026), 0.85))
        box("front_crossmember", (xf, 0, r + 0.02), (0.20, 1.2, 0.14), U, bevel=0.02, sub=0)
        for sgn in (1, -1):
            box("tow_hook", (front_x - 0.02, sgn * 0.55, 0.42), (0.10, 0.03, 0.09), mat_plain("tow_red", (0.5, 0.04, 0.03), 0.4), bevel=0.01, sub=0)
        box("hitch", (-L / 2 - 0.05, 0, 0.44), (0.28, 0.07, 0.07), U, bevel=0.005, sub=0)
        ex_y = -0.45; ex_end = -L / 2 + 0.15
    else:
        box("floor_pan", ((xf + xr) / 2, 0, zb + 0.03), (S["wb"] + 0.6, S["W"] - 0.30, 0.03), U, bevel=0.0, sub=0)
        box("front_subframe", (xf, 0, r - 0.02), (0.55, 1.15, 0.10), U, bevel=0.02, sub=0)
        box("rear_subframe", (xr, 0, r - 0.02), (0.45, 1.15, 0.10), U, bevel=0.02, sub=0)
        for sgn in (1, -1):
            cyl("control_arm", (xf - 0.15, sgn * 0.35, r - 0.06), (xf, sgn * (S["W"] / 2 - 0.30), r - 0.04), 0.022, R)
            cyl("drive_shaft", (xf, sgn * 0.12, r), (xf, sgn * (S["W"] / 2 - 0.28), r), 0.025, EX)
        box("fuel_tank", (xr + 0.55, 0, zb + 0.10), (0.55, 0.95, 0.20), U, bevel=0.03, sub=1)
        ex_y = -0.55; ex_end = -L / 2 + 0.10
    # exhaust: pipe along the floor, a muffler near the back, then the tip
    cyl("exhaust_pipe", (xf - 0.6, -0.15, zb + 0.02), ((xf + xr) / 2, -0.25, zb + 0.02), 0.028, EX)
    cyl("exhaust_pipe", ((xf + xr) / 2, -0.25, zb + 0.02), (xr + 0.3, ex_y, zb + 0.04), 0.028, EX)
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.11, depth=0.55, location=(xr - 0.45, ex_y, zb + 0.08), rotation=(0, math.pi / 2, 0))
    mu = bpy.context.active_object; mu.name = "muffler"; mu.scale = (1, 1.4, 1); mu.data.materials.append(EX)
    cyl("exhaust_pipe", (xr - 0.72, ex_y, zb + 0.08), (ex_end, ex_y, S.get("exhaust_z", zb + 0.06)), 0.028, EX)


# ------------------------------------------------------------------ mirrors, plates, interior
def box(name, loc, size, mat, bevel=0.02, sub=2, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.active_object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True)
    if bevel:
        b = o.modifiers.new("bev", "BEVEL"); b.width = bevel; b.segments = 3
    if sub:
        ss = o.modifiers.new("sub", "SUBSURF"); ss.levels = sub; ss.render_levels = sub
    apply_all(o)
    for pp in o.data.polygons: pp.use_smooth = True
    o.data.materials.append(mat); return o


def plate_texture(path, text):
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (600, 300), (236, 236, 228)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, 599, 299], outline=(40, 40, 60), width=8)
    d.rectangle([8, 8, 591, 52], fill=(30, 60, 120))
    try:
        f1 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34); f2 = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansCondensed-Bold.ttf", 118)
    except Exception:
        f1 = f2 = ImageFont.load_default()
    d.text((300, 30), "GLASS CITY", fill=(240, 240, 240), font=f1, anchor="mm")
    d.text((300, 175), text, fill=(25, 35, 70), font=f2, anchor="mm")
    im.save(path)


def plates(S, front_x, M, front_obj=None, rear_obj=None):
    path = "/tmp/photocar_plate.png"; plate_texture(path, S.get("plate", "GLC 4417"))
    m = bpy.data.materials.new("plate"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(path); nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.35; b.inputs["Metallic"].default_value = 0.3
    out = []
    for sgn, zc in ((1, S.get("plate_f", 0.40)), (-1, S.get("plate_r", 0.66))):
        T = bvh(front_obj if sgn > 0 else rear_obj) if (front_obj and rear_obj) else _BVH["t"]
        hit, nrm, _, _ = T.ray_cast(Vector((5 * sgn, 0, zc)), Vector((-sgn, 0, 0)))
        if hit is None: continue
        bpy.ops.mesh.primitive_plane_add(size=1, location=hit + Vector((0.017 * sgn, 0, 0)), rotation=(math.pi / 2, 0, math.pi / 2 if sgn > 0 else -math.pi / 2))
        pl = bpy.context.active_object; pl.name = "plate"; pl.scale = (0.305, 0.152, 1); bpy.ops.object.transform_apply(scale=True)
        pl.data.materials.append(m); out.append(pl)
        box("plate_frame", hit + Vector((0.007 * sgn, 0, 0)), (0.014, 0.33, 0.175), M["black"], bevel=0.004, sub=0)
    return out


def mirrors(S, front_x, M, paint):
    s0 = S.get("mirror_s", 1.86); x = front_x - s0; z = interp(S["belt"], s0) + 0.05
    for sgn in (1, -1):
        y = sgn * (S["W"] / 2 + 0.07)
        k = S.get("mirror_scale", 1.0); y = sgn * (S["W"] / 2 + 0.07 * k)
        box("mirror_cap", (x, y, z), (0.10 * k, 0.17 * k, 0.11 * k * S.get("mirror_tall", 1.0)), S.get("mirror_mat") or paint, bevel=0.035, sub=2)
        box("mirror_base", (x + 0.02, sgn * (S["W"] / 2 - 0.03), z - 0.03), (0.13, 0.09, 0.06), M["black"], bevel=0.01, sub=1)
        g = box("mirror_glass", (x - 0.051 * k, y, z), (0.004, 0.15 * k, 0.09 * k * S.get("mirror_tall", 1.0)), M["mirror"], bevel=0.02, sub=1)


def interior(S, front_x, M):
    """seats, dash, wheel and console: what you see through the glass"""
    fx = front_x; T = M["fabric"]; P = M["dash"]
    xs_f = fx - S.get("seat_f", 2.42); xs_r = fx - S.get("seat_r", 3.30); fl = S.get("floor", 0.36); dz = S.get("dash_z", 0.93)
    for yc in (0.36, -0.36):
        box("seat_cushion", (xs_f, yc, fl + 0.18), (0.50, 0.50, 0.13), T, bevel=0.04)
        box("seat_back", (xs_f - 0.24, yc, fl + 0.52), (0.13, 0.50, 0.62), T, bevel=0.05, rot=(0, math.radians(-14), 0))
        box("headrest", (xs_f - 0.32, yc, fl + 0.90), (0.09, 0.26, 0.17), T, bevel=0.04)
    box("rear_cushion", (xs_r, 0, fl + 0.17), (0.48, 1.30, 0.13), T, bevel=0.04)
    box("rear_back", (xs_r - 0.27, 0, fl + 0.50), (0.13, 1.30, 0.56), T, bevel=0.05, rot=(0, math.radians(-20), 0))
    box("console", ((xs_f + fx - S.get("dash_s", 1.86)) / 2, 0, fl + 0.18), (0.7, 0.20, 0.20), P, bevel=0.03)
    box("dash", (fx - S.get("dash_s", 1.86), 0, dz), (0.42, S["W"] - 0.16, 0.20), P, bevel=0.05, rot=(0, math.radians(-8), 0))
    box("floor", ((xs_f + xs_r) / 2, 0, fl), (2.2, S["W"] - 0.2, 0.04), M["carpet"], bevel=0, sub=0)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.19, minor_radius=0.016, location=(fx - S.get("dash_s", 1.86) - 0.16, S.get("wheel_y", 0.37), dz + 0.05), rotation=(0, math.radians(68), 0))
    w = bpy.context.active_object; w.name = "steering_wheel"; w.data.materials.append(M["black"])
    for pp in w.data.polygons: pp.use_smooth = True


PALETTE = [     # (share of the road, colour): the real US colour mix, most common first (linear RGB)
    (0.25, (0.80, 0.80, 0.79)), (0.19, (0.012, 0.012, 0.013)), (0.15, (0.12, 0.125, 0.13)), (0.13, (0.45, 0.46, 0.47)),
    (0.08, (0.02, 0.05, 0.16)), (0.01, (0.10, 0.16, 0.28)), (0.09, (0.32, 0.02, 0.02)), (0.02, (0.12, 0.01, 0.015)),
    (0.035, (0.38, 0.32, 0.22)), (0.015, (0.10, 0.06, 0.035)), (0.02, (0.03, 0.08, 0.04)), (0.01, (0.35, 0.27, 0.10))]


def car_paint(m, rgb, year=2010, random_paint=False):
    """metallic base with fine flake bumps, a glossy clear coat, and road grime that builds up low on the body.
    random_paint: every parked copy picks its colour from PALETTE and its own amount of dirt (Object Info Random)"""
    nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    for x in list(N):
        if x.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"): N.remove(x)
    b.inputs["Metallic"].default_value = 0.55; b.inputs["Roughness"].default_value = 0.32
    b.inputs["Coat Weight"].default_value = 1.0; b.inputs["Coat Roughness"].default_value = 0.025
    tc = N.new("ShaderNodeTexCoord")
    fl = N.new("ShaderNodeTexNoise"); fl.inputs["Scale"].default_value = 2200; fl.inputs["Detail"].default_value = 1
    L.new(tc.outputs["Object"], fl.inputs["Vector"])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.08; bp.inputs["Distance"].default_value = 0.0005
    L.new(fl.outputs["Fac"], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
    age = max(0.0, min(1.0, (2026 - year) / 20.0))
    low = N.new("ShaderNodeMapRange"); low.inputs["From Min"].default_value = 0.75; low.inputs["From Max"].default_value = 0.2
    low.inputs["To Min"].default_value = 0.0; low.inputs["To Max"].default_value = 0.10 + 0.35 * age
    L.new(sep.outputs["Z"], low.inputs["Value"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3; nz.inputs["Detail"].default_value = 8; L.new(tc.outputs["Object"], nz.inputs["Vector"])
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; L.new(low.outputs["Result"], mul.inputs[0]); L.new(nz.outputs["Fac"], mul.inputs[1])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.inputs["A"].default_value = (*rgb, 1); mx.inputs["B"].default_value = (0.18, 0.15, 0.11, 1)
    if random_paint:
        oi = N.new("ShaderNodeObjectInfo"); ramp = N.new("ShaderNodeValToRGB"); ramp.color_ramp.interpolation = "CONSTANT"
        E = ramp.color_ramp.elements
        # one stop per colour, at the running share of the road (each colour holds until the next stop)
        acc = 0.0; stops = []
        for share, col in PALETTE: stops.append((acc, col)); acc += share
        for e in list(E)[1:]: E.remove(e)
        E[0].position = 0.0; E[0].color = (*stops[0][1], 1)
        for p0, col in stops[1:]: e = E.new(min(p0, 0.999)); e.color = (*col, 1)
        L.new(oi.outputs["Random"], ramp.inputs["Fac"]); L.new(ramp.outputs["Color"], mx.inputs["A"])
        # a second number from the same random for how dirty this copy is (clean to filthy)
        r2 = N.new("ShaderNodeMath"); r2.operation = "MULTIPLY"; r2.inputs[1].default_value = 7.31; L.new(oi.outputs["Random"], r2.inputs[0])
        fr = N.new("ShaderNodeMath"); fr.operation = "FRACT"; L.new(r2.outputs[0], fr.inputs[0])
        dm = N.new("ShaderNodeMapRange"); dm.inputs["To Min"].default_value = 0.03; dm.inputs["To Max"].default_value = 0.12 + 0.5 * age
        L.new(fr.outputs[0], dm.inputs["Value"]); L.new(dm.outputs["Result"], low.inputs["To Max"])
    L.new(mul.outputs["Value"], mx.inputs["Factor"]); L.new(mx.outputs["Result"], b.inputs["Base Color"])
    rg = N.new("ShaderNodeMapRange"); rg.inputs["To Min"].default_value = 0.30; rg.inputs["To Max"].default_value = 0.85
    L.new(mul.outputs["Value"], rg.inputs["Value"]); L.new(rg.outputs["Result"], b.inputs["Roughness"])
    cw = N.new("ShaderNodeMapRange"); cw.inputs["To Min"].default_value = 1.0; cw.inputs["To Max"].default_value = 0.2
    L.new(mul.outputs["Value"], cw.inputs["Value"]); L.new(cw.outputs["Result"], b.inputs["Coat Weight"])


# ------------------------------------------------------------------ wheels
def lathe(name, prof, segs, mat):
    """revolve a profile [(r, y)] about the car's y axis (the axle) -> mesh object centred on the origin"""
    bm = bmesh.new(); rings = []
    for k in range(segs):
        a = 2 * math.pi * k / segs; ca, sa = math.cos(a), math.sin(a)
        rings.append([bm.verts.new((r * ca, y, r * sa)) for r, y in prof])
    for k in range(segs):
        A, B = rings[k], rings[(k + 1) % segs]
        for j in range(len(prof) - 1): bm.faces.new((A[j], B[j], B[j + 1], A[j + 1]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    return ob


def wheel(S, M):
    """one wheel at the origin, outer face toward +y: tyre (sidewall bulge, tread grooves), five-spoke alloy, disc"""
    R, rr, tw = S["tyre_r"], S["rim_r"], S["tyre_w"]; h = tw / 2
    # tyre profile from the inner bead round the tread to the outer bead (r, y)
    tp = [(rr + 0.012, -h * 0.80), (rr + 0.05, -h * 0.98), (R - 0.045, -h * 1.02), (R - 0.012, -h * 0.93), (R, -h * 0.80)]
    for g in (-0.45, 0.0, 0.45):                       # three circumferential grooves
        tp += [(R, h * g - 0.012), (R - 0.008, h * g - 0.008), (R - 0.008, h * g + 0.008), (R, h * g + 0.012)]
    tp += [(R, h * 0.80), (R - 0.012, h * 0.93), (R - 0.045, h * 1.02), (rr + 0.05, h * 0.98), (rr + 0.012, h * 0.80)]
    tyre = lathe("tyre", tp, 96, M["tyre"])
    # rim barrel and lip
    rim = lathe("rim_barrel", [(rr - 0.01, -h * 0.75), (rr, -h * 0.72), (rr, h * 0.70), (rr + 0.012, h * 0.74), (rr + 0.012, h * 0.80), (rr - 0.008, h * 0.82)], 96, M["rim"])
    # the face: a disc in polar cells, five spokes kept, windows between them cut away, then given depth
    NS, TWIN, NL = S.get("spokes", 5), S.get("twin", True), S.get("lugs", 5)
    bm = bmesh.new(); NR, NA = 14, 240; r0 = 0.05 if NL == 5 else 0.07; yf = h * 0.90
    # concave face: the hub sits ~4 cm deeper than the rim edge
    V = [[bm.verts.new((lerp(r0, rr - 0.004, i / (NR - 1)) * math.cos(2 * math.pi * k / NA), yf - 0.042 * (1 - i / (NR - 1)) ** 1.4,
                        lerp(r0, rr - 0.004, i / (NR - 1)) * math.sin(2 * math.pi * k / NA))) for k in range(NA)] for i in range(NR)]
    for i in range(NR - 1):
        for k in range(NA):
            a = 2 * math.pi * (k + 0.5) / NA; rad = lerp(r0, rr, (i + 0.5) / (NR - 1)); q = rad / rr
            ph = (a * NS / (2 * math.pi)) % 1.0
            # five twin spokes: two arms per fifth that split as they reach the rim
            split = (0.11 * max(0.0, (q - 0.30) / 0.70) ** 1.1) if TWIN else 0.0; arm = (0.26 - 0.10 * q) if TWIN else (0.30 - 0.04 * q)   # twin arms split toward the rim
            d1, d2 = abs(ph - (0.5 - split)), abs(ph - (0.5 + split))
            spoke = min(d1, d2) < arm / 2 or rad < (0.085 if NL == 5 else 0.105) or rad > rr - 0.024
            if spoke: bm.faces.new((V[i][k], V[i][(k + 1) % NA], V[i + 1][(k + 1) % NA], V[i + 1][k]))
    # hub disc in the middle
    c = bm.verts.new((0, yf + 0.004, 0))
    for k in range(NA): bm.faces.new((c, V[0][k], V[0][(k + 1) % NA]))
    loose = [v for v in bm.verts if not v.link_faces]; bmesh.ops.delete(bm, geom=loose, context="VERTS")
    me = bpy.data.meshes.new("rim_face"); bm.to_mesh(me); bm.free()
    face = bpy.data.objects.new("rim_face", me); bpy.context.scene.collection.objects.link(face); me.materials.append(M["rim"])
    so = face.modifiers.new("thick", "SOLIDIFY"); so.thickness = 0.03; so.offset = -1
    bv = face.modifiers.new("bev", "BEVEL"); bv.width = 0.004; bv.segments = 2; bv.limit_method = "ANGLE"
    apply_all(face)
    for p in face.data.polygons: p.use_smooth = True
    parts = [tyre, rim, face]
    # five lug nuts and a centre cap
    lr = 0.055 if NL == 5 else 0.0695          # 5 x 114.3 on cars, 6 x 139.7 on trucks
    for k in range(NL):
        a = 2 * math.pi * k / NL + math.pi / NL
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.012, depth=0.022, location=(lr * math.cos(a), yf + 0.012, lr * math.sin(a)), rotation=(math.pi / 2, 0, 0))
        n = bpy.context.active_object; n.data.materials.append(M["chrome"]); parts.append(n)
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.032 if NL == 5 else 0.05, depth=0.012 if NL == 5 else 0.03, location=(0, yf + 0.012, 0), rotation=(math.pi / 2, 0, 0))
    cap = bpy.context.active_object; cap.data.materials.append(M["rim"]); parts.append(cap)
    # brake disc and caliper behind the spokes
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.152, depth=0.028, location=(0, -0.03, 0), rotation=(math.pi / 2, 0, 0))
    dsc = bpy.context.active_object; dsc.data.materials.append(M["disc"]); parts.append(dsc)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.105, -0.005, 0.105), rotation=(0, math.radians(45), 0))
    cal = bpy.context.active_object; cal.scale = (0.045, 0.06, 0.10); cal.data.materials.append(M["caliper"]); parts.append(cal)
    with bpy.context.temp_override(active_object=tyre, selected_editable_objects=parts, object=tyre, selected_objects=parts):
        bpy.ops.object.join()
    tyre.name = "wheel"
    return tyre


def wheel_mats(S=None):
    M = {}; S = S or {}
    t = mat_plain("tyre_rubber", (0.025, 0.025, 0.026), 0.82)
    nt = t.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    # tread blocks: a voronoi cell pattern on the tread (bigger, deeper blocks on truck all-terrain tyres)
    vo = N.new("ShaderNodeTexVoronoi"); vo.feature = "DISTANCE_TO_EDGE"; vo.inputs["Scale"].default_value = 28 if S.get("type") == "pickup" else 55
    L.new(tc.outputs["Object"], vo.inputs["Vector"])
    st = N.new("ShaderNodeMath"); st.operation = "LESS_THAN"; st.inputs[1].default_value = 0.06; L.new(vo.outputs["Distance"], st.inputs[0])
    sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
    rr = N.new("ShaderNodeVectorMath"); rr.operation = "LENGTH"; cxz = N.new("ShaderNodeCombineXYZ")
    L.new(sep.outputs["X"], cxz.inputs["X"]); L.new(sep.outputs["Z"], cxz.inputs["Z"]); L.new(cxz.outputs[0], rr.inputs[0])
    on = N.new("ShaderNodeMath"); on.operation = "GREATER_THAN"; on.inputs[1].default_value = S.get("tyre_r", 0.34) - 0.02; L.new(rr.outputs["Value"], on.inputs[0])
    mm = N.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; L.new(st.outputs[0], mm.inputs[0]); L.new(on.outputs[0], mm.inputs[1])
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.9; bp.inputs["Distance"].default_value = 0.004; bp.invert = True
    L.new(mm.outputs[0], bp.inputs["Height"]); L.new(bp.outputs["Normal"], b.inputs["Normal"])
    M["tyre"] = t
    rim = S.get("rim", "chrome" if S.get("chrome_wheels") else "alloy")
    M["rim"] = {"chrome": lambda: mat_plain("alloy", (0.86, 0.86, 0.87), 0.05, metal=1.0),
                "steel": lambda: mat_plain("steel_wheel", (0.16, 0.16, 0.17), 0.45, metal=0.6),
                "dark": lambda: mat_plain("dark_alloy", (0.05, 0.05, 0.055), 0.25, metal=1.0)}.get(rim, lambda: mat_plain("alloy", (0.72, 0.73, 0.74), 0.16, metal=1.0))()
    M["chrome"] = mat_plain("chrome", (0.9, 0.9, 0.9), 0.06, metal=1.0)
    M["disc"] = mat_plain("brake_disc", (0.22, 0.21, 0.2), 0.55, metal=1.0)
    M["caliper"] = mat_plain("caliper", (0.08, 0.08, 0.085), 0.5, metal=0.3)
    return M


def place_wheels(S, xf, xr):
    M = wheel_mats(S); proto = wheel(S, M); out = []
    yw = S["W"] / 2 - 0.05 - S["tyre_w"] / 2
    for x in (xf, xr):
        for sgn in (1, -1):
            w = proto.copy(); w.data = proto.data; bpy.context.scene.collection.objects.link(w)
            w.location = (x, sgn * yw, S["tyre_r"]); w.rotation_euler = (0, 0, 0 if sgn > 0 else math.pi); out.append(w)
    bpy.data.objects.remove(proto)
    return out


# ------------------------------------------------------------------ preview scene
def preview(path, cam=(5.2, 4.0, 1.25), look=(0.2, 0, 0.6), lens=38, samples=64):
    SC = bpy.context.scene
    hdri = "/home/claude/photoreal/assets/hdri/kloofendal_48d_partly_cloudy_puresky/kloofendal_48d_partly_cloudy_puresky.hdr"
    w = bpy.data.worlds.new("w"); SC.world = w; w.use_nodes = True; nt = w.node_tree
    if os.path.exists(hdri):
        env = nt.nodes.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(hdri)
        nt.links.new(env.outputs["Color"], nt.nodes["Background"].inputs["Color"])
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0)); gp = bpy.context.active_object
    gm = bpy.data.materials.new("ground"); gm.use_nodes = True; gb = gm.node_tree.nodes["Principled BSDF"]
    gb.inputs["Base Color"].default_value = (0.16, 0.16, 0.155, 1); gb.inputs["Roughness"].default_value = 0.8; gp.data.materials.append(gm)
    asp = "/home/claude/Glass-city/textures/pbr/asphalt_02_diff.jpg"
    if os.path.exists(asp):
        nt2 = gm.node_tree; ti = nt2.nodes.new("ShaderNodeTexImage"); ti.image = bpy.data.images.load(asp)
        tc2 = nt2.nodes.new("ShaderNodeTexCoord"); mp2 = nt2.nodes.new("ShaderNodeMapping"); mp2.inputs["Scale"].default_value = (0.33, 0.33, 0.33)
        nt2.links.new(tc2.outputs["Object"], mp2.inputs["Vector"]); nt2.links.new(mp2.outputs["Vector"], ti.inputs["Vector"]); nt2.links.new(ti.outputs["Color"], gb.inputs["Base Color"])
    cd = bpy.data.cameras.new("cam"); cd.lens = lens; co = bpy.data.objects.new("cam", cd); SC.collection.objects.link(co)
    co.location = cam; co.rotation_euler = (Vector(look) - Vector(cam)).to_track_quat("-Z", "Y").to_euler(); SC.camera = co
    sun = bpy.data.lights.new("sun", "SUN"); sun.energy = 4.5; sun.angle = math.radians(1.5); so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(140)); SC.collection.objects.link(so)
    SC.render.engine = "CYCLES"; SC.cycles.samples = samples; SC.cycles.use_denoising = True
    SC.render.resolution_x, SC.render.resolution_y = 1280, 720; SC.view_settings.view_transform = "AgX"
    SC.render.filepath = path; bpy.ops.render.render(write_still=True)


def make_bed(S, front_x, paint, liner):
    """pickup bed: its own loft behind the cab, hollowed by a boolean box; the inside becomes bed liner"""
    s0 = S["cab_len"] + S["bed_gap"]; B = dict(S); B.update(S["bed"]); B["L"] = S["L"] - s0; B["s0"] = s0
    bed = mesh_from_rows("bed", body_surface(B, M=120), front_x - s0)
    bed.data.materials.append(paint); bed.data.materials.append(liner)
    bedl = mat_plain("bed_liner", (0.03, 0.03, 0.032), 0.85); bed.data.materials.append(bedl)
    x0, x1 = front_x - s0 - 0.06, front_x - S["L"] + 0.05; hw = S["W"] / 2 - 0.085
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, 0, 0.82 + 1.0)); c = bpy.context.active_object
    c.scale = (x0 - x1, 2 * hw, 2.0)
    bo = bed.modifiers.new("hollow", "BOOLEAN"); bo.operation = "DIFFERENCE"; bo.object = c; bo.solver = "EXACT"
    apply_all(bed); bpy.data.objects.remove(c)
    bm = bmesh.new(); bm.from_mesh(bed.data)
    for f in bm.faces:
        q = f.calc_center_median()
        if x1 - 0.002 < q.x < x0 + 0.002 and abs(q.y) < hw + 0.002 and q.z > 0.80: f.material_index = 2
    bm.to_mesh(bed.data); bm.free()
    return bed


def trim_b(S):
    """the second trim of a model: other wheels and an accessory that fits its kind"""
    if S.get("type") == "pickup": t = dict(acc=["toolbox"], rim="steel", chrome_wheels=False, spokes=8, twin=False)
    elif S.get("type") == "jeep": t = dict(acc=["roof_rack"], rim="dark")
    elif S.get("face", {}).get("hatch"): t = dict(acc=["roof_rails"], rim="dark", spokes=10, twin=False)
    else: t = dict(acc=["spoiler"], rim="dark", spokes=10, twin=False, tint=True)
    t.update(S.get("trim_b", {})); return t


def accessories(S, front_x, paint):
    """toolbox across a pickup bed, roof rails (and crossbars), a decklid spoiler"""
    acc = S.get("acc", []); L = S["L"]; W2 = S["W"] / 2
    if "toolbox" in acc:
        dp = mat_plain("diamond_plate", (0.62, 0.62, 0.63), 0.28, metal=1.0)
        nt = dp.node_tree; vo = nt.nodes.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 120
        tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; nt.links.new(vo.outputs["Distance"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
        rail = interp(S["bed"]["top"], 0.1)
        box("toolbox", (front_x - S["cab_len"] - S["bed_gap"] - 0.27, 0, rail + 0.11), (0.48, S["W"] - 0.06, 0.30), dp, bevel=0.01, sub=0)
    if "roof_rails" in acc or "roof_rack" in acc:
        d = S["dlo"]; s0, s1 = d[2][0] + 0.10, d[3][0] - 0.05; zt = max(z for _, z in S["top"])
        yr = W2 * S.get("roof_w", 0.8) - 0.06; BLK = mat_plain("rail_black", (0.02, 0.02, 0.022), 0.4, metal=0.3)
        for sgn in (1, -1):
            box("roof_rail", (front_x - (s0 + s1) / 2, sgn * yr, zt + 0.045), (s1 - s0, 0.035, 0.035), BLK, bevel=0.01, sub=1)
        if "roof_rack" in acc or True:
            for f in (0.3, 0.75):
                box("crossbar", (front_x - lerp(s0, s1, f), 0, zt + 0.075), (0.04, 2 * yr + 0.06, 0.025), BLK, bevel=0.008, sub=1)
    if "spoiler" in acc:
        zt = interp(S["top"], L - 0.12)
        box("spoiler", (-L / 2 + 0.10, 0, zt + 0.02), (0.10, S["W"] * 0.62, 0.03), paint, bevel=0.012, sub=2)


def join_painted(body):
    """every part in the body colour joins the body, so a parked copy gets one colour (Object Info Random)"""
    pm = body.data.materials[0]
    parts = [o for o in bpy.context.scene.objects if o is not body and o.type == "MESH" and any(m == pm for m in o.data.materials)]
    if parts:
        with bpy.context.temp_override(active_object=body, selected_editable_objects=[body] + parts, object=body, selected_objects=[body] + parts):
            bpy.ops.object.join()


def build(model, opts):
    S = dict(SPECS[model]); front_x = S["L"] / 2; WRAP[0] = S.get("wrap", 0.75)
    if opts.get("trim", "A") == "B": S.update(trim_b(S))
    pickup = S.get("type") == "pickup"
    if pickup:
        C = dict(S); C["L"] = S["cab_len"]
        rows = body_surface(C)
    else:
        rows = body_surface(S)
    body = mesh_from_rows("body", rows, front_x)
    smooth(body)
    body.data.materials.append(bpy.data.materials.new("paint")); body.data.materials.append(bpy.data.materials.new("liner_black"))
    xf, xr = cut_arches(body, S, front_x)
    outward(body); smooth(body)
    bed = None
    if pickup:
        bed = make_bed(S, front_x, body.data.materials[0], body.data.materials[1])
        cut_arches(bed, S, front_x); outward(bed); smooth(bed)
    black = body.data.materials[1]; black.use_nodes = True
    black.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.012, 0.012, 0.012, 1); black.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
    for o in liners(S, xf, xr): o.data.materials.append(black)
    R = glass_regions(body, S, front_x); print("regions", {k: len(v) for k, v in R.items()})
    GL, RUB = mat_glass(), mat_plain("rubber", (0.015, 0.015, 0.016), 0.6)
    trims = []
    allidx = R["side"] + R["front"] + R["rear"]
    # body faces painted gloss black on the B-pillar (blacked-out pillar)
    PIL = mat_plain("pillar_black", (0.01, 0.01, 0.011), 0.12, coat=1.0)
    for name in ("side", "front", "rear"):
        if not R[name]: continue
        g, loops = split_region(body, R[name], "glass_" + name, GL, delete=False)
        trims += loops
    bm = bmesh.new(); bm.from_mesh(body.data); bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[i] for i in sorted(set(allidx))], context="FACES"); bm.to_mesh(body.data); bm.free()
    trim_tube("glass_seal", trims, RUB)
    place_wheels(S, xf, xr)
    if pickup: pickup_details(body, bed, S, front_x)
    elif S.get("type") == "jeep": jeep_details(body, S, front_x)
    else: front_rear(body, S, front_x)
    if S.get("hardtop"):        # a black textured hardtop: every roof face above the side glass
        ht = mat_plain("hardtop", (0.02, 0.02, 0.022), 0.6)
        body.data.materials.append(ht); hi = len(body.data.materials) - 1
        for f in body.data.polygons:
            if f.center.z > S["belt_z"] + 0.04 and front_x - f.center.x > S["cowl"] + 0.22 and f.material_index == 0: f.material_index = hi
    paint = body.data.materials[0]; paint.use_nodes = True
    hexc = (opts.get("paint") if opts.get("paint", "random") != "random" else "#5b6470").lstrip("#"); rgb = tuple((int(hexc[k:k + 2], 16) / 255.0) ** 2.2 for k in (0, 2, 4))
    car_paint(paint, rgb, int(opts.get("year", 2010)), random_paint=opts.get("paint", "random") == "random")
    if S.get("tint"):
        g = bpy.data.materials.get("car_glass")
        if g: g.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 0.55
    M = {"black": mat_plain("trim_black2", (0.012, 0.012, 0.013), 0.4), "mirror": mat_plain("mirror", (0.9, 0.9, 0.9), 0.02, metal=1.0),
         "fabric": mat_plain("fabric", (0.045, 0.045, 0.05), 0.95), "dash": mat_plain("dash", (0.03, 0.03, 0.032), 0.6),
         "carpet": mat_plain("carpet", (0.03, 0.03, 0.03), 1.0)}
    mirrors(S, front_x, M, paint)
    if pickup or S.get("type") == "jeep": plates(S, front_x, M, bpy.data.objects["front_bumper"], bpy.data.objects["rear_bumper"])
    else: plates(S, front_x, M)
    interior(S, front_x, M)
    belt_trim(body, S, front_x)
    underbody(S, front_x, pickup)
    accessories(S, front_x, paint)
    join_painted(body)
    return body


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    model = a[0] if a else "halden_fairway"; out = a[1] if len(a) > 1 else "/tmp/car.glb"
    opts = dict(x.split("=", 1) for x in a[2:] if "=" in x)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build(model, opts)
    if out.endswith(".blend"):          # full materials (layered paint, grime): what the map links
        bpy.context.preferences.filepaths.save_version = 0
        for im in bpy.data.images:          # the plate is drawn at build time: keep it inside the file
            if im.filepath and im.filepath.startswith("/tmp"): im.pack()
        bpy.ops.wm.save_as_mainfile(filepath=out, compress=True); print("saved", out)
    if out.endswith(".glb"):
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=False, export_apply=True)
        print("exported", out, round(os.path.getsize(out) / 1e6, 1), "MB")
    if opts.get("preview"):
        kw = {"samples": int(opts.get("samples", 48))}
        if opts.get("cam"): kw["cam"] = tuple(map(float, opts["cam"].split(",")))
        preview(opts["preview"], **kw)
