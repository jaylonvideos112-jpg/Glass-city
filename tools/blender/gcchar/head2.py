"""GLASS CITY head, version 2: a smooth surface fitted through measured facial landmarks (our own code).

Why: version 1 built the head from blended blobs (signed-distance primitives) and looked like it. Professional
character makers start from one carefully shaped head and only move it within the range real faces have. Here the
shape comes from adult soft-tissue anthropometry (3-D photogrammetry norms: face height N-Me ~120 mm, Sn-Me ~67,
mouth width 51 / 47 mm, nasal width 37 / 31, biocular 90 / 87, intercanthal 32.5 / 31.4, mandible width 114 / 108;
lips 2-4 mm behind the nose-chin line, ~5 mm labiomental groove; head length ~195, breadth ~152, height ~232).

The head is star-shaped about a centre point inside it (the classic cylindrical / spherical range-scan form): every
direction from the centre meets the skin once, so the surface is a radius over the sphere of directions. That radius
is a smooth interpolation (polyharmonic radial basis on the sphere) through ~170 landmark points, which is the
"sculpted" part, plus sharp details added on top: the lid opening onto the eyeball, the lid crease, the mouth line,
the philtrum, the alar crease, nostrils and the nasolabial fold. Ears are separate meshes (ears.py).

Space: metres; x = character's left, -y = forward (face), z up; z = 0 at menton (chin bottom), y = 0 at the
tragion (ear opening) plane. Sliders move landmarks (see SLIDERS) and the surface is re-fitted, so every change stays
smooth and face-like.
"""
import numpy as np

C = np.array([0.0, -0.004, 0.092], np.float64)      # the head's centre (rays start here)
EYE_R = 0.0120

