"""Ears for the GLASS CITY character builder (our own code; numpy + Blender built-ins).

An adult ear is about 62 mm long and 33 mm wide, its long axis leans back ~15 degrees, the tragus sits at the ear
opening (tragion, the landmark head2 uses) and the rim stands ~18 mm off the skull at the back (cephalo-auricular
angle ~25 degrees). Each ear is a closed thin shell built on a 2-D grid in the ear's own plane: the front surface
is a height field (attachment slope, helix rim and the groove inside it, the Y of the antihelix, the deep bowl of
the concha, tragus, antitragus and a thick lobe), the back surface follows it a few millimetres behind, and the
outline is snapped onto a smooth ear-shaped curve. Returned in head space (head2 coordinates).
"""
import numpy as np


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def outline_r(th):
    """ear outline in its plane as a radius about the ear centre (u back, v up), unit = half length"""
    # wider at the top (helix), narrow lobe at the bottom, nearly straight front edge
    u, v = np.sin(th), np.cos(th)
    w = 0.53 + 0.06 * v - 0.08 * np.clip(-v, 0, 1) ** 2
    return 1.0 / np.sqrt((u / w) ** 2 + v ** 2)


def ear_mesh(prm=None, n=(56, 96)):
    prm = prm or {}
    size = 0.031 * (0.92 + 0.16 * float(prm.get("ear_size", 0.5)))        # half length
    stick = 0.017 + 0.008 * (float(prm.get("ear_out", 0.4)) - 0.4)
    us = np.linspace(-0.62, 0.62, n[0]); vs = np.linspace(-1.02, 1.02, n[1])
    U, Vv = np.meshgrid(us, vs, indexing="xy")
    th = np.arctan2(U, Vv); rr = np.hypot(U, Vv); s = rr / outline_r(th)          # s < 1 inside
    # ---- front height (lateral, metres) over the ear plane, in units of the half length (u, v)
    att = sstep(-0.5, 0.55, U)                                             # rises from the front attachment to the back rim
    h = stick * att * (0.55 + 0.45 * sstep(-0.9, 0.2, Vv))                 # the lobe stands off less
    rim = np.exp(-((s - 0.9) / 0.075) ** 2)                                 # helix rim
    scapha = np.exp(-((s - 0.74) / 0.07) ** 2) * (Vv > -0.45)              # groove inside the rim
    # antihelix: a curved ridge (a Y with its fork at the top)
    ah1 = np.exp(-((np.hypot(U - 0.05, (Vv - 0.05) * 0.9) - 0.42) / 0.08) ** 2) * (Vv > -0.35) * (U > -0.15)
    ah2 = np.exp(-(((U + 0.12) - (Vv - 0.55) * 0.5) / 0.07) ** 2) * sstep(0.35, 0.5, Vv) * sstep(0.85, 0.7, Vv)
    concha = np.exp(-(((U + 0.06) / 0.26) ** 2 + ((Vv + 0.05) / 0.3) ** 2) ** 1.5)
    tragus = np.exp(-(((U + 0.5) / 0.09) ** 2 + ((Vv + 0.12) / 0.14) ** 2))
    antitragus = np.exp(-(((U + 0.05) / 0.12) ** 2 + ((Vv + 0.42) / 0.08) ** 2))
    lobe = sstep(-0.55, -0.85, Vv)
    F = (h + size * (0.075 * rim - 0.03 * scapha + 0.05 * np.maximum(ah1, ah2) - 0.16 * concha * att
                     + 0.07 * tragus + 0.04 * antitragus + 0.05 * lobe))
    F = np.maximum(F, 0.0008)
    B = np.maximum(F - size * (0.09 + 0.05 * lobe) - 0.0006, 0.0)          # back surface
    B = np.minimum(B, F - 0.0012)
    inside = s < 1.0
    cells = inside[:-1, :-1] & inside[1:, :-1] & inside[:-1, 1:] & inside[1:, 1:]
    used = np.zeros_like(inside); used[:-1, :-1] |= cells; used[1:, :-1] |= cells; used[:-1, 1:] |= cells; used[1:, 1:] |= cells
    # snap the outermost used vertices onto the outline so the edge is smooth, not stair-stepped
    border = used & ~(np.roll(used, 1, 0) & np.roll(used, -1, 0) & np.roll(used, 1, 1) & np.roll(used, -1, 1))
    Us, Vs = U.copy(), Vv.copy()
    k = border & (s > 0.6)
    sc_ = 1.0 / np.maximum(s[k], 1e-6) * 0.995
    Us[k] *= sc_; Vs[k] *= sc_
    F[k] = np.maximum(F[k] * 0.85, B[k] + 0.0012); B[k] = F[k] - 0.0012       # thin, rounded rim edge
    idx = -np.ones(U.shape, int); nv = int(used.sum()); idx[used] = np.arange(nv)
    pu, pv = Us[used] * size, Vs[used] * size
    front = np.stack([pu, pv, F[used]], 1); back = np.stack([pu, pv, B[used]], 1)
    Vtx = np.vstack([front, back])
    faces = []
    I, Jj = np.nonzero(cells)
    for i, j in zip(I, Jj):
        a, b, c, d = idx[i, j], idx[i, j + 1], idx[i + 1, j + 1], idx[i + 1, j]
        faces.append((a, b, c, d)); faces.append((d + nv, c + nv, b + nv, a + nv))
    # side strip along boundary edges (edges used by exactly one cell)
    from collections import Counter
    cnt = Counter()
    for f in faces[::2]:
        for e in zip(f, f[1:] + f[:1]): cnt[tuple(sorted(e))] += 1
    for f in faces[::2]:
        for a, b in zip(f, f[1:] + f[:1]):
            if cnt[tuple(sorted((a, b)))] == 1:
                faces.append((b, a, a + nv, b + nv))
    shade = np.concatenate([1 - 0.55 * concha[used] * att[used] - 0.25 * scapha[used], np.full(nv, 0.8)])
    return Vtx, faces, shade


