"""The body of the GLASS CITY character builder as a signed-distance field (our own code).

A human in A-pose (arms 45 degrees down, feet hip-width apart), feet on z = 0, facing -y, symmetric in x. The skeleton
comes first: joint positions from height and the classic proportions (head = H / 7.6, shoulders at 0.818 H, hips at
0.53 H, knees at 0.285 H, upper arm 0.186 H, forearm 0.146 H, hand 0.108 H), adjusted by gender, age and the body
sliders. Then the masses hang on the bones like a sculpture: pelvis, belly, ribcage, chest (pecs or breasts),
trapezius, shoulder caps (deltoids), back (lats), glutes; limbs as tapered capsules with the big muscles laid on
(biceps, triceps, forearm, quads, hamstrings, calves); hands with palms, knuckles and three-jointed fingers; feet.
Fat and muscle change both size and shape (a belly, love handles, thicker neck; or a V torso and rounded muscles).

joints(prm) -> dict of named 3D points (the rig uses the same points), body_sdf(P, prm) -> distance.
The head (head.py) sits on the neck at joints["chin"].
"""
import numpy as np
from sdf import V, length, ellipsoid, capsule, round_cone, rbox, smin, smax, ssub, rot, xf, mirror_x, F
from head import head_sdf

BODY_DEFAULTS = dict(
    gender=1.0,          # 0 female .. 1 male
    height=1.78, age=30.0, weight=0.4, muscle=0.4,
    shoulders=0.5, chest=0.5, waist=0.5, hips=0.5, belly=0.0, butt=0.5, breasts=0.5,
    arm_len=0.5, leg_len=0.5, torso_len=0.5, neck_th=0.5, hand_size=0.5, foot_size=0.5,
    arm_size=0.5, thigh_size=0.5, calf_size=0.5, posture=0.0,
)


def bp(prm, k): return prm.get(k, BODY_DEFAULTS[k])


def joints(prm):
    g = lambda k: bp(prm, k)
    H = g("height"); m = g("gender")
    hh = H / (7.4 + 0.3 * m)                        # head height (women's heads are a little larger relative)
    tl = 1.0 + 0.06 * (g("torso_len") - 0.5); ll = 1.0 + 0.08 * (g("leg_len") - 0.5); al = 1.0 + 0.08 * (g("arm_len") - 0.5)
    hip_z = 0.53 * H * ll
    knee_z = 0.285 * H * ll
    ankle_z = 0.045 * H
    sh_z = H - hh - 0.07 * H * tl * 0.55 - 0.025 * H
    sh_x = (0.178 + 0.032 * m + 0.02 * (g("shoulders") - 0.5)) * H / 1.78
    hip_x = (0.085 + 0.01 * (1 - m) + 0.01 * (g("hips") - 0.5)) * H / 1.78
    J = dict(H=H, hh=hh)
    J["top"] = V(0, 0, H); J["chin"] = V(0, -0.005, H - hh)
    J["neck"] = V(0, 0.015, sh_z + 0.05 * H / 1.78); J["neck_base"] = V(0, 0.01, sh_z + 0.01)
    J["chest"] = V(0, 0.0, sh_z - 0.12 * H / 1.78); J["spine2"] = V(0, 0.02, sh_z - 0.1 * H / 1.78)
    J["waist"] = V(0, 0.01, hip_z + 0.17 * H * tl / 1.78); J["pelvis"] = V(0, 0.005, hip_z + 0.06 * H / 1.78)
    ua, fa, hd = 0.186 * H * al, 0.146 * H * al, 0.108 * H * (0.92 + 0.16 * g("hand_size"))
    a = np.radians(45)
    for s, sg in (("l", 1), ("r", -1)):
        sh = V(sg * sh_x, 0.01, sh_z)
        dvec = V(sg * np.sin(a), 0.0, -np.cos(a))
        el = sh + dvec * ua
        dv2 = V(sg * np.sin(a + np.radians(4)), -0.05, -np.cos(a + np.radians(4))); dv2 /= np.linalg.norm(dv2)
        wr = el + dv2 * fa
        J["clav_" + s] = V(sg * 0.02, -0.02, sh_z + 0.02)
        J["shoulder_" + s], J["elbow_" + s], J["wrist_" + s] = sh, el, wr
        J["hand_" + s] = wr + dv2 * hd * 0.45; J["hand_dir_" + s] = dv2; J["hand_len_" + s] = hd
        hp = V(sg * hip_x, 0.01, hip_z)
        kn = V(sg * (hip_x + 0.012), -0.005, knee_z)
        an = V(sg * (hip_x + 0.022), 0.012, ankle_z)
        J["hip_" + s], J["knee_" + s], J["ankle_" + s] = hp, kn, an
        J["toe_" + s] = V(sg * (hip_x + 0.035), an[1] - 0.15 * H / 1.78 * (0.94 + 0.12 * g("foot_size")), 0.012)
    return J