# ----------------------------------------------------------------- landmarks (adult male average), x >= 0 only
# name: (x, y, z). Points with x > 0 are mirrored.
LM_M = {
    # midline profile, chin to crown to nape
    "throat3": (0, -0.034, -0.060), "throat2": (0, -0.036, -0.032), "throat": (0, -0.042, -0.012),
    "subment": (0, -0.060, -0.005),
    "me": (0, -0.076, 0.000), "gn": (0, -0.087, 0.006), "pg": (0, -0.0925, 0.0145), "B": (0, -0.0865, 0.0255),
    "li": (0, -0.0965, 0.0375), "sto_l": (0, -0.094, 0.0435), "sto_u": (0, -0.0955, 0.0458),
    "ls": (0, -0.0995, 0.0515), "A": (0, -0.0945, 0.0590), "sn": (0, -0.0955, 0.0655),
    "col": (0, -0.1045, 0.0710), "prn": (0, -0.1120, 0.0780), "suptip": (0, -0.1075, 0.0880),
    "rhin": (0, -0.1000, 0.1000), "dors": (0, -0.0945, 0.1100), "n": (0, -0.0895, 0.1185),
    "g": (0, -0.0960, 0.1330), "f1": (0, -0.0955, 0.1500), "f2": (0, -0.0905, 0.1720), "tr": (0, -0.0800, 0.1900),
    "f3": (0, -0.0600, 0.2120), "f4": (0, -0.0300, 0.2270), "v": (0, 0.0050, 0.2340), "c1": (0, 0.0450, 0.2260),
    "c2": (0, 0.0780, 0.2050), "c3": (0, 0.0960, 0.1780), "op": (0, 0.1010, 0.1500), "c4": (0, 0.0950, 0.1200),
    "inion": (0, 0.0840, 0.0960), "nape": (0, 0.0700, 0.0700), "nk1": (0, 0.0640, 0.0400), "nk2": (0, 0.0610, 0.0000),
    "nk3": (0, 0.0600, -0.0400), "nk4": (0, 0.0600, -0.0700),
    # eye region (eyeball centre is EYE below)
    "en": (0.0163, -0.0805, 0.1120), "ex": (0.0452, -0.0665, 0.1145),
    "lid_u": (0.0310, -0.0848, 0.1180), "lid_u2": (0.0225, -0.0835, 0.1170), "lid_u3": (0.0395, -0.0800, 0.1180),
    "fold": (0.0310, -0.0820, 0.1255), "sulcus": (0.0300, -0.0830, 0.1300),
    "lid_l": (0.0310, -0.0845, 0.1065), "lid_l2": (0.0230, -0.0830, 0.1075), "lid_l3": (0.0395, -0.0795, 0.1080),
    "trough": (0.0270, -0.0850, 0.0990), "lidcheek": (0.0390, -0.0805, 0.0995),
    "brow1": (0.0180, -0.0935, 0.1340), "brow2": (0.0340, -0.0905, 0.1375), "brow3": (0.0490, -0.0820, 0.1370),
    "orb_lat": (0.0535, -0.0705, 0.1130), "temple1": (0.0640, -0.0560, 0.1400), "temple2": (0.0715, -0.0320, 0.1520),
    "fore_l": (0.0300, -0.0885, 0.1580), "fore_l2": (0.0520, -0.0740, 0.1650), "fore_l3": (0.0300, -0.0815, 0.1900),
    # nose
    "dors_s": (0.0068, -0.0912, 0.1100), "dors_s2": (0.0080, -0.0955, 0.0950), "nwall": (0.0125, -0.0858, 0.1000),
    "nwall2": (0.0150, -0.0880, 0.0860), "lob": (0.0070, -0.1085, 0.0795), "tipdef": (0.0050, -0.1105, 0.0805), "tipunder": (0.0055, -0.1060, 0.0735), "ala": (0.0183, -0.0945, 0.0715),
    "ala_t": (0.0155, -0.0965, 0.0790), "sbal": (0.0118, -0.0915, 0.0655), "sill": (0.0070, -0.1005, 0.0690),
    "nl_top": (0.0215, -0.0900, 0.0790),
    # cheeks
    "infraorb": (0.0300, -0.0830, 0.0950), "zyg_p": (0.0530, -0.0690, 0.0975), "zy": (0.0680, -0.0420, 0.1000),
    "cheek": (0.0360, -0.0830, 0.0760), "cheek2": (0.0460, -0.0720, 0.0800), "nl_mid": (0.0270, -0.0890, 0.0570),
    "buccal": (0.0480, -0.0650, 0.0580), "cheek_lat": (0.0650, -0.0400, 0.0720),
    # mouth
    "ls_s": (0.0120, -0.0975, 0.0500), "cph": (0.0053, -0.0955, 0.0630), "ch": (0.0256, -0.0880, 0.0450),
    "li_s": (0.0120, -0.0950, 0.0390), "ll_below": (0.0150, -0.0885, 0.0290), "modiolus": (0.0330, -0.0815, 0.0450),
    "ul_side": (0.0200, -0.0925, 0.0560),
    # chin and jaw
    "chin_s": (0.0140, -0.0895, 0.0140), "chin_s2": (0.0250, -0.0775, 0.0120), "jaw1": (0.0400, -0.0570, 0.0180),
    "jaw2": (0.0510, -0.0310, 0.0250), "go": (0.0565, -0.0060, 0.0350), "ujaw1": (0.0400, -0.0350, 0.0040),
    "ujaw2": (0.0280, -0.0550, 0.0000), "ramus": (0.0610, -0.0200, 0.0600),
    # round the ear (the ear itself is a separate mesh)
    "tragion": (0.0675, 0.0000, 0.1000), "ear_up": (0.0700, 0.0050, 0.1350), "ear_back": (0.0640, 0.0250, 0.1000),
    "ear_low": (0.0600, 0.0050, 0.0750), "mastoid": (0.0560, 0.0300, 0.0700),
    # cranium
    "eu": (0.0780, 0.0200, 0.1700), "cr1": (0.0745, -0.0200, 0.1780), "cr2": (0.0620, 0.0600, 0.1900),
    "cr3": (0.0520, -0.0600, 0.2000), "cr4": (0.0420, 0.0300, 0.2220), "cr5": (0.0660, 0.0700, 0.1500),
    "cr6": (0.0560, 0.0760, 0.1100), "cr7": (0.0420, 0.0880, 0.1250), "cr8": (0.0450, -0.0200, 0.2200),
    "cr9": (0.0700, 0.0450, 0.1250),
    # neck
    "nks1": (0.0580, 0.0050, 0.0050), "nks2": (0.0570, 0.0050, -0.0500), "nkf": (0.0420, -0.0280, -0.0300),
    "nkb": (0.0450, 0.0420, -0.0300), "nks3": (0.0570, 0.0050, -0.0750),
}
EYE_M = (0.0310, -0.0715, 0.1125)


