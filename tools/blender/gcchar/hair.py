"""Hair for the GLASS CITY character builder (our own code; Blender built-ins + numpy only).

Two layers, the way GTA IV / V heads do it:
  1. painted scalp hair on the skin texture (every style: the hairline, fades, buzz cuts, waves), skin.py calls
     scalp_paint() with each texel's head-space position;
  2. a hair mesh for styles with volume: the head's surface pushed out by a thickness that depends on the style and
     the place on the head, meshed with marching cubes inside the scalp region (afro, crop, top of a fade), or
     rows of braids following the head from the hairline to the nape (cornrows). Strands are painted along a flow
     field from the crown (straight hair) or as tight coils (afro).

Head space: (P - (0, chin_y + 0.005, chin_z)) / hs, face toward -y, chin at z = 0, top of skull about z = 0.232.
Styles: bald, buzz, waves, fade, crop, afro, cornrows. Spec keys under "hair": style, colour, length (0..1),
hairline (0 = low .. 1 = receding), fade_h (fade height), part (-1 left .. 0 none .. 1 right), rows (cornrows).
"""
import numpy as np

STYLES = ("bald", "buzz", "waves", "fade", "crop", "afro", "cornrows", "long")
CROWN = np.array([0.0, 0.045, 0.225], np.float32)
CENTRE = np.array([0.0, 0.012, 0.12], np.float32)
EAR = np.array([0.073, 0.014, 0.104], np.float32)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def hairline_z(Ph, hl=0.3):
    """height of the hairline at each point's angle round the head (0 front, pi back)"""
    th = np.abs(np.arctan2(Ph[..., 0], -(Ph[..., 1] - CENTRE[1])))
    ang = np.array([0, 0.5, 0.95, 1.35, 1.65, 2.1, 2.6, np.pi])
    zz = np.array([0.196 + 0.018 * hl, 0.19 + 0.022 * hl, 0.17 + 0.012 * hl, 0.12, 0.122, 0.1, 0.065, 0.055])
    return np.interp(th, ang, zz)


def scalp_mask(Ph, hl=0.3, soft=0.006):
    """0..1: where hair grows (above the hairline, round the ears, down the nape)"""
    m = sstep(-soft, soft, Ph[..., 2] - hairline_z(Ph, hl))
    q = np.abs(Ph[..., 0]) - EAR[0]
    de = np.sqrt(((np.abs(Ph[..., 0]) - EAR[0] + 0.006) / 0.03) ** 2 + ((Ph[..., 1] - EAR[1] - 0.004) / 0.03) ** 2 + ((Ph[..., 2] - EAR[2] - 0.004) / 0.04) ** 2)
    m = m * sstep(0.85, 1.15, de)                       # a clean gap round each ear
    m = m * sstep(-0.03, -0.005, Ph[..., 1] * 0 + (Ph[..., 2] - 0.035))   # nothing on the neck
    return m


def thickness(Ph, h):
    """hair depth (head units, ~metres) of the mesh layer at each point"""
    st = h.get("style", "crop"); L = float(h.get("length", 0.5))
    top = sstep(0.12, 0.2, Ph[..., 2])
    if st == "crop":
        return (0.002 + 0.004 * L) * (0.55 + 0.45 * top)
    if st == "long":
        return (0.007 + 0.004 * L) * (0.6 + 0.4 * top)
    if st == "fade":
        fh = 0.155 + 0.03 * float(h.get("fade_h", 0.5))
        return (0.0025 + 0.008 * L) * sstep(fh - 0.02, fh + 0.02, Ph[..., 2])
    if st == "afro":
        T = 0.022 + 0.035 * L
        # a rounded dome: fuller on top and at the temples, tucked in at the nape and over the ears
        side = sstep(0.06, 0.16, Ph[..., 2])
        return T * (0.45 + 0.55 * side)
    return np.zeros(Ph.shape[:-1], np.float32)


def cornrow_paths(h, n_pts=40):
    """centre lines of the braids in head space: rows side by side, hairline to nape over the top of the head"""
    rows = int(h.get("rows", 8))
    out = []
    for i in range(rows):
        u = (i + 0.5) / rows * 2 - 1                    # -1 .. 1 across the head
        pts = []
        for s in np.linspace(0, 1, n_pts):
            phi = -0.6 + 4.5 * s                        # front (below the hairline) over the top to the nape
            lat = u * (0.95 - 0.25 * np.cos(phi))       # rows spread at the crown, close in at front and back
            d = np.array([np.sin(lat), -np.cos(lat) * np.cos(phi), np.cos(lat) * np.sin(phi) + 0.35], np.float32)
            pts.append(d / np.linalg.norm(d))
        out.append(np.array(pts))
    return out


