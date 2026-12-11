"""The head and neck of the GLASS CITY character builder, as a signed-distance field (our own code).

Built like a sculptor would: the bony masses first (cranium, brow ridge, cheekbones and zygomatic arches, maxilla,
mandible with its ramus, angle and chin), then the soft masses over them (temples, cheeks, the muzzle round the mouth,
lips, nose cartilage, eyelids round the eyeballs), then the cuts (mouth line, nostrils, eye openings, the groove under
the lower lip, the ear's bowl). Units are metres; the chin's lowest point is z = 0, the face looks toward -y and the
head is symmetric in x (asymmetry comes later from small offsets).

Proportions start from adult averages (head height 23 cm, length 19.5 cm, breadth 15 cm, eyes at half height,
interpupillary 6.3 cm, mouth 5 cm wide, nose 5 cm long) and every number is a parameter in HEAD_DEFAULTS so face
sliders are just parameter changes. `head_sdf(P, prm)` returns the distance; `eye_centres(prm)` places the eyeballs.
"""
import numpy as np
from sdf import V, length, ellipsoid, capsule, round_cone, rbox, smin, smax, ssub, rot, xf, mirror_x, F

HEAD_DEFAULTS = dict(
    # overall
    head_w=1.0, head_l=1.0, head_h=1.0, jaw_w=1.0, chin_len=1.0,
    # cranium
    crown=0.0, back_head=0.0, forehead_slope=0.0, forehead_h=0.0, temples=0.5,
    # brow
    brow_ridge=0.5, brow_h=0.0, brow_fwd=0.0,
    # eyes (fissure)
    eye_space=0.0, eye_h=0.0, eye_size=1.0, eye_open=0.5, eye_tilt=0.0, eye_depth=0.5, lid_fold=0.5, eye_bags=0.3,
    # nose
    nose_len=0.0, nose_w=0.5, nose_bridge=0.5, nose_tip=0.5, nose_proj=0.5, nose_hump=0.0, nostril_flare=0.5,
    nose_tip_up=0.0,
    # cheeks
    cheekbones=0.5, cheek_full=0.4, cheek_hollow=0.0,
    # mouth
    mouth_w=0.5, lip_upper=0.5, lip_lower=0.55, mouth_h=0.0, mouth_proj=0.5, lip_corners=0.0, cupid=0.5,
    # jaw and chin
    jaw_angle=0.5, jaw_line=0.5, chin_w=0.5, chin_proj=0.5, chin_cleft=0.0,
    # ears
    ear_size=0.5, ear_out=0.4,
    # neck
    neck_w=0.5, neck_len=0.5, adams_apple=0.5, double_chin=0.0,
    # soft tissue / age
    fat=0.3, age=0.3,
)


def P_(prm, k): return prm.get(k, HEAD_DEFAULTS[k])


def eye_centres(prm):
    sp = 0.0315 + 0.004 * P_(prm, "eye_space"); z = 0.116 + 0.006 * P_(prm, "eye_h")
    dep = -0.0745 + 0.004 * (P_(prm, "eye_depth") - 0.5)
    r = 0.0121 * P_(prm, "eye_size")
    return [(sp, dep, z), (-sp, dep, z)], r