def hand_frame(J, s):
    wr = J["wrist_" + s]; dv = J["hand_dir_" + s]; L = J["hand_len_" + s]
    sg = 1 if s == "l" else -1
    # hand frame: along = fingers, normal = out of the back of the hand, across = toward the thumb
    along = dv; normal = V(sg, 0, 0) - along * np.dot(V(sg, 0, 0), along); normal /= np.linalg.norm(normal)
    across = np.cross(along, normal) * sg
    R = np.stack([across, along, normal], 1).astype(F)
    return wr, R, L


def hand_layout(J, s, fat):
    """finger chains in the hand frame: [(name, [joint points], [radii])], plus palm size; shared by the SDF and the rig"""
    wr, R, L = hand_frame(J, s)
    pw = 0.042 * L / 0.19 + 0.004 * fat; pl = 0.5 * L
    chains = []
    flen = [0.9, 1.0, 0.95, 0.76]
    for i, (nm, fx) in enumerate((("index", -0.75), ("middle", -0.25), ("ring", 0.25), ("pinky", 0.75))):
        x0 = fx * pw * 0.92; base = V(x0, pl * 1.03 - 0.004 * abs(fx), 0.002)
        ln = 0.095 * L / 0.19 * flen[i]; r = 0.0085 + 0.0015 * fat - 0.0008 * abs(fx)
        pts = [base]; rad = [r]; p = base
        dirv = V(fx * 0.06, 1.0, -0.05); dirv /= np.linalg.norm(dirv)
        for k, f in enumerate((0.45, 0.3, 0.25)):
            ang = np.radians((6, 10, 8)[k]); dirv = V(dirv[0], dirv[1] * np.cos(ang), dirv[2] - np.sin(ang) * 0.6); dirv /= np.linalg.norm(dirv)
            p = p + dirv * ln * f; r *= 0.88; pts.append(p); rad.append(r)
        chains.append((nm, pts, rad))
    t0 = V(-pw * 0.85, pl * 0.32, -0.006); tdir = V(-0.55, 0.75, -0.35); tdir /= np.linalg.norm(tdir)
    t1 = t0 + tdir * 0.042 * L / 0.19; tdir2 = V(-0.3, 0.9, -0.2); tdir2 /= np.linalg.norm(tdir2)
    t2 = t1 + tdir2 * 0.03; t3 = t2 + tdir2 * 0.026
    chains.append(("thumb", [t0, t1, t2, t3], [0.014, 0.0098, 0.0085, 0.0075]))
    return chains, pw, pl, wr, R


def hand_sdf(Q, J, s, prm, fat):
    """one hand: palm block, knuckles, four three-jointed fingers and the thumb; Q in world space"""
    chains, pw, pl, wr, R = hand_layout(J, s, fat)
    q = (Q - wr) @ R
    d = rbox(q, (0, pl * 0.55, 0), (pw, pl * 0.5, 0.0125 + 0.003 * fat), 0.011)
    d = smin(d, ellipsoid(q, (0, 0.008, 0), (0.026, 0.02, 0.017)), 0.012)            # wrist into palm
    for nm, pts, rad in chains:
        for k in range(len(pts) - 1):
            d = smin(d, round_cone(q, pts[k], pts[k + 1], rad[k] if nm != "thumb" or k else 0.014, rad[k + 1]), 0.003 if k else 0.008)
        if nm != "thumb":
            d = smin(d, ellipsoid(q, pts[0] + V(0, -0.004, 0.004), (0.0095, 0.008, 0.008)), 0.004)   # knuckle
    return d


def hand_points_world(J, s, fat):
    chains, pw, pl, wr, R = hand_layout(J, s, fat)
    return {nm: [wr + R @ p for p in pts] for nm, pts, rad in chains}


def bone_ell(P, c, a, b, r):
    """an ellipsoid laid along the bone a->b (radii r = (side, front, along)), centred at c"""
    za = np.asarray(b, np.float32) - np.asarray(a, np.float32); za = za / np.linalg.norm(za)
    ya = np.array([0, 1, 0], np.float32); ya = ya - za * ya.dot(za); ya = ya / np.linalg.norm(ya)
    xa = np.cross(ya, za)
    return ellipsoid(xf(P, np.asarray(c, np.float32), np.stack([xa, ya, za], 1)), (0, 0, 0), r)