def female(L):
    """the female average from the male one (study: nasal width 31 vs 37 mm, mandible 108 vs 114, mouth 47 vs 51,
    smaller nasal, supraorbital and chin prominence in women): narrower and less projecting nose, softer brow ridge
    and forehead, smaller jaw and chin, fuller lips and cheeks, slightly higher brows; overall size is set by the body"""
    F = {k: np.array(v, np.float64) for k, v in L.items()}
    nose = ("ala", "ala_t", "sbal", "nwall", "nwall2", "lob", "sill", "dors_s", "dors_s2", "tipdef", "tipunder")
    for k, v in F.items():
        v[0] *= 0.96
        if k in nose: v[0] *= 0.86
        if k in ("go", "jaw1", "jaw2", "ramus", "ujaw1", "ujaw2"): v[0] *= 0.93
        if k in ("chin_s", "chin_s2"): v[0] *= 0.88
        if k in ("ch", "modiolus", "ls_s", "li_s"): v[0] *= 0.95
        if k in ("g", "brow1", "brow2", "brow3"): v[1] += 0.0045; v[2] += 0.002
        if k in ("n",): v[1] += 0.0015
        if k in ("prn", "suptip", "col", "lob", "tipdef", "tipunder"): v[1] += 0.0045; v[2] += 0.002
        if k in ("rhin", "dors", "dors_s", "dors_s2"): v[1] += 0.003
        if k in ("ls", "li", "ls_s", "li_s"): v[1] -= 0.0015
        if k == "ls": v[2] += 0.001
        if k == "li": v[2] -= 0.001
        if k in ("pg", "gn", "chin_s"): v[1] += 0.003
        if k in ("me", "gn", "pg", "chin_s", "chin_s2", "subment"): v[2] += 0.003
        if k in ("cheek", "zyg_p", "infraorb", "cheek2"): v[1] -= 0.002
        if k in ("f1", "f2", "fore_l", "fore_l3"): v[1] -= 0.003
        if k.startswith("throat") or k in ("nkf", "nks1", "nks2", "nks3", "nkb"): v[0] *= 0.9
    return F


def mirrored(L):
    P, N = [], []
    for k, v in L.items():
        v = np.asarray(v, np.float64)
        P.append(v); N.append(k)
        if v[0] > 1e-6:
            P.append(v * np.array([-1, 1, 1])); N.append(k + "_r")
    return np.array(P), N


# ----------------------------------------------------------------- spherical RBF fit
def fit(P, smooth=5e-6):
    d = P - C; r = np.linalg.norm(d, axis=1); u = d / r[:, None]
    n = len(u)
    K = np.linalg.norm(u[:, None] - u[None], axis=-1) ** 3
    A = np.zeros((n + 4, n + 4)); A[:n, :n] = K + np.eye(n) * smooth; A[:n, n] = 1; A[:n, n + 1:] = u
    A[n, :n] = 1; A[n + 1:, :n] = u.T
    rhs = np.zeros(n + 4); rhs[:n] = r
    w = np.linalg.solve(A, rhs)
    return u, w


def radius(U, model):
    u, w = model; n = len(u)
    out = np.empty(len(U))
    for i in range(0, len(U), 8000):
        q = U[i:i + 8000]
        out[i:i + 8000] = (np.linalg.norm(q[:, None] - u[None], axis=-1) ** 3) @ w[:n] + w[n] + q @ w[n + 1:]
    return out


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def seg_dist2(px, pz, a, b):
    """distance in the front (x, z) plane from points to segment a-b, and position along it"""
    ax, az = a; bx, bz = b; dx, dz = bx - ax, bz - az
    t = np.clip(((px - ax) * dx + (pz - az) * dz) / (dx * dx + dz * dz), 0, 1)
    return np.hypot(px - (ax + t * dx), pz - (az + t * dz)), t


