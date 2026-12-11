"""Turn a signed-distance function into a triangle mesh (marching cubes on a sampled grid, our own pipeline).

sdf_to_mesh(fn, lo, hi, step) samples fn on a regular grid (in slabs, to keep memory down), runs marching cubes
(scikit-image) and returns (verts, faces) in metres. Only for building the template and for previews: game
characters reuse one template mesh whose vertices are projected onto each character's surface (project_to_sdf).
"""
import numpy as np
from skimage import measure


def sample(fn, lo, hi, step, slab=24):
    lo = np.asarray(lo, np.float32); hi = np.asarray(hi, np.float32)
    n = np.ceil((hi - lo) / step).astype(int) + 1
    xs = lo[0] + np.arange(n[0], dtype=np.float32) * step
    ys = lo[1] + np.arange(n[1], dtype=np.float32) * step
    zs = lo[2] + np.arange(n[2], dtype=np.float32) * step
    out = np.empty((n[0], n[1], n[2]), np.float32)
    for k0 in range(0, n[2], slab):
        zz = zs[k0:k0 + slab]
        X, Y, Z = np.meshgrid(xs, ys, zz, indexing="ij")
        out[:, :, k0:k0 + slab] = fn(np.stack([X, Y, Z], -1))
    return out, lo


def sdf_to_mesh(fn, lo, hi, step, smooth=None):
    """smooth: optional fn(points) -> blur weight 0..1 (1 = melt forms together with a ~4 mm blur, 0 = keep crisp);
    a blurred field is the smooth union of everything near it, which takes the lumps out of primitive sculpting"""
    vol, lo = sample(fn, lo, hi, step)
    if smooth is not None:
        from scipy import ndimage
        n = vol.shape
        xs, ys, zs = [lo[i] + np.arange(n[i], dtype=np.float32) * step for i in range(3)]
        w = np.empty_like(vol)
        for k0 in range(0, n[2], 24):
            X, Y, Z = np.meshgrid(xs, ys, zs[k0:k0 + 24], indexing="ij")
            w[:, :, k0:k0 + 24] = smooth(np.stack([X, Y, Z], -1))
        vb = ndimage.gaussian_filter(vol, 0.0042 / step)
        vm = ndimage.gaussian_filter(vol, 0.0016 / step)
        vol = vol + (vb - vol) * w        # crisp at the features, melted elsewhere
    v, f, n, _ = measure.marching_cubes(vol, 0.0, spacing=(step, step, step))
    return v + lo, f


def project_to_sdf(verts, fn, iters=4, eps=2e-4):
    """move each vertex onto fn's zero surface along the field's gradient (Newton steps)"""
    p = verts.astype(np.float32).copy()
    for _ in range(iters):
        d = fn(p)
        g = np.stack([(fn(p + np.array(e, np.float32) * eps) - d) / eps for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], -1)
        gl = np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-6)
        p -= (d[..., None] * g / gl / gl)
    return p


def blurred_field(fn, lo, hi, step, smooth, sigma=0.0042):
    """sample fn on a grid over [lo, hi], blur it where smooth(P) says (same rule as sdf_to_mesh) and return a
    function that reads the blurred field inside the box (trilinear) and fn outside it, so a character's head is
    projected onto the same melted surface the template was meshed from"""
    from scipy import ndimage
    vol, lo = sample(fn, lo, hi, step)
    n = vol.shape
    xs, ys, zs = [lo[i] + np.arange(n[i], dtype=np.float32) * step for i in range(3)]
    w = np.empty_like(vol)
    for k0 in range(0, n[2], 24):
        X, Y, Z = np.meshgrid(xs, ys, zs[k0:k0 + 24], indexing="ij")
        w[:, :, k0:k0 + 24] = smooth(np.stack([X, Y, Z], -1))
    vol = vol + (ndimage.gaussian_filter(vol, sigma / step) - vol) * w
    hi_ = lo + (np.array(n) - 1) * step

    def f(P):
        P = np.asarray(P, np.float32); sh = P.shape[:-1]; Q = P.reshape(-1, 3)
        out = np.empty(len(Q), np.float32)
        inside = np.all((Q > lo + step) & (Q < hi_ - step), axis=1)
        if inside.any():
            idx = ((Q[inside] - lo) / step).T
            out[inside] = ndimage.map_coordinates(vol, idx, order=1, mode="nearest")
        if (~inside).any():
            out[~inside] = fn(Q[~inside])
        return out.reshape(sh)
    return f


def fix_folds(bm, fn=None, rounds=12, thresh=0.2):
    """smooth out folded or flipped triangles (neighbouring faces whose normals disagree) left by decimation or
    projection; fn: optional surface to re-project the moved vertices onto. Returns the folds left."""
    import bmesh
    left = 0
    for r in range(rounds):
        bm.normal_update()
        bad = set()
        for e in bm.edges:
            lf = e.link_faces
            if len(lf) == 2 and lf[0].normal.dot(lf[1].normal) < thresh:
                for v in e.verts:
                    bad.add(v)
                    for e2 in v.link_edges: bad.add(e2.other_vert(v))
        left = len(bad)
        if not bad: break
        bad = list(bad)
        for _ in range(2):
            new = []
            for v in bad:
                nb = [e.other_vert(v).co for e in v.link_edges]
                c = sum(nb, v.co * 0) / len(nb) if nb else v.co
                new.append(c)
            for v, c in zip(bad, new): v.co = c
        if fn is not None and r < rounds - 2:
            P = np.array([v.co for v in bad], np.float32); P = project_to_sdf(P, fn, iters=2)
            for v, p in zip(bad, P): v.co = p
    return left