def head_sdf(P, prm=None):
    prm = prm or {}
    g = lambda k: P_(prm, k)
    W, L, H = g("head_w"), g("head_l"), g("head_h")
    # global proportion: scale the input space (keeps every feature in step)
    Q = P / V(W, L, H)
    Qm = mirror_x(Q)
    fat = g("fat"); age = g("age")

    # ---------------- cranium
    d = ellipsoid(Q, (0, 0.012 + 0.004 * g("back_head"), 0.138 + 0.004 * g("crown")), (0.074, 0.098 + 0.004 * g("back_head"), 0.094 + 0.006 * g("crown")))
    # flatter, wider sides of the skull (parietal) and a fuller occiput
    d = smin(d, rbox(Q, (0, 0.02, 0.15), (0.056, 0.07, 0.06), 0.05), 0.035)
    d = smin(d, ellipsoid(Q, (0, 0.06 + 0.006 * g("back_head"), 0.125), (0.06, 0.05, 0.065)), 0.02)
    # frontal bone: the forehead plane, sloping back with forehead_slope
    fs = g("forehead_slope"); fh = g("forehead_h")
    d = smin(d, ellipsoid(xf(Q, (0, -0.062 + 0.006 * fs, 0.168 + 0.006 * fh), rot("x", -12 - 10 * fs)), (0, 0, 0), (0.06, 0.04, 0.05)), 0.02)
    # temples: a shallow hollow behind the brow
    d = ssub(d, ellipsoid(Qm, (0.081, -0.045, 0.138), (0.012, 0.03, 0.026)), 0.012 + 0.01 * g("temples"))

    # ---------------- brow ridge (supraorbital) and glabella
    bz = 0.141 + 0.005 * g("brow_h"); by = -0.088 - 0.004 * g("brow_fwd")
    br = 0.0085 + 0.006 * g("brow_ridge")
    d = smin(d, capsule(Qm, (0.0, by + 0.002, bz - 0.002), (0.046, by + 0.011, bz + 0.002), br), 0.016)
    d = smin(d, capsule(Qm, (0.046, by + 0.011, bz + 0.002), (0.062, by + 0.03, bz - 0.006), br * 0.8), 0.014)

    # ---------------- eye sockets (orbits): hollow under the brow, round the eyeball
    ((ex, ey, ez), _), er = eye_centres(prm)
    dep = g("eye_depth")
    sock = ellipsoid(Qm, (ex, ey - 0.008 + 0.003 * dep, ez + 0.001), (0.0205, 0.014 + 0.003 * dep, 0.0155))
    d = ssub(d, sock, 0.006)

    # ---------------- cheekbones (zygoma) and the arches back to the ear
    cb = g("cheekbones")
    d = smin(d, ellipsoid(Qm, (0.048, -0.062 + 0.002 * cb, 0.097), (0.018 + 0.005 * cb, 0.016, 0.012)), 0.022)
    d = smin(d, capsule(Qm, (0.052, -0.05, 0.099), (0.06, -0.018, 0.101), 0.003 + 0.002 * cb), 0.016)
    # ---------------- maxilla / midface block under the eyes and round the nose
    d = smin(d, ellipsoid(Q, (0, -0.07, 0.088), (0.043, 0.03, 0.032)), 0.02)

    # ---------------- mandible: ramus, angle (gonion), body, chin
    jw = 0.0435 * g("jaw_w") + 0.004 * (g("jaw_line") - 0.5)
    ja = g("jaw_angle")
    gon = (jw, 0.0 - 0.004 * ja, 0.032 + 0.006 * (0.5 - ja))
    cl = g("chin_len"); chz = 0.0 + 0.0
    chin_c = (0.0, -0.0865 - 0.006 * (g("chin_proj") - 0.5), 0.017 * cl)
    cw = 0.017 + 0.006 * (g("chin_w") - 0.5)
    d = smin(d, capsule(Qm, (jw - 0.004, 0.006, 0.09), gon, 0.012), 0.016)                         # ramus
    d = smin(d, capsule(Qm, gon, (cw, chin_c[1] + 0.006, 0.012 * cl), 0.0112 + 0.002 * g("jaw_line")), 0.018)  # body
    d = smin(d, ellipsoid(Q, chin_c, (cw + 0.008, 0.0125, 0.0165 * cl)), 0.014)                   # mental protuberance
    if g("chin_cleft") > 0:
        d = ssub(d, capsule(Q, (0, chin_c[1] - 0.012, 0.006), (0, chin_c[1] - 0.012, 0.024), 0.0018 * g("chin_cleft")), 0.004)

    # ---------------- soft masses: cheeks (buccal fat + masseter), the muzzle round the mouth
    cf = g("cheek_full") + 0.6 * fat
    d = smin(d, ellipsoid(Qm, (0.04, -0.059, 0.08), (0.017 + 0.007 * cf, 0.022, 0.028)), 0.02)
    d = smin(d, ellipsoid(Qm, (0.044, -0.026, 0.058), (0.012 + 0.005 * cf, 0.026, 0.028)), 0.018)        # masseter
    if g("cheek_hollow") > 0:
        d = ssub(d, ellipsoid(Qm, (0.05, -0.055, 0.06), (0.012, 0.012, 0.016)), 0.012 * g("cheek_hollow"))
    mz = 0.047 + 0.004 * g("mouth_h"); mp = g("mouth_proj")
    d = smin(d, ellipsoid(Q, (0, -0.0715 - 0.004 * (mp - 0.5), mz + 0.003), (0.034, 0.019, 0.03)), 0.02)   # muzzle (orbicularis)

    # ---------------- lips
    mw = 0.0295 + 0.004 * (g("mouth_w") - 0.5)
    lu, ll = g("lip_upper"), g("lip_lower")
    yl = -0.0948 - 0.004 * (mp - 0.5)
    def lip(zc, half_t, proj, width, droop):
        """a lip as a lens wrapped round the dental arch: thickest in the middle, tapering into the corners"""
        x = Q[..., 0] / width
        taper = np.sqrt(np.clip(1 - x ** 4, 0, 1))          # even fullness across, tapering only at the corners
        arch = 0.016 * x * x                                     # the corners sit back on the curve of the teeth
        zc_ = zc - droop * x * x
        dz = np.abs(Q[..., 2] - zc_) - half_t * (0.25 + 0.75 * taper)
        front = yl - proj * (0.35 + 0.65 * taper) + arch
        dy = front - Q[..., 1]                                   # >0 in front of the lip's face
        back = Q[..., 1] - (yl + 0.014 + arch)
        dx = np.abs(Q[..., 0]) - width
        return smax(smax(smax(dz, dy, 0.003), back, 0.002), dx, 0.004)
    upper = lip(mz + 0.0046, 0.0046 + 0.0018 * lu, 0.0062 + 0.0022 * lu, mw, 0.0016)
    lower = lip(mz - 0.0058, 0.0056 + 0.002 * ll, 0.0058 + 0.0024 * ll, mw * 0.88, -0.0008)
    d = smin(d, smin(upper, lower, 0.0015), 0.0035)
    # cupid's bow: two small bumps on the upper lip's edge
    d = smin(d, ellipsoid(Qm, (0.0038, yl - 0.0055, mz + 0.0072), (0.0045, 0.0025, 0.002 * (0.5 + g("cupid")))), 0.002)
    # the mouth line: a thin cut between the lips, curving down at the corners with lip_corners < 0
    mq = Q.copy(); mq[..., 2] = mq[..., 2] - (mz - 0.0012 + 0.0018 * g("lip_corners") * (mq[..., 0] / mw) ** 2)
    slit = rbox(mq, (0, yl - 0.002, 0), (mw * 0.98, 0.011, 0.0006), 0.0005)
    d = smax(d, -slit, 0.0012)
    # the dip under the lower lip (mentolabial sulcus) and the philtrum groove
    d = ssub(d, capsule(Q, (-0.012, yl + 0.003, mz - 0.0145), (0.012, yl + 0.003, mz - 0.0145), 0.0035), 0.006)
    d = ssub(d, capsule(Q, (0, yl - 0.0012, mz + 0.012), (0, yl - 0.0018, mz + 0.021), 0.0018), 0.003)

    # ---------------- nose: bridge (nasal bone + cartilage), tip, wings (alae), nostrils
    nl = 1.0 + 0.12 * g("nose_len"); np_ = g("nose_proj"); nw = g("nose_w")
    nasion = (0.0, -0.094, 0.125)
    tip = (0.0, -0.117 - 0.008 * (np_ - 0.5), 0.125 - 0.047 * nl + 0.004 * g("nose_tip_up"))
    d = smin(d, round_cone(Q, nasion, tip, 0.0055 + 0.002 * g("nose_bridge"), 0.0075 + 0.002 * nw), 0.008)
    if g("nose_hump") > 0:
        d = smin(d, ellipsoid(Q, (0, -0.104 - 0.002 * g("nose_hump"), 0.103), (0.005, 0.004, 0.008)), 0.004)
    nt = g("nose_tip")
    d = smin(d, ellipsoid(Q, (tip[0], tip[1] + 0.003, tip[2] - 0.002), (0.0095 + 0.003 * nt, 0.0105, 0.0095 + 0.002 * nt)), 0.005)
    ala_x = 0.0125 + 0.004 * nw + 0.002 * g("nostril_flare")
    d = smin(d, ellipsoid(Qm, (ala_x, tip[1] + 0.012, tip[2] - 0.004), (0.0055 + 0.002 * nw, 0.0095, 0.0062)), 0.009)
    # nostrils from below, and the crease where the wing meets the cheek (alar groove)
    d = ssub(d, ellipsoid(Qm, (0.0068 + 0.002 * nw, tip[1] + 0.007, tip[2] - 0.0085), (0.0038 + 0.001 * nw, 0.0058, 0.0028)), 0.0015)
    d = ssub(d, capsule(Qm, (ala_x + 0.006, tip[1] + 0.015, tip[2] + 0.004), (ala_x + 0.005, tip[1] + 0.017, tip[2] - 0.008), 0.0011), 0.003)

    # ---------------- eyelids: a skin shell round each eyeball with an almond opening
    eo = g("eye_open"); tilt = g("eye_tilt")
    lid = length(Qm - V(ex, ey, ez)) - (er + 0.0012)
    lid = np.abs(lid + 0.001) - 0.0011                         # a shell 2.2 mm thick hugging the ball
    lq = Qm - V(ex, ey, ez)
    u = np.clip(lq[..., 0] / 0.0152, -1.2, 1.2) - 0.06        # across the fissure (inner corner a little lower)
    v = lq[..., 2] - 0.0018 * tilt * u
    top = (0.0015 + 0.0018 * eo) * np.clip(1 - u * u, 0, 1) ** 0.7
    bot = -(0.0042 + 0.0012 * eo) * np.clip(1 - u * u, 0, 1) ** 0.85
    opening = np.maximum(np.maximum(v - top, bot - v), lq[..., 1] - 0.0)  # inside the almond, front half only
    lid = smax(lid, -opening, 0.0008)
    d = smin(d, lid, 0.0045)
    # upper-lid fold (a soft crease) and the bag under the eye
    d = ssub(d, capsule(Qm, (ex - 0.011, ey - 0.006, ez + 0.0105 + 0.002 * g("lid_fold")), (ex + 0.012, ey - 0.002, ez + 0.0095 + 0.002 * g("lid_fold")), 0.0012), 0.002)
    eb = g("eye_bags") + 0.4 * age
    d = smin(d, ellipsoid(Qm, (ex + 0.002, ey - 0.008, ez - 0.0125), (0.012, 0.0045, 0.0045 + 0.002 * eb)), 0.003 + 0.002 * eb)

    # ---------------- ears
    es = 0.9 + 0.2 * g("ear_size"); eout = g("ear_out")
    eq = xf(Qm, (0.069, 0.014, 0.104), rot("z", 4 + 12 * eout) @ rot("x", -14))
    eq = eq / V(1, es, es)
    ear = ellipsoid(eq, (0.002, 0, 0), (0.0055, 0.016, 0.029))
    ear = smin(ear, capsule(eq, (0.006, -0.012, -0.018), (0.006, -0.012, 0.012), 0.004), 0.004)    # front of the helix
    ear = smin(ear, capsule(eq, (0.007, 0.004, 0.026), (0.007, 0.015, 0.0), 0.0045), 0.005)       # helix rim top / back
    ear = smin(ear, ellipsoid(eq, (0.002, 0.0, -0.026), (0.005, 0.009, 0.008)), 0.004)            # lobe
    ear = ssub(ear, ellipsoid(eq, (0.0105, -0.002, -0.002), (0.0045, 0.0095, 0.014)), 0.003)      # concha (bowl)
    d = smin(d, ear, 0.004)

    # ---------------- neck, throat, Adam's apple, the jaw's underside
    nwd = 0.046 + 0.01 * (g("neck_w") - 0.5) + 0.01 * fat
    nlen = g("neck_len")
    d = smin(d, round_cone(Q, (0, 0.03, 0.06), (0, 0.032, -0.09 - 0.02 * nlen), nwd * 0.92, nwd), 0.018)
    d = smin(d, capsule(Qm, (0.03, 0.0, 0.02), (0.045, 0.045, -0.07), 0.016), 0.02)                 # sternocleidomastoid
    if g("adams_apple") > 0:
        d = smin(d, ellipsoid(Q, (0, -0.0155, -0.03), (0.0085, 0.0065, 0.012 * g("adams_apple"))), 0.014)
    dc = g("double_chin") + 0.8 * max(fat - 0.5, 0)
    if dc > 0:
        d = smin(d, ellipsoid(Q, (0, -0.045, 0.005), (0.03, 0.025, 0.014 * dc)), 0.012)
    # undo the proportion scaling (keeps distances roughly metric)
    return d * min(W, L, H)