def place(Vloc, side, prm, L):
    """ear plane -> head space: tragus at the tragion landmark, long axis leaning back, front surface facing out"""
    lean = np.radians(15 + 6 * (float(prm.get("ear_lean", 0.5)) - 0.5))
    t = np.array(L["tragion"], np.float64); t[0] = abs(t[0])
    size = 0.031 * (0.92 + 0.16 * float(prm.get("ear_size", 0.5)))
    c = t + np.array([-0.002, 0.5 * size * 0.62 + 0.006, 0.006])            # ear centre behind and above the tragus
    u, v, w = Vloc[:, 0], Vloc[:, 1], Vloc[:, 2]
    # rotate (u back, v up) by the lean, w points out from the head
    y = u * np.cos(lean) + v * np.sin(lean); z = -u * np.sin(lean) + v * np.cos(lean)
    P = np.stack([c[0] - 0.004 + w, c[1] + y, c[2] + z], 1)
    if side < 0: P[:, 0] *= -1
    return P


def build(prm, L, O, hs, tone_rgb, name="ears"):
    """both ears as one object in world space, with a skin material (darker in the bowl)"""
    import bpy
    Vl, faces, shade = ear_mesh(prm)
    allV, allF, allS = [], [], []
    for side in (1, -1):
        P = place(Vl, side, prm, L)
        off = sum(len(v) for v in allV)
        allV.append(O + P * hs)
        fs = faces if side > 0 else [tuple(reversed(f)) for f in faces]
        allF += [tuple(i + off for i in f) for f in fs]; allS.append(shade)
    V = np.vstack(allV); S = np.concatenate(allS)
    me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], allF); me.update()
    for p in me.polygons: p.use_smooth = True
    ca = me.color_attributes.new("ao", "FLOAT_COLOR", "POINT")
    ca.data.foreach_set("color", np.repeat(S, 4).reshape(-1, 4).astype(np.float32).ravel() if False else
                        np.stack([S, S, S, np.ones_like(S)], 1).astype(np.float32).ravel())
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    sub = o.modifiers.new("sub", "SUBSURF"); sub.levels = 1; sub.render_levels = 1
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    at = nt.nodes.new("ShaderNodeVertexColor"); at.layer_name = "ao"
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs[0].default_value = 1.0
    rosy = np.clip(np.array(tone_rgb) * np.array([1.08, 0.9, 0.88]), 0, 1)
    mix.inputs[6].default_value = (*rosy, 1)
    nt.links.new(at.outputs["Color"], mix.inputs[7]); nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.5
    b.inputs["Subsurface Weight"].default_value = 0.25; b.inputs["Subsurface Radius"].default_value = (0.012, 0.004, 0.0025)
    me.materials.append(m)
    return o
