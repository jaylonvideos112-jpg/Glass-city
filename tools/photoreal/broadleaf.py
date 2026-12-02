"""Procedural Ohio broadleaf trees for the photoreal builder (exec'd by build_downtown.py before the tree pass).

Owner (2026-12-02): "making everything photo real ... I want this to look like real life". Poly Haven has no
Midwest shade trees, so the street, yard and woodlot trees are grown here instead of using island_tree_02 (tropical):

  maple  - round, dense crown on a short trunk; palmate five-lobed leaves in opposite pairs
  oak    - broad spreading dome, crooked heavy limbs; lobed leaves bunched at the twig tips
  elm    - vase shape: limbs rise steeply from a short trunk and arch outward (also reads as ash / honey locust);
           small serrated ovate leaflets along the twigs

Each tree is a branch skeleton (trunk, scaffold limbs, branches, twigs) drawn as tapered tubes with bark, and leaf
cards (alpha-cut sprays of leaves on a twig, painted procedurally into WORK/photoreal/leaves/<kind>.png) clustered on
the twig ends. Per-instance colour shifts (Object Info random) and per-card shading keep neighbouring trees apart.

BROADLEAF = [(collection, height, width_over_height, kind), ...]   built at H = 12 m; the tree pass scales each instance
to the LiDAR crown height and picks the variant whose width / height is closest to the LiDAR crown.
"""
import math, os, random
import numpy as np

LEAF_DIR = os.path.join(WORK, "photoreal", "leaves")
BARK_DIR = os.path.join(ASSET, "tree_small_02", "textures")


# ------------------------------------------------------------------ leaf spray textures
def _leaf_outline(kind, n=90):
    """leaf polygon in leaf space: petiole base at (0, 0), tip toward +y, about 1 long"""
    pts = []
    if kind == "maple":                     # palmate, five lobes, sharp tips, deep sinuses
        lobes = [(90, 1.0), (40, 0.86), (140, 0.86), (-8, 0.55), (188, 0.55)]
        ang = []
        for a, r in lobes:
            ang.append((a, r))
        ang.sort()
        ring = []
        for i, (a, r) in enumerate(ang):
            a2, r2 = ang[(i + 1) % len(ang)]
            if a2 < a: a2 += 360
            ring.append((a, r))
            span = a2 - a
            for k in (0.18, 0.32, 0.5, 0.68, 0.82):              # sinus between lobes, small teeth on the way
                rr = 0.30 + (r + r2) * 0.5 * (abs(k - 0.5) * 1.2) ** 1.3
                if k in (0.18, 0.82): rr += 0.05
                ring.append((a + span * k, rr))
        for a, r in ring:
            if 230 < (a % 360) < 310: r = min(r, 0.16)            # notch where the stalk joins
            t = math.radians(a)
            pts.append((r * math.cos(t) * 0.5, 0.42 + r * math.sin(t) * 0.5))
        return pts
    for i in range(n + 1):
        y = i / n
        if kind == "oak":                   # white / red oak: lobed, widest above the middle
            env = math.sin(math.pi * min(1, y * 1.05)) ** 0.7 * (0.55 + 0.45 * y)
            w = 0.34 * env * (0.42 + 0.58 * abs(math.sin(3.6 * math.pi * y + 0.4)))
        else:                               # elm / ash leaflet: ovate, pointed, serrated
            w = 0.27 * math.sin(math.pi * y) ** 0.85 * (1.15 - 0.45 * y)
            w *= 1 + 0.06 * ((i % 4) / 3.0 - 0.5)
        pts.append((w, y))
    left = [(-w * (1.06 if kind == "elm" else 1.0), y) for w, y in reversed(pts)]
    return pts + left