# ----------------------------------------------------------------- details on top of the fitted surface
def details(P, U, R, L, eye, prm):
    """returns the new radius along each ray: lid opening, creases, nostrils, mouth line"""
    x, y, z = P[:, 0], P[:, 1], P[:, 2]; ax = np.abs(x)
    g = lambda k, d=0.5: prm.get(k, d)
    dr = np.zeros(len(R))
    # mouth line (stomion): a narrow groove between the corners, deeper in the middle
    chx, chz = L["ch"][0], L["ch"][2]
    stz = 0.5 * (L["sto_l"][2] + L["sto_u"][2])
    zl = stz + (chz - stz) * (ax / chx) ** 2 - 0.0012 * (ax / chx) ** 2      # corners turn down a touch
    inm = sstep(chx + 0.001, chx - 0.003, ax) * sstep(-0.06, -0.08, y)
    dr -= 0.0032 * np.exp(-((z - zl) / 0.0011) ** 2) * inm
    # lip borders (vermilion "white roll"): a fine ridge
    tp = np.clip(1 - (ax / chx) ** 2, 0, 1) ** 0.55
    ub = stz + (L["ls"][2] + 0.0012 - stz) * tp + 0.0010 * np.exp(-((ax - 0.0053) / 0.0028) ** 2) * tp
    dr += 0.0005 * np.exp(-((z - ub) / 0.0009) ** 2) * inm
    lb = stz - (stz - L["li"][2] + 0.0042) * tp
    dr += 0.0004 * np.exp(-((z - lb) / 0.001) ** 2) * inm
    # philtrum groove and columns
    ph = sstep(L["ls"][2] + 0.001, L["ls"][2] + 0.003, z) * sstep(L["sn"][2] - 0.0005, L["sn"][2] - 0.004, z)
    dr -= 0.0007 * np.exp(-(x / 0.0028) ** 2) * ph * (y < -0.085)
    # nasolabial fold: the cheek sits ~1.5 mm proud of the lip along a line from the ala to past the mouth corner
    a = (L["ala"][0] + 0.002, L["ala"][2] - 0.002); b = (L["ch"][0] + 0.0075, L["ch"][2] - 0.010)
    d2, t = seg_dist2(ax, z, a, b)
    sd = ax - (a[0] + t * (b[0] - a[0]))                     # signed: + on the cheek side
    along = sstep(0.0, 0.12, t) * sstep(1.0, 0.85, t) * sstep(-0.06, -0.075, y)
    amp = 0.0006 + 0.0016 * g("nasolabial", 0.4)
    dr += amp * along * (np.tanh(sd / 0.0018) * 0.5 + 0.2) * np.exp(-(sd / 0.009) ** 2)
    # alar crease: groove round the wing of the nose
    ac = np.array([L["ala"][0] - 0.0025, L["ala"][1] + 0.001, L["ala"][2] + 0.0005])
    da = np.sqrt((ax - ac[0]) ** 2 + ((z - ac[2]) * 1.0) ** 2)
    ring = np.exp(-((da - 0.0062) / 0.0011) ** 2) * (ax > ac[0] - 0.002) * (y < -0.08) * (z > L["sn"][2] - 0.003) * (z < ac[2] + 0.009)
    dr -= 0.0016 * ring
    # nostrils: two pits on the underside of the nose
    for s in (1, -1):
        nc = np.array([s * 0.0068 * (L["ala"][0] / 0.0183), L["sill"][1] - 0.0005, L["sill"][2] + 0.0004])
        q = (P - nc) / np.array([0.0040, 0.0060, 0.0030])
        dr -= 0.0035 * np.exp(-np.sum(q * q, 1) * 1.2)
    # eyes: upper lid crease, then the lid opening wraps back onto the eyeball
    for s in (1, -1):
        E = np.array([s * eye[0], eye[1], eye[2]])
        en, ex = L["en"], L["ex"]
        u_ = (ax - en[0]) / (ex[0] - en[0])                       # 0 inner corner .. 1 outer corner
        zmid = en[2] + (ex[2] - en[2]) * u_
        inside_u = (u_ > 0) & (u_ < 1)
        bell = np.clip(np.sin(np.pi * np.clip(u_, 0, 1)), 0, 1)
        sideok = (x * s > 0)
        eo = g("eye_open") + 0.35 * (1 - float(prm.get("gender", 1.0)))
        top = zmid + (0.0058 + 0.0025 * (eo - 0.5)) * bell ** 0.75 * (1 - 0.18 * (u_ - 0.35))
        bot = zmid - (0.0039 + 0.001 * (eo - 0.5)) * bell ** 0.9
        crease = top + 0.0045 + 0.0015 * g("lid_fold")
        dr -= (0.0009 + 0.0006 * g("lid_fold")) * np.exp(-((z - crease) / 0.0011) ** 2) * bell * sideok * (y < -0.06)
        # lid margins: slight rolls
        dr += 0.0005 * np.exp(-((z - top - 0.0007) / 0.0009) ** 2) * bell * sideok * (y < -0.06)
        # opening: inside the almond the surface drops behind the eyeball (which is drawn on its own)
        m = inside_u & (z < top) & (z > bot) & sideok & (y < -0.055)
        if m.any():
            # depth of the eyeball along each ray minus a little: the skin tucks in under the lids
            o = C - E; Ud = U[m]
            bq = Ud @ o; cq = o @ o - (EYE_R - 0.0012) ** 2
            disc = bq * bq - cq
            tin = -bq - np.sqrt(np.maximum(disc, 0))
            soft = np.minimum(sstep(0, 0.0009, top[m] - z[m]), sstep(0, 0.0009, z[m] - bot[m]))
            soft = np.minimum(soft, np.minimum(sstep(0, 0.04, u_[m]), sstep(1, 0.96, u_[m])))
            target = np.where(disc > 0, tin, R[m] - 0.004)
            dr[m] += (np.minimum(target, R[m]) - R[m]) * soft
    return R + dr