def body_sdf(P, prm=None, head_prm=None, with_head=True):
    prm = prm or {}
    g = lambda k: bp(prm, k)
    J = joints(prm)
    H = J["H"]; s_ = H / 1.78
    m = g("gender"); fat = g("weight"); mus = g("muscle"); age = g("age")
    Pm = mirror_x(P)
    fem = 1 - m

    # ---------------- torso core: pelvis, belly, waist, ribcage
    pz, wz, cz = J["pelvis"][2], J["waist"][2], J["chest"][2]
    hipw = (0.114 + 0.055 * fem + 0.02 * (g("hips") - 0.5) + 0.03 * fat) * s_
    d = ellipsoid(P, (0, 0.012, pz), (hipw, 0.1 * s_ + 0.025 * fat, 0.11 * s_))
    waistw = (0.13 - 0.02 * fem + 0.02 * (g("waist") - 0.5) + 0.05 * fat) * s_
    d = smin(d, ellipsoid(P, (0, 0.012, wz), (waistw, 0.085 * s_ + 0.04 * fat, 0.12 * s_)), 0.06)
    ribw = (0.13 + 0.022 * m + 0.012 * (g("chest") - 0.5) + 0.02 * fat + 0.012 * mus * m) * s_
    d = smin(d, ellipsoid(P, (0, 0.015, cz - 0.02), (ribw, 0.1 * s_ + 0.015 * fat, 0.17 * s_)), 0.06)
    d = smin(d, ellipsoid(P, (0, 0.02, cz + 0.07 * s_), (ribw * (1.0 + 0.12 * m) + 0.01 * mus, 0.085 * s_, 0.09 * s_)), 0.05)   # upper chest / shoulder girdle
    # belly (fat and age), love handles
    bel = g("belly") + max(fat - 0.45, 0) * 1.4 + max(age - 40, 0) / 60 * 0.4
    if bel > 0:
        d = smin(d, ellipsoid(P, (0, -0.05 * s_ - 0.04 * bel * s_, wz - 0.03 * s_), (0.11 * s_ + 0.03 * bel, 0.06 * s_ + 0.05 * bel, 0.1 * s_ + 0.02 * bel)), 0.06)
        d = smin(d, ellipsoid(Pm, (waistw * 0.8, 0.02, pz + 0.06 * s_), (0.05 * bel + 0.02, 0.06, 0.05)), 0.05)
    # back: lats and the spine groove
    d = smin(d, ellipsoid(Pm, (0.08 * s_ + 0.01 * mus, 0.06 * s_, cz - 0.04), (0.06 + 0.02 * mus * m, 0.04, 0.13 * s_)), 0.05)
    d = ssub(d, capsule(P, (0, 0.125 * s_ + 0.01 * fat, cz + 0.08), (0, 0.11 * s_ + 0.02 * fat, pz + 0.05), 0.008), 0.02)
    # chest: pecs (men) / breasts (women)
    pec = 0.5 * mus + 0.3 * m
    # a broad flat slab with a lower edge (not a mound): wide, shallow, high on the ribcage, leaning to the shoulder
    pq = xf(Pm, V(0.066 * s_, -0.068 * s_ - 0.005 * pec, cz + 0.055 * s_), rot("y", -12))
    d = smin(d, ellipsoid(pq, (0, 0, 0), (0.085 * s_, 0.02 + 0.009 * pec + 0.008 * fat, 0.045 * s_)), 0.035)
    if fem > 0.2 and g("breasts") > 0:
        bs = (0.3 + 0.9 * g("breasts") + 0.5 * fat) * fem
        bc = V(0.075 * s_, -0.085 * s_ - 0.02 * bs, cz + 0.0 - 0.02 * bs)
        d = smin(d, ellipsoid(Pm, tuple(bc), (0.055 + 0.02 * bs, 0.04 + 0.035 * bs, 0.05 + 0.02 * bs)), 0.035)
    # abdominal wall (subtle six-pack hint for muscular men, flat for others)
    # glutes
    gl = 0.2 + 0.5 * (g("butt") - 0.5) + 0.6 * fem + 0.3 * fat
    d = smin(d, ellipsoid(Pm, (0.06 * s_, 0.075 * s_ + 0.02 * gl, pz - 0.06 * s_), (0.07 + 0.015 * gl, 0.05 + 0.025 * gl, 0.085)), 0.04)

    # ---------------- shoulders, trapezius, neck
    shx = J["shoulder_l"][0]; shz = J["shoulder_l"][2]
    d = smin(d, capsule(Pm, (0.0, 0.03, shz + 0.035), (shx - 0.02, 0.02, shz + 0.02), 0.045 + 0.01 * mus), 0.05)   # trapezius / clavicle line
    _sh, _el = J["shoulder_l"], J["elbow_l"]
    d = smin(d, bone_ell(Pm, _sh + (_el - _sh) * 0.1 + V(0, 0.004, 0.012), _sh, _el, (0.044 + 0.01 * mus * (0.5 + m), 0.048 + 0.01 * mus, 0.07)), 0.04)  # deltoid
    nk = (0.048 + 0.008 * m + 0.01 * (g("neck_th") - 0.5) + 0.012 * fat + 0.006 * mus * m) * s_
    ntop = J["chin"] + (V(0, 0.04, -0.06 * J["hh"] / 0.23) if with_head else V(0, 0.035, -0.005))
    d = smin(d, round_cone(P, J["neck_base"] - V(0, 0, 0.04), ntop, nk * 1.08, nk * 0.88), 0.03)   # with a head: stops under the jaw (the head brings its own throat)

    # ---------------- arms
    for s in ("l",):
        sh, el, wr = J["shoulder_" + s], J["elbow_" + s], J["wrist_" + s]
        ar = (0.047 + 0.008 * (g("arm_size") - 0.5) + 0.012 * fat + 0.008 * mus * m) * s_
        d = smin(d, round_cone(Pm, sh, el, ar, ar * 0.78), 0.03)
        # biceps (front) and triceps (back)
        mid = sh + (el - sh) * 0.55
        d = smin(d, bone_ell(Pm, mid + V(0, -0.012, 0.0), sh, el, (0.03 + 0.008 * mus * m, 0.026 + 0.01 * mus * m, 0.075)), 0.025)
        d = smin(d, bone_ell(Pm, sh + (el - sh) * 0.42 + V(0, 0.014, 0), sh, el, (0.03, 0.026 + 0.008 * mus, 0.08)), 0.025)
        fr = ar * 0.78
        d = smin(d, round_cone(Pm, el, wr, fr, 0.027 * s_ + 0.003 * fat), 0.035)
        d = smin(d, bone_ell(Pm, el + (wr - el) * 0.3 + V(0, -0.003, 0), el, wr, (fr * 0.9 + 0.004 * mus, fr * 0.78, 0.075)), 0.03)  # forearm belly
        d = smin(d, hand_sdf(Pm, J, s, prm, fat), 0.012)

    # ---------------- legs
    for s in ("l",):
        hp, kn, an, toe = J["hip_" + s], J["knee_" + s], J["ankle_" + s], J["toe_" + s]
        th = (0.08 + 0.012 * (g("thigh_size") - 0.5) + 0.03 * fat + 0.01 * mus + 0.012 * fem) * s_
        d = smin(d, round_cone(Pm, hp + V(0, 0, 0.02), kn, th, 0.052 * s_ + 0.008 * fat), 0.05)
        d = smin(d, ellipsoid(Pm, tuple(hp + (kn - hp) * 0.45 + V(0.006, -0.025, 0)), (th * 0.75, th * 0.6 + 0.006 * mus, 0.16 * s_)), 0.03)  # quads
        d = smin(d, ellipsoid(Pm, tuple(kn + V(0, -0.03, 0.005)), (0.032, 0.02, 0.03)), 0.015)                                   # kneecap
        cf = (0.05 + 0.008 * (g("calf_size") - 0.5) + 0.012 * fat + 0.006 * mus) * s_
        d = smin(d, round_cone(Pm, kn, an + V(0, 0, 0.02), 0.046 * s_ + 0.006 * fat, 0.03 * s_), 0.03)
        d = smin(d, ellipsoid(Pm, tuple(kn + (an - kn) * 0.3 + V(0, 0.025, 0)), (cf * 0.85, cf * 0.8, 0.1 * s_)), 0.03)        # calf
        # foot: heel, arch, ball, toes
        d = smin(d, ellipsoid(Pm, tuple(an + V(0, 0.02, -0.02)), (0.03, 0.035, 0.035)), 0.02)                                     # heel
        fdir = toe - an; flen = np.linalg.norm(fdir[:2])
        d = smin(d, round_cone(Pm, an + V(0, 0.015, -0.025), V(toe[0], toe[1] + 0.03, 0.022), 0.03, 0.028), 0.03)
        d = smin(d, rbox(Pm, (toe[0], toe[1] + 0.045, 0.02), (0.042, 0.04, 0.019), 0.017), 0.02)
        d = smax(d, -P[..., 2] - 0.0, 0.004) if False else d
    d = smax(d, -P[..., 2], 0.006)                         # flat soles
    if with_head:
        c = J["chin"]
        Ph = P - V(0, c[1] + 0.005, c[2])
        sc = J["hh"] / 0.23
        d = smin(d, head_sdf(Ph / sc, head_prm or {}) * sc, 0.03)
    return d