def _paint_needles(kind, R, S, im, dr):
    """a conifer branchlet: a twig up the card with side shoots, all covered in short needles"""
    import colorsys
    if kind == "spruce":    # Norway / blue spruce: short stiff needles all round, dark blue-green
        hue, sat, val, nl, nw, dens = (0.30, 0.36), (0.35, 0.6), (0.12, 0.26), 0.035, 3, 1.0
    else:                   # white pine: long soft needles in tufts, grey-green
        hue, sat, val, nl, nw, dens = (0.24, 0.3), (0.3, 0.5), (0.2, 0.36), 0.09, 2, 0.6
    def needles_along(p0, p1, n):
        for i in range(n):
            t = R.random(); x = p0[0] + (p1[0] - p0[0]) * t; y = p0[1] + (p1[1] - p0[1]) * t
            dx, dy = p1[0] - p0[0], p1[1] - p0[1]; L_ = math.hypot(dx, dy) or 1; dx, dy = dx / L_, dy / L_
            a = R.uniform(0.35, 1.25) * R.choice((-1, 1)); ca, sa = math.cos(a), math.sin(a)
            ex, ey = dx * ca - dy * sa, dx * sa + dy * ca
            ln = S * nl * R.uniform(0.7, 1.2)
            rgb = colorsys.hsv_to_rgb(R.uniform(*hue), R.uniform(*sat), R.uniform(*val))
            dr.line([(x, y), (x + ex * ln, y + ey * ln)], fill=tuple(int(c * 255) for c in rgb) + (255,), width=nw * 2)
    stem = ((S * 0.5, S * 0.99), (S * 0.5 + R.uniform(-40, 40), S * 0.04))
    dr.line(stem, fill=(70, 52, 36, 255), width=int(S * 0.008))
    shoots = [stem]
    for t in np.linspace(0.12, 0.85, 7):
        bx_ = stem[0][0] + (stem[1][0] - stem[0][0]) * t; by_ = stem[0][1] + (stem[1][1] - stem[0][1]) * t
        for sd in (-1, 1):
            a = sd * R.uniform(0.5, 0.9); L_ = S * (0.42 - 0.3 * t) * R.uniform(0.85, 1.1)
            e = (bx_ + math.sin(a) * L_, by_ - math.cos(a) * L_)
            dr.line([(bx_, by_), e], fill=(70, 52, 36, 255), width=int(S * 0.004)); shoots.append(((bx_, by_), e))
    for p0, p1 in shoots:
        L_ = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        needles_along(p0, p1, int(L_ / S * 900 * dens) + 10)