# ----------------------------------------------------------------- sliders
SLIDERS = {
    # name: list of (landmark, axis, metres per unit); unit range -1 .. 1 is about +-2 SD
    "nose_len": [("prn", 2, -0.004), ("col", 2, -0.004), ("suptip", 2, -0.003), ("lob", 2, -0.004), ("ala_t", 2, -0.002)],
    "nose_proj": [("prn", 1, -0.004), ("col", 1, -0.003), ("suptip", 1, -0.003), ("lob", 1, -0.0035), ("rhin", 1, -0.002)],
    "nose_w": [("ala", 0, 0.003), ("ala_t", 0, 0.0025), ("sbal", 0, 0.002), ("lob", 0, 0.0015), ("nwall2", 0, 0.002)],
    "bridge": [("dors", 1, -0.003), ("rhin", 1, -0.003), ("n", 1, -0.002), ("dors_s", 1, -0.002)],
    "hump": [("rhin", 1, -0.003)],
    "mouth_w": [("ch", 0, 0.003), ("modiolus", 0, 0.003), ("ls_s", 0, 0.0015), ("li_s", 0, 0.0015)],
    "lips": [("ls", 1, -0.002), ("li", 1, -0.002), ("ls_s", 1, -0.0015), ("li_s", 1, -0.0015), ("ls", 2, 0.0015), ("li", 2, -0.0015)],
    "chin_proj": [("pg", 1, -0.004), ("gn", 1, -0.004), ("me", 1, -0.003), ("chin_s", 1, -0.003)],
    "chin_len": [("pg", 2, -0.004), ("gn", 2, -0.004), ("me", 2, -0.004), ("chin_s", 2, -0.003), ("subment", 2, -0.004)],
    "jaw_w": [("go", 0, 0.005), ("jaw2", 0, 0.004), ("jaw1", 0, 0.003), ("ramus", 0, 0.004)],
    "cheekbones": [("zyg_p", 0, 0.003), ("zyg_p", 1, -0.003), ("zy", 0, 0.003), ("cheek2", 1, -0.002)],
    "cheeks": [("cheek", 1, -0.003), ("buccal", 0, 0.004), ("buccal", 1, -0.003), ("nl_mid", 1, -0.0015), ("cheek_lat", 0, 0.003)],
    "brow": [("g", 1, -0.003), ("brow1", 1, -0.003), ("brow2", 1, -0.003), ("brow3", 1, -0.002)],
    "forehead": [("f1", 1, 0.004), ("f2", 1, 0.007), ("tr", 1, 0.009), ("fore_l", 1, 0.004), ("fore_l3", 1, 0.006)],
    "head_w": [("eu", 0, 0.005), ("cr1", 0, 0.005), ("cr2", 0, 0.004), ("temple2", 0, 0.003), ("cr9", 0, 0.004)],
    "head_l": [("op", 1, 0.006), ("c3", 1, 0.006), ("c4", 1, 0.005), ("c2", 1, 0.005), ("cr5", 1, 0.004)],
    "eye_depth": [("lid_u", 1, 0.002), ("lid_l", 1, 0.002), ("fold", 1, 0.002), ("sulcus", 1, 0.003)],
    "neck": [("nks1", 0, 0.006), ("nks2", 0, 0.006), ("nks3", 0, 0.006), ("nkf", 0, 0.005), ("nkb", 0, 0.005),
             ("throat2", 1, -0.004), ("nk3", 1, 0.004)],
    "fat": [("buccal", 0, 0.006), ("cheek_lat", 0, 0.006), ("ujaw1", 2, -0.006), ("ujaw2", 2, -0.007),
            ("subment", 2, -0.007), ("throat", 1, -0.008), ("jaw1", 0, 0.004), ("cheek", 1, -0.002), ("nks1", 0, 0.006)],
}