def blur_weight(P, prm=None):
    """where the head may be melted smooth (1) and where features must stay crisp (0): eyes, lids, nose, lips, ears"""
    prm = prm or {}
    (e1, e2), er = eye_centres(prm)
    Qm = mirror_x(P)
    keep = np.zeros(P.shape[:-1], np.float32)
    def bump(c, r):
        return np.clip(1.0 - length((Qm - V(*c)) / V(*r)), 0, 1)
    keep = np.maximum(keep, bump(e1, (0.026, 0.026, 0.02)))
    keep = np.maximum(keep, bump((0.0, -0.11, 0.09), (0.03, 0.04, 0.05)))     # nose
    keep = np.maximum(keep, bump((0.0, -0.09, 0.047), (0.034, 0.03, 0.02)))   # lips
    keep = np.maximum(keep, bump((0.072, 0.012, 0.104), (0.02, 0.03, 0.045)))  # ears
    return np.clip(1.0 - keep * 2.2, 0, 1)


def landmarks(prm=None):
    """the face's control points in head space (the same formulas head_sdf uses), for the landmark warp that moves
    the template's eyes, nose, mouth, jaw and ears to this character before it is projected onto the surface
    (make_character.py); returns an (n, 3) array, left/right pairs mirrored"""
    prm = prm or {}
    g = lambda k: P_(prm, k)
    S = np.array([g("head_w"), g("head_l"), g("head_h")], np.float32)
    ((ex, ey, ez), _), er = eye_centres(prm)
    bz = 0.141 + 0.005 * g("brow_h"); by = -0.088 - 0.004 * g("brow_fwd")
    nl = 1.0 + 0.12 * g("nose_len"); np_ = g("nose_proj")
    tip = (0.0, -0.117 - 0.008 * (np_ - 0.5), 0.125 - 0.047 * nl + 0.004 * g("nose_tip_up"))
    ala_x = 0.0125 + 0.004 * g("nose_w") + 0.002 * g("nostril_flare")
    mz = 0.047 + 0.004 * g("mouth_h"); mp = g("mouth_proj")
    mw = 0.0295 + 0.004 * (g("mouth_w") - 0.5); yl = -0.0948 - 0.004 * (mp - 0.5)
    jw = 0.0435 * g("jaw_w") + 0.004 * (g("jaw_line") - 0.5); ja = g("jaw_angle")
    gon = (jw, -0.004 * ja, 0.032 + 0.006 * (0.5 - ja))
    cl = g("chin_len"); chin_c = (0.0, -0.0865 - 0.006 * (g("chin_proj") - 0.5), 0.017 * cl)
    cb = g("cheekbones")
    pts = [(0, ey + 0.004, ez + 0.0), (0, -0.094, 0.125), tip, (0, tip[1] + 0.012, tip[2] - 0.006),
           (0, yl - 0.008, mz + 0.006), (0, yl - 0.007, mz - 0.007), (0, chin_c[1] - 0.012, chin_c[2]),
           (0, -0.06, 0.2), (0, 0.012, 0.232), (0, 0.11, 0.14)]
    pairs = [(ex, ey - er * 0.9, ez), (ex + er * 1.05, ey + 0.002, ez), (ex - er * 1.05, ey + 0.002, ez + 0.001),
             (ex, ey - er * 0.7, ez + er * 0.75), (ex, ey - er * 0.7, ez - er * 0.8),
             (0.03, by + 0.004, bz + 0.004), (ala_x + 0.006, tip[1] + 0.012, tip[2] - 0.004),
             (mw, yl + 0.016, mz), gon, (0.048, -0.075, 0.097 + 0.0 * cb), (0.073, 0.014, 0.104), (0.07, 0.0, 0.17)]
    for p in pairs: pts += [p, (-p[0], p[1], p[2])]
    return np.array(pts, np.float32) * S


def landmark_warp(P, L0, L1, anchors=None):
    """move points P by the smooth (biharmonic RBF + affine) displacement that takes landmarks L0 to L1;
    anchors: extra points that must not move"""
    if anchors is not None and len(anchors):
        L0 = np.vstack([L0, anchors]); L1 = np.vstack([L1, anchors])
    D = L1 - L0
    if np.abs(D).max() < 1e-7: return P
    n = len(L0)
    K = np.linalg.norm(L0[:, None] - L0[None], axis=-1)
    A = np.zeros((n + 4, n + 4), np.float64); A[:n, :n] = K; A[:n, n] = 1; A[:n, n + 1:] = L0
    A[n, :n] = 1; A[n + 1:, :n] = L0.T
    rhs = np.zeros((n + 4, 3)); rhs[:n] = D
    w = np.linalg.lstsq(A + np.eye(n + 4) * 1e-9, rhs, rcond=None)[0]
    out = P.copy()
    for i in range(0, len(P), 20000):
        q = P[i:i + 20000]
        k = np.linalg.norm(q[:, None] - L0[None], axis=-1)
        out[i:i + 20000] = q + k @ w[:n] + w[n] + q @ w[n + 1:]
    return out.astype(np.float32)