def _paint_leaves(kind):
    """RGBA spray of leaves on a twig, 1024 px, drawn at 2x and filtered down"""
    from PIL import Image, ImageDraw, ImageFilter
    os.makedirs(LEAF_DIR, exist_ok=True)
    out = os.path.join(LEAF_DIR, kind + ".png")
    if os.path.exists(out): return out
    R = random.Random({"maple": 3, "oak": 5, "elm": 7, "spruce": 9, "pine": 11}[kind])
    S = 2048
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    if kind in ("spruce", "pine"):
        _paint_needles(kind, R, S, im, dr)
        return _finish_tex(im, out)
    # twig: from the bottom centre up, with a gentle bend
    stem = [(S * (0.5 + 0.05 * math.sin(t * 2.3)), S * (0.98 - 0.78 * t)) for t in np.linspace(0, 1, 30)]
    dr.line(stem, fill=(78, 62, 44, 255), width=int(S * 0.012))

    def leaf(base, ang, size, base_col):
        poly = _leaf_outline(kind)
        ca, sa = math.cos(ang), math.sin(ang)
        P = [(base[0] + (x * ca - y * sa) * size, base[1] - (x * sa + y * ca) * size) for x, y in poly]
        h, s, v = base_col
        import colorsys
        rgb = colorsys.hsv_to_rgb(h, s, v)
        dr.polygon(P, fill=tuple(int(c * 255) for c in rgb) + (255,))
        # lighter towards the tip / edges: an inner, slightly lighter copy
        P2 = [(base[0] + (x * 0.8 * ca - (y * 0.9 + 0.05) * sa) * size, base[1] - (x * 0.8 * sa + (y * 0.9 + 0.05) * ca) * size) for x, y in poly]
        rgb2 = colorsys.hsv_to_rgb(h + 0.01, s * 0.92, min(1, v * 1.12))
        dr.polygon(P2, fill=tuple(int(c * 255) for c in rgb2) + (255,))
        # veins: midrib + side veins, pale on the upper side
        vc = tuple(int(c * 255) for c in colorsys.hsv_to_rgb(h + 0.02, s * 0.55, min(1, v * 1.45))) + (255,)
        if kind == "maple":
            for a in (90, 40, 140, -8, 188):
                t = math.radians(a); r = 0.42
                ex, ey = math.cos(t) * r, 0.42 + math.sin(t) * r
                dr.line([(base[0] + (0 * ca - 0.1 * sa) * size, base[1] - (0 * sa + 0.1 * ca) * size),
                         (base[0] + (ex * ca - ey * sa) * size, base[1] - (ex * sa + ey * ca) * size)], fill=vc, width=max(2, int(size * 0.012)))
        else:
            dr.line([base, (base[0] - sa * size * 0.95, base[1] - ca * size * 0.95)], fill=vc, width=max(2, int(size * 0.014)))
            for k in range(1, 7):
                y = k / 7.5
                for sd in (-1, 1):
                    x = sd * 0.2 * math.sin(math.pi * y)
                    a0 = (base[0] - sa * y * size, base[1] - ca * y * size)
                    a1 = (base[0] + (x * ca - (y + 0.08) * sa) * size, base[1] - (x * sa + (y + 0.08) * ca) * size)
                    dr.line([a0, a1], fill=vc, width=max(1, int(size * 0.006)))

    def col():
        return (R.uniform(0.23, 0.29), R.uniform(0.58, 0.82), R.uniform(0.22, 0.38))

    nodes = []
    if kind == "maple":                     # opposite pairs and a terminal leaf
        for t in (0.25, 0.5, 0.75):
            i = int(t * 29)
            for sd in (-1, 1): nodes.append((stem[i], sd * R.uniform(0.7, 1.1), S * R.uniform(0.27, 0.33)))
        nodes.append((stem[-1], R.uniform(-0.15, 0.15), S * 0.34))
    elif kind == "oak":                     # bunched at the tip, a couple lower down
        tipp = stem[-1]
        for a in np.linspace(-1.4, 1.4, 7): nodes.append((tipp, a + R.uniform(-0.1, 0.1), S * R.uniform(0.22, 0.27)))
        for t, sd in ((0.3, -1), (0.45, 1), (0.6, -1), (0.75, 1)): nodes.append((stem[int(t * 29)], sd * R.uniform(0.8, 1.1), S * R.uniform(0.18, 0.22)))
    else:                                   # many small leaflets along the twig, alternate
        for k, t in enumerate(np.linspace(0.12, 0.92, 11)):
            sd = 1 if k % 2 else -1
            nodes.append((stem[int(t * 29)], sd * R.uniform(0.75, 1.05), S * R.uniform(0.17, 0.21)))
        nodes.append((stem[-1], 0.0, S * 0.2))
    R.shuffle(nodes)
    for base, ang, size in nodes:
        # leaves hang at the angle measured from the twig (twig points up the image)
        leaf(base, ang, size, col())
    return _finish_tex(im, out)


def _finish_tex(im, out):
    from PIL import Image, ImageFilter
    im = im.filter(ImageFilter.GaussianBlur(0.6)).resize((1024, 1024), Image.LANCZOS)
    a = np.array(im); al = a[..., 3]
    # bleed colour into the transparent border so filtering doesn't halo black: blurred premultiplied colour
    m = (al > 8).astype(np.float32)
    if m.any():
        mean = a[..., :3][m > 0].mean(0)
        pm = Image.fromarray((a[..., :3] * m[..., None]).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))
        mm = np.array(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))).astype(np.float32) / 255
        fill = np.array(pm).astype(np.float32) / np.maximum(mm[..., None], 1e-3)
        fill = np.where(mm[..., None] > 0.02, fill, mean)
        a[..., :3] = np.where(m[..., None] > 0, a[..., :3], np.clip(fill, 0, 255)).astype(np.uint8)
    a[..., 3] = np.where(al > 110, 255, 0)
    Image.fromarray(a).save(out)
    return out