def landmarks(prm=None):
    prm = prm or {}
    g = float(prm.get("gender", 1.0))
    M = {k: np.array(v, np.float64) for k, v in LM_M.items()}
    F = female(LM_M)
    L = {k: M[k] * g + F[k] * (1 - g) for k in M}
    for name, moves in SLIDERS.items():
        a = float(prm.get(name, 0.0))
        if a:
            for k, ax, m in moves: L[k][ax] += a * m
    eye = np.array(EYE_M, np.float64)
    eye[0] = L["en"][0] + (L["ex"][0] - L["en"][0]) * 0.52
    eye[1] = 0.5 * (L["lid_u"][1] + L["lid_l"][1]) + EYE_R + 0.0012
    return L, eye


def build(prm=None, nth=320, nph=240, ph_min=-72.0, dens=0.0):
    """vertices (n, 3), quad faces (m, 4) and the per-vertex (theta, phi) grid of the head + neck stub"""
    L, eye = landmarks(prm)
    P, _ = mirrored(L)
    model = fit(P)
    # angular grid: theta round the vertical axis (0 = front), phi elevation; denser over the face
    th = np.linspace(-np.pi, np.pi, nth, endpoint=False)
    th = th - dens * np.sin(th)                                # denser over the face, sparser at the back
    # elevation rows: denser across the face band (brow to chin), via the inverse of a density curve
    pg = np.linspace(ph_min, 89.5, 4000)
    dn = 1.0 + 1.6 * np.exp(-((pg - 8.0) / 28.0) ** 2)
    cdf = np.cumsum(dn); cdf = (cdf - cdf[0]) / (cdf[-1] - cdf[0])
    phs = np.radians(np.interp(np.linspace(0, 1, nph), cdf, pg))
    TH, PH = np.meshgrid(th, phs, indexing="xy")
    U = np.stack([np.sin(TH) * np.cos(PH), -np.cos(TH) * np.cos(PH), np.sin(PH)], -1).reshape(-1, 3)
    R = radius(U, model)
    Pts = C + U * R[:, None]
    R = details(Pts, U, R, L, eye, prm or {})
    V = C + U * R[:, None]
    # quads (wrap in theta), plus a cap fan at the top
    idx = np.arange(nph * nth).reshape(nph, nth)
    a = idx[:-1, :]; b = np.roll(idx[:-1, :], -1, 1); c = np.roll(idx[1:, :], -1, 1); d = idx[1:, :]
    F = np.stack([a, b, c, d], -1).reshape(-1, 4)
    top = len(V); V = np.vstack([V, C + np.array([0, 0, 1.0]) * radius(np.array([[0, 0, 1.0]]), model)])
    caps = np.stack([idx[-1], np.roll(idx[-1], -1), np.full(nth, top), np.full(nth, top)], -1)
    return V.astype(np.float32), F, caps, L, eye


def field(prm=None):
    """a distance-like function of head-space points: + outside the skin, - inside (radial difference along the
    ray from the centre; close to the true distance where the skin faces the centre). For hair and clothes."""
    L, eye = landmarks(prm)
    P, _ = mirrored(L)
    model = fit(P)

    def f(Q):
        Q = np.asarray(Q, np.float64); sh = Q.shape[:-1]; Q = Q.reshape(-1, 3)
        d = Q - C; r = np.linalg.norm(d, axis=1); u = d / np.maximum(r, 1e-9)[:, None]
        return ((r - radius(u, model)) * 0.92).reshape(sh).astype(np.float32)
    return f
