"""Signed-distance building blocks for the GLASS CITY character builder (our own code, no add-ons).

Everything works on numpy arrays of points P with shape (..., 3), in metres. Negative = inside.
Shapes: sphere, ellipsoid (approximate, good near the surface), capsule, round cone (tapered capsule), rounded box,
torus. Blends: smooth union / subtraction / intersection with a blend radius k (polynomial smooth-min), so forms melt
into each other like sculpted clay. `xf` moves points into a shape's local frame (translate + rotate).
"""
import numpy as np

F = np.float32


def V(*a): return np.array(a, dtype=F)


def length(p): return np.sqrt(np.sum(p * p, axis=-1))


def sphere(P, c, r): return length(P - V(*c)) - r


def ellipsoid(P, c, r):
    """Inigo Quilez's bounded ellipsoid distance: exact on the surface, a good estimate near it"""
    q = (P - V(*c)) / V(*r)
    k0 = length(q); k1 = length(q / V(*r))
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def capsule(P, a, b, r):
    a = V(*a); b = V(*b); pa = P - a; ba = b - a
    h = np.clip(np.sum(pa * ba, -1) / np.dot(ba, ba), 0, 1)
    return length(pa - ba * h[..., None]) - r


def round_cone(P, a, b, ra, rb):
    """capsule whose radius goes from ra at a to rb at b (linear along the axis; fine for limbs and nose bridges)"""
    a = V(*a); b = V(*b); pa = P - a; ba = b - a
    h = np.clip(np.sum(pa * ba, -1) / np.dot(ba, ba), 0, 1)
    return length(pa - ba * h[..., None]) - (ra + (rb - ra) * h)


def rbox(P, c, half, r):
    q = np.abs(P - V(*c)) - V(*half) + r
    return length(np.maximum(q, 0)) + np.minimum(np.max(q, -1), 0) - r


def smin(a, b, k):
    if k <= 0: return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def smax(a, b, k): return -smin(-a, -b, k)


def ssub(a, b, k):
    """a minus b, blended"""
    return smax(a, -b, k)


def rot(axis, deg):
    t = np.radians(deg); c, s = np.cos(t), np.sin(t)
    if axis == "x": return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], F)
    if axis == "y": return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], F)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], F)


def xf(P, c, R=None):
    """points into a local frame centred at c, rotated by R (local = R^T (P - c))"""
    q = P - V(*c)
    return q if R is None else q @ R


def mirror_x(P):
    """fold the left half onto the right: build one side, get both"""
    Q = P.copy(); Q[..., 0] = np.abs(Q[..., 0]); return Q