# ------------------------------------------------------------------ materials
def _leaf_mat(kind):
    m = bpy.data.materials.new("leaves_" + kind); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    tx = N.new("ShaderNodeTexImage"); tx.image = bpy.data.images.load(_paint_leaves(kind)); tx.interpolation = "Cubic"
    oi = N.new("ShaderNodeObjectInfo"); geo = N.new("ShaderNodeNewGeometry")
    hsv = N.new("ShaderNodeHueSaturation")
    # per tree: small hue / value shifts; per card: brightness (Random Per Island)
    mh = N.new("ShaderNodeMapRange"); mh.inputs["To Min"].default_value = 0.475; mh.inputs["To Max"].default_value = 0.53
    L.new(oi.outputs["Random"], mh.inputs["Value"]); L.new(mh.outputs["Result"], hsv.inputs["Hue"])
    mv = N.new("ShaderNodeMapRange"); mv.inputs["To Min"].default_value = 0.72; mv.inputs["To Max"].default_value = 1.18
    L.new(geo.outputs["Random Per Island"], mv.inputs["Value"]); L.new(mv.outputs["Result"], hsv.inputs["Value"])
    ms = N.new("ShaderNodeMapRange"); ms.inputs["To Min"].default_value = 0.85; ms.inputs["To Max"].default_value = 1.1
    L.new(oi.outputs["Random"], ms.inputs["Value"]); L.new(ms.outputs["Result"], hsv.inputs["Saturation"])
    L.new(tx.outputs["Color"], hsv.inputs["Color"])
    L.new(hsv.outputs["Color"], b.inputs["Base Color"]); L.new(tx.outputs["Alpha"], b.inputs["Alpha"])
    b.inputs["Roughness"].default_value = 0.62
    if "Specular IOR Level" in b.inputs: b.inputs["Specular IOR Level"].default_value = 0.3
    # light through the leaves: mix in a translucent lobe
    tr = N.new("ShaderNodeBsdfTranslucent"); L.new(hsv.outputs["Color"], tr.inputs["Color"])
    mix = N.new("ShaderNodeMixShader"); mix.inputs["Fac"].default_value = 0.3
    tp = N.new("ShaderNodeBsdfTransparent"); mx2 = N.new("ShaderNodeMixShader")
    out = N["Material Output"]
    L.new(b.outputs["BSDF"], mix.inputs[1]); L.new(tr.outputs["BSDF"], mix.inputs[2])
    L.new(tx.outputs["Alpha"], mx2.inputs["Fac"]); L.new(tp.outputs["BSDF"], mx2.inputs[1]); L.new(mix.outputs["Shader"], mx2.inputs[2])
    L.new(mx2.outputs["Shader"], out.inputs["Surface"])
    try: m.blend_method = "CLIP"
    except Exception: pass
    return m


