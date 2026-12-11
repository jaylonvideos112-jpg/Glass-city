"""Painted skin for the GLASS CITY character builder (our own code).

The look we want (owner, 2026-12-10): like GTA IV / Bully / GTA V: real proportions, but skin that reads as painted
rather than photographed: smooth tone, soft warm/cool zones (rosy cheeks, nose and ears; cooler, darker under the
eyes and on the jaw where stubble grows), painted brows, lip colour, baked occlusion in the creases, and only a
little fine grain. No photo pores.

How: every texel of the character's UV map is given its 3D position on the body (a numpy rasteriser over the UV
triangles), so all painting is written as 3D functions in head space (the same coordinates as head.py) and then
lands in the texture. Ambient occlusion is baked with Cycles and multiplied in. Outputs: albedo, roughness.

paint(obj, eyes, spec, J, head_prm) builds the images and the materials (skin and eyes).
Skin spec: tone (#rrggbb), undertone (-1 cool .. 1 warm), blush, freckles, moles, stubble, beard (style), brows
(thickness, arch, colour), lip_tint, age_lines, eye_colour.
"""
import bpy, math, os
import numpy as np
from head import HEAD_DEFAULTS

RES = 2048


def srgb2lin(c): return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hexrgb(h):
    h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], np.float32)


def raster(me, res):
    """per-texel 3D position and a coverage mask, by rasterising every UV triangle"""
    uv = me.uv_layers.active.data
    co = np.array([v.co for v in me.vertices], np.float32)
    pos = np.zeros((res, res, 3), np.float32); nrm = np.zeros((res, res, 3), np.float32); cov = np.zeros((res, res), bool)
    vn = np.array([v.normal for v in me.vertices], np.float32)
    me.calc_loop_triangles()
    for t in me.loop_triangles:
        L = t.loops; Vt = t.vertices
        P2 = np.array([uv[l].uv for l in L], np.float32) * res
        x0, y0 = np.floor(P2.min(0)).astype(int); x1, y1 = np.ceil(P2.max(0)).astype(int)
        x0 = max(x0 - 1, 0); y0 = max(y0 - 1, 0); x1 = min(x1 + 1, res - 1); y1 = min(y1 + 1, res - 1)
        if x1 < x0 or y1 < y0: continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        a, b, c = P2
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-12: continue
        w0 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / den
        w1 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / den
        w2 = 1 - w0 - w1
        inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not inside.any(): continue
        Pv = co[list(Vt)]; Nv = vn[list(Vt)]
        p = w0[..., None] * Pv[0] + w1[..., None] * Pv[1] + w2[..., None] * Pv[2]
        n = w0[..., None] * Nv[0] + w1[..., None] * Nv[1] + w2[..., None] * Nv[2]
        yy, xx = np.nonzero(inside)
        pos[yy + y0, xx + x0] = p[yy, xx]; nrm[yy + y0, xx + x0] = n[yy, xx]; cov[yy + y0, xx + x0] = True
    return pos, nrm, cov


def vnoise(P, scale, seed=0):
    """smooth value noise in 3D (cheap: trilinear over a hashed lattice)"""
    Q = P / scale + seed * 17.13
    i = np.floor(Q).astype(np.int64); f = Q - i; f = f * f * (3 - 2 * f)
    def h(dx, dy, dz):
        n = (i[..., 0] + dx) * 73856093 ^ (i[..., 1] + dy) * 19349663 ^ (i[..., 2] + dz) * 83492791 ^ (seed * 2654435761)
        return ((n * 0x5DEECE66D + 11) % 1000003) / 1000003.0
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1]) * (f[..., 2] if dz else 1 - f[..., 2])
                out = out + w * h(dx, dy, dz)
    return out.astype(np.float32)


def fall(Hq, c, r, p=2.0):
    q = (Hq - np.array(c, np.float32)) / np.array(r, np.float32)
    return np.clip(1 - np.sum(q * q, -1), 0, 1) ** p