def hair_sdf_fn(fn_h, h):
    """the hair layer as a signed distance in head space; fn_h(Ph) is the character's skin distance in head space"""
    st = h.get("style", "crop"); hl = float(h.get("hairline", 0.3))
    if st in ("bald", "buzz", "waves"):
        return None
    if st == "cornrows":
        rad = 0.0042
        paths = []
        for dirs in cornrow_paths(h):
            pts = []
            for d in dirs:                               # march out from the centre to the skin
                r = np.linspace(0.04, 0.16, 121)[:, None] * d[None] + CENTRE
                dd = fn_h(r.astype(np.float32))
                k = int(np.argmax(dd > 0))
                pts.append(r[k] + d * 0.0015)
            pts = np.array(pts, np.float32)
            keep = scalp_mask(pts, hl, 0.001) > 0.5
            if keep.sum() > 2: paths.append(pts[keep])

        def f(Ph):
            d = np.full(Ph.shape[:-1], 1.0, np.float32)
            for pts in paths:
                for a, b in zip(pts[:-1], pts[1:]):
                    ab = b - a; t = np.clip(((Ph - a) @ ab) / (ab @ ab), 0, 1)
                    d = np.minimum(d, np.linalg.norm(Ph - (a + t[..., None] * ab), axis=-1) - rad)
            return d
        return f

    def f(Ph):
        d = fn_h(Ph)
        t = thickness(Ph, h)
        m = scalp_mask(Ph, hl, 0.004) * sstep(-0.004, 0.03, Ph[..., 2] - hairline_z(Ph, hl))   # thins out toward the hairline
        if st == "afro":
            from skin import vnoise
            t = t * (0.93 + 0.14 * vnoise(Ph, 0.012, 7)) + 0.003 * vnoise(Ph, 0.004, 3)
        out = d - t * m
        # no cut at the hairline: the layer thins to nothing on the skin and its texture fades out there
        if st == "long":
            # the fall of the hair: the head's own cross-section at ear level hangs straight down as a curtain
            # (so it follows the head's shape), kept behind the face and the jaw, cut level at the ends
            L = float(h.get("length", 0.5))
            zr = 0.115
            Pz = Ph.copy(); Pz[..., 2] = np.maximum(Pz[..., 2], zr)
            td = 0.011 + 0.006 * L
            dr = fn_h(Pz) - td
            yf = np.interp(Ph[..., 2], [0.0, 0.06, 0.11, 0.2], [0.012, 0.0, -0.03, -0.03])
            dr = np.maximum(dr, (yf - Ph[..., 1]) * 1.0)
            dr = np.maximum(dr, (-0.03 - 0.1 * L) - Ph[..., 2])
            dr = np.maximum(dr, Ph[..., 2] - 0.2)
            out = np.minimum(out, dr)
        return out
    return f


def strand_value(Ph, N, h):
    """0..1 strand pattern for the hair texture: streaks along the flow from the crown, or coils for an afro"""
    from skin import vnoise
    st = h.get("style", "crop")
    if st in ("afro",):
        return 0.55 * vnoise(Ph, 0.0016, 1) + 0.3 * vnoise(Ph, 0.0045, 2) + 0.15
    v = Ph - CROWN
    az = np.arctan2(v[..., 0], v[..., 1] + 1e-6)
    r = np.linalg.norm(v, axis=-1)
    Q = np.stack([az * 0.12 / 0.0007, r / 0.02, np.zeros_like(r)], -1)
    if st == "cornrows":                                 # braid weave: diagonal bumps along each row
        Q = np.stack([Ph[..., 0] / 0.0008, (Ph[..., 1] + Ph[..., 2]) / 0.004, np.zeros_like(r)], -1)
    return 0.6 * vnoise(Q, 1.0, 5) + 0.4 * vnoise(Q * np.array([0.3, 0.5, 1], np.float32), 1.0, 6)


def scalp_paint(Ph, h, hair_rgb):
    """(alpha, rgb) of hair painted on the skin: the hairline, short hair under the mesh, buzz cuts, fades, waves"""
    from skin import vnoise
    st = h.get("style", "crop"); hl = float(h.get("hairline", 0.3))
    if st == "bald":
        return np.zeros(Ph.shape[:-1], np.float32), hair_rgb
    m = scalp_mask(Ph, hl, 0.004)
    dots = sstep(0.35, 0.75, vnoise(Ph, 0.0007, 11))
    a = m * (0.55 + 0.35 * dots)
    if st == "fade":
        fh = 0.155 + 0.03 * float(h.get("fade_h", 0.5))
        a = a * (0.25 + 0.75 * sstep(0.06, fh, Ph[..., 2]))
    if st == "waves":                                    # 360 waves: rings round the crown
        r = np.linalg.norm(Ph - CROWN, axis=-1)
        a = a * (0.7 + 0.3 * np.sin(r / 0.0055 * 2 * np.pi + 2.0 * vnoise(Ph, 0.02, 4)))
    if st in ("afro", "crop", "cornrows"):
        a = np.maximum(a, m * 0.9)
    return np.clip(a, 0, 0.95).astype(np.float32), hair_rgb