def _bark_mat(kind):
    m = bpy.data.materials.new("bark_" + kind); m.use_nodes = True
    nt = m.node_tree; N, L = nt.nodes, nt.links; b = N["Principled BSDF"]
    uv = N.new("ShaderNodeUVMap"); sp = N.new("ShaderNodeSeparateXYZ"); L.new(uv.outputs["UV"], sp.inputs["Vector"])
    # the Poly Haven bark atlas: clean bark in u 0.03..0.47, v 0.08..0.85 -> wrap v there
    fr = N.new("ShaderNodeMath"); fr.operation = "FRACT"; L.new(sp.outputs["Y"], fr.inputs[0])
    mv = N.new("ShaderNodeMapRange"); mv.inputs["To Min"].default_value = 0.08; mv.inputs["To Max"].default_value = 0.85
    L.new(fr.outputs["Value"], mv.inputs["Value"])
    mu = N.new("ShaderNodeMapRange"); mu.inputs["To Min"].default_value = 0.03; mu.inputs["To Max"].default_value = 0.47
    L.new(sp.outputs["X"], mu.inputs["Value"])
    cb = N.new("ShaderNodeCombineXYZ"); L.new(mu.outputs["Result"], cb.inputs["X"]); L.new(mv.outputs["Result"], cb.inputs["Y"])
    d = N.new("ShaderNodeTexImage"); d.image = bpy.data.images.load(os.path.join(BARK_DIR, "tree_small_02_diff_2k.jpg"))
    n = N.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(os.path.join(BARK_DIR, "tree_small_02_nor_gl_2k.jpg"))
    n.image.colorspace_settings.name = "Non-Color"
    L.new(cb.outputs["Vector"], d.inputs["Vector"]); L.new(cb.outputs["Vector"], n.inputs["Vector"])
    hsv = N.new("ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = {"maple": 0.55, "oak": 0.5, "elm": 0.45, "spruce": 0.6, "pine": 0.6}[kind]
    hsv.inputs["Value"].default_value = {"maple": 0.55, "oak": 0.45, "elm": 0.5, "spruce": 0.42, "pine": 0.5}[kind]
    L.new(d.outputs["Color"], hsv.inputs["Color"]); L.new(hsv.outputs["Color"], b.inputs["Base Color"])
    nm = N.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.4
    L.new(n.outputs["Color"], nm.inputs["Color"]); L.new(nm.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.9
    return m


# ------------------------------------------------------------------ the tree
KIND = {
    #        trunk  limbs  limb angle  limb len  jitter  tropism         crown (centre z, rx, rz)  card  cards/twig
    "maple": dict(th=0.27, n=6, ang=(32, 52), ln=0.42, jit=0.22, up=0.06, out=0.0, crown=(0.62, 0.40, 0.36), card=0.8, k=6),
    "oak":   dict(th=0.30, n=5, ang=(48, 68), ln=0.55, jit=0.38, up=-0.02, out=0.0, crown=(0.64, 0.52, 0.32), card=0.85, k=6),
    "elm":   dict(th=0.24, n=5, ang=(18, 30), ln=0.62, jit=0.2, up=0.0, out=0.11, crown=(0.66, 0.46, 0.33), card=0.7, k=6),
}


def _rot_about(v, axis, a):
    axis = axis.normalized(); return v * math.cos(a) + axis.cross(v) * math.sin(a) + axis * axis.dot(v) * (1 - math.cos(a))


def _perp(v):
    p = v.cross(Vector((0, 0, 1)))
    if p.length < 1e-4: p = v.cross(Vector((1, 0, 0)))
    return p.normalized()


def grow_broadleaf(kind, seed, H=12.0, wide=1.0):
    P = KIND[kind]; R = random.Random(seed)
    tubes = []          # (points, radii, sides)
    twigs = []          # (point, direction)
    cz, rx, rz = P["crown"]; rx *= wide
    C = Vector((0, 0, cz * H))

    def inside(p):
        q = p - C
        return (q.x * q.x + q.y * q.y) / (rx * H) ** 2 + (q.z * q.z) / (rz * H) ** 2

    def branch(p0, d, length, r0, level):
        nseg = (6, 5, 4)[level]
        pts, rad = [p0.copy()], [r0]
        p = p0.copy()
        for i in range(nseg):
            jit = Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))) * P["jit"] * (0.6 + 0.4 * level)
            horiz = Vector((d.x, d.y, 0))
            d = (d + jit + Vector((0, 0, P["up"])) + (horiz.normalized() * P["out"] * (i / nseg) if horiz.length > 1e-3 else Vector())).normalized()
            q = p + d * (length / nseg)
            if inside(q) > 1.0:                                        # keep the crown its shape: turn back inward
                d = (d - (q - C).normalized() * 0.6).normalized(); q = p + d * (length / nseg)
            p = q; pts.append(p.copy()); rad.append(r0 * (1 - 0.68 * (i + 1) / nseg))
        tubes.append((pts, rad, (8, 6, 4)[level]))
        if level < 2:
            nch = (5, 4)[level]
            for c_ in range(nch):
                t = R.uniform(0.3, 0.95) if level == 0 else R.uniform(0.25, 1.0)
                j = min(nseg, max(1, int(round(t * nseg))))
                base = pts[j]; dd = (pts[j] - pts[j - 1]).normalized()
                cd = _rot_about(dd, _rot_about(_perp(dd), dd, R.uniform(0, 6.283)), math.radians(R.uniform(35, 62)))
                branch(base, cd, length * R.uniform(0.45, 0.62), rad[j] * 0.62, level + 1)
        # twigs carry the leaves: along the outer part of level-1 and level-2 branches
        if level >= 1:
            for j in range(1, len(pts)):
                if level == 1 and j < len(pts) // 2: continue
                dd = (pts[j] - pts[j - 1]).normalized()
                for _ in range(2 if level == 2 else 1):
                    td = _rot_about(dd, _rot_about(_perp(dd), dd, R.uniform(0, 6.283)), math.radians(R.uniform(20, 70)))
                    twigs.append((pts[j] + td * R.uniform(0.05, 0.35), td))

    # trunk with a slight lean, root flare
    r_tr = 0.021 * H
    lean = Vector((R.uniform(-0.04, 0.04), R.uniform(-0.04, 0.04), 1)).normalized()
    top = Vector((0, 0, -0.3)) + lean * (P["th"] * H + 0.3)
    tp = [Vector((0, 0, -0.3)), Vector((0, 0, 0.25)) + lean * 0.0, Vector((0, 0, 0.25)) + lean * (P["th"] * H * 0.5), top]
    tubes.append((tp, [r_tr * 1.55, r_tr * 1.2, r_tr * 1.02, r_tr * 0.92], 12))
    az0 = R.uniform(0, 6.283)
    for i in range(P["n"]):
        az = az0 + i * 6.283 / P["n"] + R.uniform(-0.4, 0.4)
        a = math.radians(R.uniform(*P["ang"]))
        d = Vector((math.sin(a) * math.cos(az), math.sin(a) * math.sin(az), math.cos(a)))
        z0 = top + lean * R.uniform(-P["th"] * H * 0.25, 0.0)
        branch(z0, d, P["ln"] * H * R.uniform(0.85, 1.1), r_tr * R.uniform(0.5, 0.62), 0)
    if kind != "elm":                                                 # central leader
        branch(top, Vector((R.uniform(-0.1, 0.1), R.uniform(-0.1, 0.1), 1)).normalized(), H * (1 - P["th"]) * 0.8, r_tr * 0.6, 0)
    return tubes, twigs