def paint(o, eyes, spec, J, hp):
    sk = spec.get("skin", {})
    g = lambda k: hp.get(k, HEAD_DEFAULTS[k])
    me = o.data
    res = int(sk.get("res", RES))
    pos, nrm, cov = raster(me, res)
    chin = J["chin"]; hs = J["hh"] / 0.23
    Hq = (pos - np.array([0, chin[1] + 0.005, chin[2]], np.float32)) / hs       # head space (head.py coordinates)
    Hm = Hq.copy(); Hm[..., 0] = np.abs(Hm[..., 0])
    base = srgb2lin(hexrgb(sk.get("tone", "#b98a6e")))
    lum = float(base @ np.array([0.2126, 0.7152, 0.0722], np.float32))
    col = np.broadcast_to(base, pos.shape).copy()

    def tint(mask, rgb, amt):
        nonlocal col
        m = (mask * amt)[..., None]
        col = col * (1 - m) + np.array(rgb, np.float32) * m

    def mul(mask, rgb, amt):
        nonlocal col
        m = (mask * amt)[..., None]
        col = col * (1 - m + m * np.array(rgb, np.float32))

    # large soft tone variation (painted, not blotchy)
    n1 = vnoise(pos, 0.12, 1); n2 = vnoise(pos, 0.03, 2)
    col *= (0.94 + 0.1 * n1 + 0.04 * n2)[..., None]
    # warm/rosy zones: cheeks, nose, ears, lips' surround, knuckles, elbows, knees
    blush = float(sk.get("blush", 0.5)) * (1.4 - lum * 1.5 if lum < 0.5 else 0.7)
    rosy = np.array([1.12, 0.86, 0.84], np.float32)
    mul(fall(Hm, (0.04, -0.075, 0.085), (0.028, 0.03, 0.026)), rosy, 0.45 * blush)
    mul(fall(Hm, (0.0, -0.12, 0.08), (0.016, 0.02, 0.02)), rosy, 0.5 * blush)
    mul(fall(Hm, (0.072, 0.012, 0.104), (0.016, 0.03, 0.04)), rosy, 0.5 * blush)
    # cooler, darker under the eyes and in the eye sockets (painted shadow)
    mul(fall(Hm, (0.03, -0.08, 0.104), (0.02, 0.02, 0.01)), (0.82, 0.8, 0.86), 0.55)
    mul(fall(Hm, (0.03, -0.075, 0.125), (0.02, 0.02, 0.012)), (0.8, 0.76, 0.76), 0.35)
    # lips: vermilion, between the lip borders of the head2 landmarks (same curves the head's shape uses)
    import head2 as _H2
    _hp = dict(hp); _hp.setdefault("gender", float(spec.get("body", {}).get("gender", 0.5)))
    LH, _eye = _H2.landmarks(_hp)
    chx = LH["ch"][0]; ax_ = np.abs(Hq[..., 0]); q = np.clip(ax_ / chx, 0, 1.2)
    mz = 0.5 * (LH["sto_l"][2] + LH["sto_u"][2]); mw = chx; yl = LH["ls"][1]
    taper = np.clip(1 - q ** 2, 0, 1) ** 0.55
    ub = mz + (LH["ls"][2] + 0.0012 - mz) * taper + 0.0010 * np.exp(-((ax_ - 0.0053) / 0.0028) ** 2) * taper
    lb = mz - (mz - LH["li"][2] + 0.0042) * taper
    lipm = (np.clip((ub - Hq[..., 2]) / 0.0008, 0, 1) * np.clip((Hq[..., 2] - lb) / 0.0008, 0, 1)
            * np.clip((chx + 0.0005 - ax_) / 0.002, 0, 1) * (Hq[..., 1] < -0.075))
    lt = sk.get("lip_tint")
    lipc = srgb2lin(hexrgb(lt)) if lt else base * np.array([0.95, 0.62, 0.62], np.float32) * (1.0 if lum > 0.2 else 0.85)
    tint(np.clip(lipm, 0, 1), lipc, 0.75)
    # stubble / beard shadow
    st = float(sk.get("stubble", 0.0))
    if st > 0:
        beard = fall(Hm, (0.0, -0.06, 0.03), (0.06, 0.06, 0.045), 1.0)
        beard = np.maximum(beard, fall(Hm, (0.0, -0.1, 0.0585), (0.024, 0.02, 0.0075), 1.0))            # moustache
        beard = np.maximum(beard, fall(Hm, (0.055, -0.03, 0.06), (0.02, 0.05, 0.045), 1.0))           # sideburns down the jaw
        beard *= np.clip(1 - lipm * 3, 0, 1) * (Hq[..., 2] < 0.075 + 0.02 * (Hm[..., 0] > 0.05))
        dots = vnoise(pos, 0.0012, 5) > 0.45
        bc = srgb2lin(hexrgb(sk.get("hair_colour", "#1a1410")))
        tint(np.clip(beard * 1.6, 0, 1) * (0.35 + 0.65 * dots), bc, 0.55 * st)
    # brows: painted strokes along an arch above each eye
    bt = float(sk.get("brow_thick", 0.5)); ba = float(sk.get("brow_arch", 0.5))
    bx = Hm[..., 0]; t = np.clip((bx - 0.011) / 0.043, 0, 1)
    bz = 0.1315 + 0.005 * g("brow_h") + 0.005 * ba * np.sin(t * math.pi * 0.9) - 0.003 * t
    thick = (0.0042 + 0.003 * bt) * (1 - 0.55 * t)
    browm = np.clip(1 - np.abs(Hq[..., 2] - bz) / thick, 0, 1) * (t > 0) * (t < 1) * (Hq[..., 1] < -0.06)
    strokes = 0.55 + 0.45 * vnoise(pos * np.array([1, 1, 0.3], np.float32), 0.0009, 7)
    hc = srgb2lin(hexrgb(sk.get("hair_colour", "#1a1410")))
    tint(np.clip(browm ** 0.6 * strokes * 1.3, 0, 1), hc, 0.9)
    # freckles and moles
    fr = float(sk.get("freckles", 0.0))
    if fr > 0:
        fz = fall(Hm, (0.03, -0.09, 0.095), (0.05, 0.05, 0.03), 0.7)
        spots = np.clip((vnoise(pos, 0.0018, 9) - 0.68) * 8, 0, 1)
        mul(spots * fz, (0.72, 0.55, 0.45), fr)
    # age lines: darker creases on the forehead, crow's feet, nasolabial folds
    al = float(sk.get("age_lines", max(0.0, (J.get("age", 30) - 35) / 40)))
    if al > 0:
        fh = (np.abs(np.sin((Hq[..., 2] - 0.15) * 900)) < 0.25) * fall(Hm, (0.0, -0.08, 0.165), (0.05, 0.05, 0.02), 1.0)
        nl = fall(Hm, (0.026, -0.098, 0.062), (0.01, 0.02, 0.02), 1.0)
        mul(np.maximum(fh, nl), (0.75, 0.68, 0.66), 0.6 * al)
    # scalp hair painted on the skin (hairline, buzz cuts, fades, waves, and the skin under a hair mesh)
    hspec = spec.get("hair", {})
    if hspec.get("style", "bald") != "bald":
        import hair as HR
        hrgb = srgb2lin(hexrgb(hspec.get("colour", sk.get("hair_colour", "#1c140e"))))
        ha, _ = HR.scalp_paint(Hq, hspec, hrgb)
        tint(ha * (Hq[..., 2] > 0.03), hrgb * 0.8, 1.0)
    rough = np.full(pos.shape[:2], 0.62, np.float32)
    rough -= 0.12 * fall(Hm, (0.0, -0.11, 0.1), (0.02, 0.03, 0.06), 1.0)      # oilier T-zone
    rough -= 0.15 * np.clip(lipm * 2, 0, 1)
    # write images (dilate the colour past island edges so mip-maps don't bleed seams)
    from scipy import ndimage
    idx = ndimage.distance_transform_edt(~cov, return_distances=False, return_indices=True)
    col = col[tuple(idx)]; rough = rough[tuple(idx)]
    alb = bpy.data.images.new(o.name + "_albedo", res, res, alpha=False)
    rgba = np.concatenate([col ** (1 / 2.2), np.ones(col.shape[:2] + (1,), np.float32)], -1)
    alb.pixels.foreach_set(np.clip(rgba, 0, 1).astype(np.float32).ravel()); alb.pack()
    rgh = bpy.data.images.new(o.name + "_rough", res, res, alpha=False, is_data=True)
    rgh.pixels.foreach_set(np.repeat(np.concatenate([rough[..., None]] * 3 + [np.ones(rough.shape + (1,), np.float32)], -1), 1, 0).astype(np.float32).ravel()); rgh.pack()

    m = bpy.data.materials.new("skin"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; b = N["Principled BSDF"]
    ta = N.new("ShaderNodeTexImage"); ta.image = alb; tr = N.new("ShaderNodeTexImage"); tr.image = rgh; tr.image.colorspace_settings.name = "Non-Color"
    L.new(ta.outputs["Color"], b.inputs["Base Color"]); L.new(tr.outputs["Color"], b.inputs["Roughness"])
    b.inputs["Subsurface Weight"].default_value = 0.2; b.inputs["Subsurface Radius"].default_value = (0.01, 0.004, 0.0025)
    if "Specular IOR Level" in b.inputs: b.inputs["Specular IOR Level"].default_value = 0.35
    L.new(ta.outputs["Color"], b.inputs["Subsurface Color"]) if "Subsurface Color" in b.inputs else None
    me.materials.clear(); me.materials.append(m)
    eye_material(eyes, sk)


def eye_material(eyes, sk):
    ic = hexrgb(sk.get("eye_colour", "#3b2414"))
    em = bpy.data.materials.new("eye"); em.use_nodes = True; N = em.node_tree.nodes; L = em.node_tree.links; eb = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Generated"], sep.inputs[0])
    # UV sphere rotated so its +z pole looks forward: Generated z runs back (0) to front (1)
    cr = N.new("ShaderNodeValToRGB"); el = cr.color_ramp.elements
    el[0].position = 0.0; el[0].color = (0.86, 0.84, 0.8, 1); el[1].position = 0.905; el[1].color = (0.9, 0.88, 0.85, 1)
    e3 = el.new(0.917); e3.color = (*srgb2lin(ic * 0.35), 1); e4 = el.new(0.928); e4.color = (*srgb2lin(ic), 1)
    e5 = el.new(0.972); e5.color = (*srgb2lin(np.clip(ic * 1.25, 0, 1)), 1); e6 = el.new(0.976); e6.color = (0.004, 0.004, 0.004, 1)
    L.new(sep.outputs["Z"], cr.inputs[0]); L.new(cr.outputs["Color"], eb.inputs["Base Color"]); eb.inputs["Roughness"].default_value = 0.04
    for e in eyes:
        e.data.materials.clear(); e.data.materials.append(em)