def build(fn, J, h, name="hair", res=1024):
    """make the hair mesh object for spec h (or None for painted-only styles); fn = the character's skin field
    in world space (make_character.py). Returns the Blender object, textured and smooth-shaded."""
    import bpy, bmesh
    from mesher import sdf_to_mesh
    from skin import raster, srgb2lin, hexrgb
    chin = J["chin"]; hs = J["hh"] / 0.23
    c = np.array([0, chin[1] + 0.005, chin[2]], np.float32)
    fn_h = lambda Ph: fn(Ph * hs + c) / hs
    f = hair_sdf_fn(fn_h, h)
    if f is None: return None
    big = 0.17 if h.get("style") == "afro" else 0.12
    zlo = -0.15 if h.get("style") == "long" else 0.03
    v, tri = sdf_to_mesh(f, (-big, -0.14, zlo), (big, 0.17 if big > 0.12 else 0.15, 0.24 + (0.07 if big > 0.12 else 0.02)), 0.0022)
    # drop the inside of the shell (under the skin), keep the outer surface
    inner = fn_h(v.astype(np.float32)) < 0.0012
    keepf = ~inner[tri].all(1)
    tri = tri[keepf]
    me = bpy.data.meshes.new(name); me.from_pydata((v * hs + c).tolist(), [], tri.tolist()); me.update()
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    n0 = len(me.polygons); target = 7000 if h.get("style") in ("afro", "long") else 4500
    if n0 > target:
        md = o.modifiers.new("dec", "DECIMATE"); md.ratio = target / n0; md.use_symmetry = True; md.symmetry_axis = "X"
        bpy.ops.object.modifier_apply(modifier="dec")
    bm = bmesh.new(); bm.from_mesh(me)
    from mesher import fix_folds
    fix_folds(bm); bm.to_mesh(me); bm.free()
    # UVs: cylindrical round the vertical axis (seam at the back), v by height
    uvl = me.uv_layers.new(name="UVMap")
    co = np.array([vv.co for vv in me.vertices], np.float32)
    Ph = (co - c) / hs
    th = np.arctan2(Ph[:, 0], -(Ph[:, 1] - CENTRE[1]))
    u = 0.5 + th / (2 * np.pi); vv_ = (Ph[:, 2] + 0.15) / 0.45
    for poly in me.polygons:
        us = [u[me.loops[li].vertex_index] for li in poly.loop_indices]
        wrap = max(us) - min(us) > 0.5
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index; uu = u[vi]
            if wrap and uu < 0.5: uu += 1.0
            uvl.data[li].uv = ((uu - 0.0) * 0.98, vv_[vi])
    for p in me.polygons: p.use_smooth = True
    # paint the strands
    pos, nrm, cov = raster(me, res)
    Hq = (pos - c) / hs
    base = srgb2lin(hexrgb(h.get("colour", "#1c140e")))
    sv = strand_value(Hq, nrm, h)
    col = base[None, None] * (0.3 + 1.4 * sv[..., None] ** 1.5)
    ao = np.clip(0.55 + 0.45 * sstep(0.0, 0.012, fn_h(Hq) - 0.0), 0, 1)        # darker near the scalp
    col = col * ao[..., None]
    from scipy import ndimage
    idx = ndimage.distance_transform_edt(~cov, return_distances=False, return_indices=True); col = col[tuple(idx)]
    # alpha: the hair thins out to nothing at its edges (hairline, the bottom of a fade), broken up by strands
    hl = float(h.get("hairline", 0.3))
    edge = sstep(0.0, 0.014, Hq[..., 2] - hairline_z(Hq, hl))
    if h.get("style") == "fade":
        fh = 0.155 + 0.03 * float(h.get("fade_h", 0.5))
        edge = edge * sstep(fh - 0.018, fh + 0.012, Hq[..., 2])
    if h.get("style") == "long":                       # the hanging part is solid down to its (feathered) ends
        Lh = float(h.get("length", 0.5)); zb = -0.03 - 0.1 * Lh
        hang = sstep(0.004, 0.008, fn_h(Hq))
        edge = np.maximum(edge, hang * sstep(zb, zb + 0.03, Hq[..., 2]))
    else:
        edge = edge * (Hq[..., 2] > 0.0) + (Hq[..., 2] <= 0.0)
    from skin import vnoise as _vn
    alpha = np.clip((edge - 0.55 * _vn(Hq, 0.0012, 21) - 0.15) * 5.0, 0, 1)
    alpha = alpha[tuple(idx)]
    img = bpy.data.images.new(name + "_albedo", res, res, alpha=True)
    img.pixels.foreach_set(np.concatenate([np.clip(col, 0, 1) ** (1 / 2.2), alpha[..., None]], -1).astype(np.float32).ravel())
    img.pack()
    m = bpy.data.materials.new(name); m.use_nodes = True; N = m.node_tree.nodes; b = N["Principled BSDF"]
    t = N.new("ShaderNodeTexImage"); t.image = img; m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
    m.node_tree.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    try: m.surface_render_method = "DITHERED"
    except Exception: pass
    b.inputs["Roughness"].default_value = 0.8 if h.get("style") == "afro" else 0.68
    b.inputs["Specular IOR Level"].default_value = 0.35
    me.materials.append(m)
    return o