def _mesh_tubes(tubes, name):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    for pts, rad, sides in tubes:
        rings = []; ref = None; s_acc = 0.0; vs = []
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            if ref is None: ref = _perp(t)
            ref = (ref - t * ref.dot(t)).normalized(); b2 = t.cross(ref)
            if i: s_acc += (pts[i] - pts[i - 1]).length
            ring = [bm.verts.new(p + (ref * math.cos(k * 6.2832 / sides) + b2 * math.sin(k * 6.2832 / sides)) * rad[i]) for k in range(sides)]
            rings.append(ring); vs.append(s_acc)
        circ = max(0.15, 6.2832 * rad[0])
        for i in range(len(rings) - 1):
            for k in range(sides):
                k2 = (k + 1) % sides
                f = bm.faces.new((rings[i][k], rings[i][k2], rings[i + 1][k2], rings[i + 1][k]))
                for lp, (u, v) in zip(f.loops, ((k / sides, vs[i] / (circ * 2.2)), ((k + 1) / sides, vs[i] / (circ * 2.2)),
                                                ((k + 1) / sides, vs[i + 1] / (circ * 2.2)), (k / sides, vs[i + 1] / (circ * 2.2)))):
                    lp[uvl].uv = (u, v)
        bm.faces.new(list(reversed(rings[-1]))) if len(rings[-1]) >= 3 else None
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return me


def _mesh_cards(twigs, kind, seed, H):
    P = KIND[kind]; R = random.Random(seed + 99)
    cz, rx, rz = P["crown"]; C = Vector((0, 0, cz * H))
    S = P["card"] * H / 12.0
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    for p, d in twigs:
        for _ in range(P["k"]):
            c = p + Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 0.7))) * 0.28 * S
            outw = (c - C); outw = outw.normalized() if outw.length > 1e-3 else Vector((0, 0, 1))
            n = (outw * 0.65 + Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))) * 0.55 + Vector((0, 0, 0.35))).normalized()
            v = (d * 0.7 + outw * 0.5 + Vector((0, 0, -0.25)) + Vector((R.gauss(0, 1), R.gauss(0, 1), 0)) * 0.3)
            v = (v - n * v.dot(n)); v = v.normalized() if v.length > 1e-4 else _perp(n)
            u = n.cross(v)
            s = S * R.uniform(0.8, 1.15)
            base = c - v * s * 0.08
            q = [base - u * s * 0.5, base + u * s * 0.5, base + u * s * 0.5 + v * s, base - u * s * 0.5 + v * s]
            # bend the card a little along its length (two quads) so sprays aren't flat planes
            mid = [q[0] + (q[3] - q[0]) * 0.5 + n * s * 0.06, q[1] + (q[2] - q[1]) * 0.5 + n * s * 0.06]
            vv = [bm.verts.new(x) for x in (q[0], q[1], mid[1], mid[0], q[3], q[2])]
            for (a_, b_, c_, d_), uvs in (((0, 1, 2, 3), ((0, 0), (1, 0), (1, .5), (0, .5))), ((3, 2, 5, 4), ((0, .5), (1, .5), (1, 1), (0, 1)))):
                f = bm.faces.new((vv[a_], vv[b_], vv[c_], vv[d_]))
                for lp, uv in zip(f.loops, uvs): lp[uvl].uv = uv
    me = bpy.data.meshes.new("leaves_%s_%d" % (kind, seed)); bm.to_mesh(me); bm.free()
    return me, len(twigs) * P["k"]


# ------------------------------------------------------------------ conifers (yard spruces, windbreak and woodlot pines)
def grow_conifer(kind, seed, H=12.0):
    """spruce: a narrow cone of whorled, slightly drooping branches to the ground; white pine: a taller bare trunk and
    irregular tiers of level limbs ending in needle tufts, flat-topped when old"""
    R = random.Random(seed)
    tubes, cards = [], []
    r_tr = 0.017 * H
    lean = Vector((R.uniform(-0.02, 0.02), R.uniform(-0.02, 0.02), 1)).normalized()
    tubes.append(([Vector((0, 0, -0.3)), lean * 0.3, lean * H * 0.5, lean * H * 0.97], [r_tr * 1.45, r_tr * 1.1, r_tr * 0.6, r_tr * 0.08], 10))
    spruce = kind == "spruce"
    z = 0.35 if spruce else H * R.uniform(0.25, 0.35)
    step = 0.28 * H / 12.0 if spruce else 0.6 * H / 12.0
    S = (1.0 if spruce else 1.15) * H / 12.0
    while z < H * 0.97:
        f = z / H
        rad = (0.27 * H * (1 - f) ** 1.05 + 0.15) if spruce else (0.3 * H * min(1.0, (1 - f) * 1.6) * R.uniform(0.55, 1.15) + 0.2)
        nb = R.randint(6, 8) if spruce else R.randint(4, 6)
        if not spruce and R.random() < 0.15: z += step; continue        # gaps between pine tiers
        az0 = R.uniform(0, 6.283)
        for k in range(nb):
            az = az0 + k * 6.283 / nb + R.uniform(-0.3, 0.3)
            L = rad * R.uniform(0.8, 1.1)
            d = Vector((math.cos(az), math.sin(az), (0.05 if spruce else 0.12) - (0.25 * (1 - f) if spruce else 0)))
            d.normalize()
            p0 = lean * z; pts = [p0]; p = p0.copy(); n = 4
            for i in range(n):
                dd = d + Vector((0, 0, (-0.12 if spruce else 0.04) * i)) + Vector((R.gauss(0, 0.06), R.gauss(0, 0.06), 0))
                p = p + dd.normalized() * (L / n); pts.append(p.copy())
            br = r_tr * (1 - f) * 0.35 + 0.012
            tubes.append((pts, [br * (1 - 0.7 * i / n) for i in range(n + 1)], 4))
            # needle cards along the outer three quarters, roughly level, fanned left / right of the branch
            m = max(2, int(L / (S * 0.3)))
            for j in range(m):
                t = 0.2 + 0.8 * (j + R.random() * 0.5) / m
                i = min(n - 1, int(t * n)); q = pts[i] + (pts[i + 1] - pts[i]) * (t * n - i)
                bd = (pts[i + 1] - pts[i]).normalized()
                for sd in ((-1, 0, 1) if spruce else (-1, 1)):
                    side = bd.cross(Vector((0, 0, 1))).normalized() * (sd if sd else R.uniform(-0.3, 0.3))
                    v = (bd * 0.75 + side * 0.65).normalized() if sd else (bd + Vector((0, 0, -0.5))).normalized()
                    nrm = (Vector((0, 0, 1)) + side * R.uniform(-0.35, 0.35) + bd * R.uniform(-0.2, 0.2) + Vector((R.gauss(0, 0.15), R.gauss(0, 0.15), 0))).normalized()
                    cards.append((q, v, nrm, S * R.uniform(0.8, 1.15) * (0.6 + 0.4 * (1 - f) if spruce else 1.0)))
            if not spruce:                                         # the tuft at the tip
                for _ in range(9):
                    nrm = Vector((R.gauss(0, 0.5), R.gauss(0, 0.5), 1)).normalized()
                    cards.append((pts[-1], (d + Vector((R.gauss(0, 0.6), R.gauss(0, 0.6), R.gauss(0, 0.3)))).normalized(), nrm, S * R.uniform(0.8, 1.1)))
        z += step * R.uniform(0.8, 1.2)
    top = lean * H                                                 # leader tuft
    for _ in range(4):
        cards.append((lean * H * 0.9, Vector((R.gauss(0, 0.2), R.gauss(0, 0.2), 1)).normalized(), Vector((R.gauss(0, 1), R.gauss(0, 1), 0.2)).normalized(), S * 0.7))
    return tubes, cards


def _mesh_card_list(cards, name):
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    for c, v, n, s in cards:
        v = v - n * v.dot(n); v = v.normalized() if v.length > 1e-4 else _perp(n)
        u = n.cross(v); base = c - v * s * 0.08
        q = [base - u * s * 0.5, base + u * s * 0.5, base + u * s * 0.5 + v * s, base - u * s * 0.5 + v * s]
        mid = [q[0] + (q[3] - q[0]) * 0.5 - n * s * 0.05, q[1] + (q[2] - q[1]) * 0.5 - n * s * 0.05]   # droop
        vv = [bm.verts.new(x) for x in (q[0], q[1], mid[1], mid[0], q[3], q[2])]
        for (a_, b_, c_, d_), uvs in (((0, 1, 2, 3), ((0, 0), (1, 0), (1, .5), (0, .5))), ((3, 2, 5, 4), ((0, .5), (1, .5), (1, 1), (0, 1)))):
            f = bm.faces.new((vv[a_], vv[b_], vv[c_], vv[d_]))
            for lp, uv in zip(f.loops, uvs): lp[uvl].uv = uv
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); return me


CONIFERS = []
BROADLEAF = []
_LMAT, _BMAT = {}, {}


def _build_broadleaf():
    for kind, seed, wide in (("maple", 1, 1.0), ("maple", 2, 0.8), ("maple", 3, 1.2), ("oak", 4, 1.0), ("oak", 5, 1.25),
                             ("elm", 6, 1.0), ("elm", 7, 0.85)):
        if kind not in _LMAT: _LMAT[kind] = _leaf_mat(kind); _BMAT[kind] = _bark_mat(kind)
        tubes, twigs = grow_broadleaf(kind, seed, 12.0, wide)
        c = src_coll("bl_%s_%d" % (kind, seed))
        wood = bpy.data.objects.new("wood", _mesh_tubes(tubes, "wood_%s_%d" % (kind, seed))); wood.data.materials.append(_BMAT[kind]); c.objects.link(wood)
        lme, nc = _mesh_cards(twigs, kind, seed, 12.0)
        leaves = bpy.data.objects.new("leaves", lme); leaves.data.materials.append(_LMAT[kind]); c.objects.link(leaves)
        vz = [v.co.z for v in lme.vertices] + [v.co.z for v in wood.data.vertices]
        vx = [math.hypot(v.co.x, v.co.y) for v in lme.vertices]
        h = max(vz); w = 2 * np.percentile(vx, 95) if vx else h * 0.6
        BROADLEAF.append((c, h, w / h, kind))
        print("broadleaf", kind, seed, "h %.1f w/h %.2f cards %d" % (h, w / h, nc))

    for kind, seed in (("spruce", 21), ("spruce", 22), ("pine", 23), ("pine", 24)):
        if kind not in _LMAT: _LMAT[kind] = _leaf_mat(kind); _BMAT[kind] = _bark_mat(kind)
        tubes, cards = grow_conifer(kind, seed, 12.0)
        c = src_coll("cf_%s_%d" % (kind, seed))
        wood = bpy.data.objects.new("wood", _mesh_tubes(tubes, "wood_%s_%d" % (kind, seed))); wood.data.materials.append(_BMAT[kind]); c.objects.link(wood)
        lme = _mesh_card_list(cards, "needles_%s_%d" % (kind, seed))
        nd = bpy.data.objects.new("needles", lme); nd.data.materials.append(_LMAT[kind]); c.objects.link(nd)
        h = max(v.co.z for v in lme.vertices)
        CONIFERS.append((c, h, kind))
        print("conifer", kind, seed, "h %.1f cards %d" % (h, len(cards)))


_build_broadleaf()
