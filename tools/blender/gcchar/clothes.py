"""Clothes for the GLASS CITY character builder (our own code; Blender built-ins + numpy only).

Every garment is a piece of the character's own skin: the template vertices in the garment's region (found from the
skeleton: torso, arm and leg segments, with hems at set places along them) are copied, smoothed so the cloth hides
the body's small forms, pushed out past the skin by the garment's thickness and looseness, and painted. Because a
garment shares the body's vertex order, it shares its UVs and its skin weights (copied after rigging), so it moves
with the body with no extra fitting. Body skin fully under clothes is deleted (no poke-through, fewer triangles).

Spec "clothes": a list of garments, each {"type": ..., "colour": "#rrggbb", ...}:
  tshirt (sleeve 0.5 = short), longsleeve, hoodie, tank, jacket (open, loose), jeans, pants, shorts, sneakers, boots
Common keys: colour, colour2 (trim / sole), loose (0..1), sleeve (arms: 0 = none .. 2 = wrist), length (legs:
0 = hip .. 2 = ankle), hem (shirt hem, metres below the waist).
"""
import numpy as np


def seg_t(P, a, b):
    ab = b - a; t = np.clip(((P - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
    return t, np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def parts(P, J):
    """label each vertex: 0 head, 1 torso, 2 left arm, 3 right arm, 4 left leg, 5 right leg; with the arm / leg
    position along the limb (0 shoulder/hip, 1 elbow/knee, 2 wrist/ankle, 3 hand/toe)"""
    hs = J["hh"] / 0.23
    zc = J["chin"][2] - 0.045 * hs
    lab = np.ones(len(P), np.int32); pos = np.zeros(len(P), np.float32)
    best = np.full(len(P), 9.0, np.float32)
    # torso: a thick spine segment
    t, d = seg_t(P, J["pelvis"] - np.array([0, 0, 0.05]), J["neck_base"]); dt = d - 0.16 * J["H"] / 1.78
    best = dt.copy()
    for li, s in ((2, "l"), (3, "r")):
        chain = [J["shoulder_" + s], J["elbow_" + s], J["wrist_" + s], J["hand_" + s]]
        for k in range(3):
            t, d = seg_t(P, chain[k], chain[k + 1]); d = d - 0.045
            m = d < best; best[m] = d[m]; lab[m] = li; pos[m] = k + t[m]
    for li, s in ((4, "l"), (5, "r")):
        chain = [J["hip_" + s], J["knee_" + s], J["ankle_" + s], J["toe_" + s]]
        for k in range(3):
            t, d = seg_t(P, chain[k], chain[k + 1]); d = d - (0.07 if k == 0 else 0.05)
            m = d < best; best[m] = d[m]; lab[m] = li; pos[m] = k + t[m]
    lab[P[:, 2] > zc] = 0
    return lab, pos


def region(gt, lab, pos, P, J):
    """0/1 mask of the vertices one garment covers"""
    ty = gt["type"]
    pz, wz = J["pelvis"][2], J["waist"][2]
    nb = J["neck_base"]
    torso = lab == 1; arms = (lab == 2) | (lab == 3); legs = (lab == 4) | (lab == 5)
    if ty in ("tshirt", "longsleeve", "hoodie", "tank", "jacket"):
        sl = gt.get("sleeve", {"tshirt": 0.45, "longsleeve": 1.97, "hoodie": 1.97, "tank": 0.0, "jacket": 1.97}[ty])
        hem = pz - gt.get("hem", 0.07 if ty != "jacket" else 0.1)
        # neckline: round collar (lower at the front); a tank top also opens at the arms
        nr = 0.075 if ty != "tank" else 0.085
        dn = np.sqrt((P[:, 0] / 1.0) ** 2 + ((P[:, 1] - nb[1]) / (1.3 if ty != "hoodie" else 1.0)) ** 2)
        front = (P[:, 1] < nb[1]).astype(np.float32)
        neck_ok = ~((P[:, 2] > nb[2] - 0.012 - 0.014 * front) & (dn < nr - 0.012))
        m = (torso & (P[:, 2] > hem) & neck_ok) | (arms & (pos < sl))
        if ty == "tank":
            m &= ~(np.abs(P[:, 0]) > np.abs(J["shoulder_l"][0]) - 0.055)
        if ty == "hoodie":           # the hood lies on the shoulders behind the neck
            m |= (lab == 0) & False
        return m
    if ty in ("jeans", "pants", "shorts"):
        ln = gt.get("length", {"jeans": 1.97, "pants": 1.97, "shorts": 0.85}[ty])
        top = pz + gt.get("rise", 0.06)
        return (torso & (P[:, 2] < top)) | (legs & (pos < ln))
    if ty in ("sneakers", "boots"):
        cuff = 1.93 if ty == "sneakers" else 1.65
        return legs & (pos >= cuff)
    return np.zeros(len(P), bool)


def build(o, fn, J, spec, sink=0.012):
    """add the garments in spec["clothes"] to body object o; returns [(garment object, body vertex indices)]
    and deletes body faces hidden under them. fn: the character's skin field (world space)."""
    import bpy, bmesh
    from mesher import project_to_sdf
    from skin import raster, vnoise, srgb2lin, hexrgb
    me = o.data
    P = np.array([v.co for v in me.vertices], np.float32)
    N = np.array([v.normal for v in me.vertices], np.float32)
    lab, pos = parts(P, J)
    ev = np.zeros(len(me.edges) * 2, np.int64); me.edges.foreach_get("vertices", ev); ev = ev.reshape(-1, 2)
    nb_list = [[] for _ in range(len(P))]
    for a_, b_ in ev: nb_list[a_].append(b_); nb_list[b_].append(a_)
    covered = np.zeros(len(P), np.int32)
    out = []
    layer = 0
    ORDER = {"sneakers": 0, "boots": 0, "shorts": 1, "pants": 1, "jeans": 1, "tank": 2, "tshirt": 2, "longsleeve": 2,
             "hoodie": 3, "jacket": 4}
    for gt in sorted(spec.get("clothes", []), key=lambda g_: ORDER.get(g_["type"], 2)):   # inner layers first
        mask = region(gt, lab, pos, P, J)
        if mask.sum() < 10: continue
        layer += 1
        ty = gt["type"]
        loose = float(gt.get("loose", {"jacket": 0.7, "hoodie": 0.6}.get(ty, 0.3)))
        off = {"sneakers": 0.011, "boots": 0.012}.get(ty, 0.0025 + 0.003 * ORDER.get(ty, 2)) + 0.012 * loose * (ty not in ("sneakers", "boots"))
        idx = np.nonzero(mask)[0]
        Q = P + N * off
        # smooth inside the garment so the cloth drapes over the small forms of the body
        sub = set(idx.tolist())
        shoe = ty in ("sneakers", "boots")
        edge_v = {i for i in idx if any(not mask[j] for j in nb_list[i])}      # the hem stays where it was cut
        it = (12 + int(12 * loose) + (10 if ORDER.get(ty, 2) >= 2 else 0)) if not shoe else 40
        for k_ in range(it):
            Qn = Q.copy()
            for i in idx:
                if i in edge_v: continue
                nb = [j for j in nb_list[i] if j in sub]
                if nb: Qn[i] = Q[i] * 0.4 + Q[nb].mean(0) * 0.6
            Q = Qn
            if shoe and k_ < it - 3: continue          # shoes bridge the toes: smooth first, push out at the end
            # keep it outside the skin by at least the base thickness
            d = fn(Q[idx]); low = d < off * 0.6
            if low.any():
                Q[idx[low]] += N[idx[low]] * (off * 0.6 - d[low])[:, None]
        if ty in ("sneakers", "boots"):          # a flat sole under the foot
            sole = Q[idx, 2] < 0.03
            Q[idx[sole], 2] = np.minimum(Q[idx[sole], 2], 0.0) - sink
        # the garment mesh: faces whose vertices are all in the region
        bm = bmesh.new(); bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        oid = bm.verts.layers.int.new("gc_src")
        for v in bm.verts: v.co = Q[v.index]; v[oid] = v.index
        kill = [f for f in bm.faces if not all(mask[v.index] for v in f.verts)]
        bmesh.ops.delete(bm, geom=kill, context="FACES")
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
        # remember which body vertex each garment vertex came from (bmesh keeps order of the survivors)
        gme = bpy.data.meshes.new(o.name + "_" + ty)
        bm.verts.index_update()
        src = np.array([v[oid] for v in bm.verts], np.int64)
        bm.to_mesh(gme); bm.free()
        _smooth_hems(gme)
        gme.materials.clear()
        for p in gme.polygons: p.material_index = 0
        g = bpy.data.objects.new(gme.name, gme); bpy.context.scene.collection.objects.link(g)
        for p in gme.polygons: p.use_smooth = True
        _paint(g, gt, J, raster, vnoise, srgb2lin, hexrgb)
        out.append((g, src))
        covered[idx] = np.maximum(covered[idx], 1)
    # body faces deep under the clothes (all vertices covered, and their neighbours too) are deleted later by
    # hide_under(), after the rig has copied weights by vertex index
    deep = covered.astype(bool)
    for _ in range(4):
        deep = deep & np.array([all(deep[j] for j in nb) if nb else False for nb in nb_list])
    # and keep the skin near any garment edge (hems, cuffs, collars), so no gap opens between garments
    if out:
        from scipy.spatial import cKDTree
        edge = []
        for g, src in out:
            gm = g.data
            ev2 = np.zeros(len(gm.edges) * 2, np.int64); gm.edges.foreach_get("vertices", ev2); ev2 = ev2.reshape(-1, 2)
            cnt = {}
            for f in gm.polygons:
                vs = list(f.vertices)
                for a_, b_ in zip(vs, vs[1:] + vs[:1]):
                    k = (min(a_, b_), max(a_, b_)); cnt[k] = cnt.get(k, 0) + 1
            bv = sorted({i for k, c in cnt.items() if c == 1 for i in k})
            edge += [P[src[i]] for i in bv]
        if edge:
            near = cKDTree(np.array(edge)).query_ball_point(P, 0.05, return_length=True) > 0
            deep &= ~near
    build.deep = deep
    return out


def _smooth_hems(me, iters=60):
    """even out the open edges (hems, cuffs, collar): 1D smoothing along each boundary loop"""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    bnd = [v for v in bm.verts if any(e.is_boundary for e in v.link_edges)]
    nbs = {v.index: [e.other_vert(v) for e in v.link_edges if e.is_boundary] for v in bnd}
    for it in range(iters * 2):               # Taubin smoothing (lambda / mu): evens the edge without shrinking loops
        lam = 0.5 if it % 2 == 0 else -0.53
        new = {}
        for v in bnd:
            n = nbs[v.index]
            if len(n) == 2: new[v.index] = v.co + ((n[0].co + n[1].co) * 0.5 - v.co) * lam
        for v in bnd:
            if v.index in new: v.co = new[v.index]
    # and one ring in, so the hem's neighbours follow
    ring = set()
    for v in bnd:
        for e in v.link_edges:
            w = e.other_vert(v)
            if w not in bnd: ring.add(w)
    for _ in range(3):
        for w in ring:
            ns = [e.other_vert(w).co for e in w.link_edges]
            w.co = w.co * 0.5 + sum(ns, w.co * 0) / len(ns) * 0.5
    bm.to_mesh(me); bm.free()


def _paint(g, gt, J, raster, vnoise, srgb2lin, hexrgb, res=1024):
    import bpy
    ty = gt["type"]
    me = g.data
    pos, nrm, cov = raster(me, res)
    c1 = srgb2lin(hexrgb(gt.get("colour", {"jeans": "#3a4a68", "sneakers": "#e8e6e0", "boots": "#5a3a22"}.get(ty, "#5a6270"))))
    c2 = srgb2lin(hexrgb(gt.get("colour2", {"sneakers": "#f4f2ee", "boots": "#2a1a10"}.get(ty, "#202020"))))
    col = np.broadcast_to(c1, pos.shape).copy()
    rough = np.full(pos.shape[:2], 0.85, np.float32)
    if ty in ("jeans",):
        tw = 0.5 + 0.5 * np.sin((pos[..., 2] * 1.0 + pos[..., 0] * 0.6 + pos[..., 1] * 0.6) / 0.0009)   # twill
        fade = vnoise(pos, 0.05, 3)
        col = col * (0.85 + 0.12 * tw[..., None]) * (0.9 + 0.25 * fade[..., None])
        # lighter wear on the thighs and knees
        for s in ("l", "r"):
            for jn, r in (("knee_" + s, 0.06), ):
                d = np.linalg.norm(pos - J[jn][None, None] + np.array([0, 0.04, 0]), axis=-1)
                col = col * (1 + 0.35 * np.clip(1 - d / r, 0, 1) ** 2)[..., None]
    elif ty in ("sneakers", "boots"):
        sole = pos[..., 2] < 0.012
        col[sole] = c2
        rough[sole] = 0.6
        col = col * (0.92 + 0.1 * vnoise(pos, 0.002, 4))[..., None]
    else:   # knits: fine jersey noise, slightly darker toward the hems
        col = col * (0.9 + 0.12 * vnoise(pos, 0.0012, 5) + 0.05 * vnoise(pos, 0.01, 6))[..., None]
    from scipy import ndimage
    ix = ndimage.distance_transform_edt(~cov, return_distances=False, return_indices=True)
    col = col[tuple(ix)]; rough = rough[tuple(ix)]
    img = bpy.data.images.new(g.name + "_albedo", res, res, alpha=False)
    img.pixels.foreach_set(np.concatenate([np.clip(col, 0, 1) ** (1 / 2.2), np.ones(col.shape[:2] + (1,), np.float32)], -1).astype(np.float32).ravel())
    img.pack()
    m = bpy.data.materials.new(g.name); m.use_nodes = True; nd = m.node_tree.nodes; b = nd["Principled BSDF"]
    t = nd.new("ShaderNodeTexImage"); t.image = img; m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = float(rough.mean())
    b.inputs["Sheen Weight"].default_value = 0.3 if ty not in ("sneakers", "boots") else 0.0
    m.use_backface_culling = False
    me.materials.append(m)


def attach(body, rig, garments):
    """after rigging: give each garment its body vertices' weights (same original vertex index) and the armature"""
    bw = {}
    for v in body.data.vertices:
        for gr in v.groups:
            bw.setdefault(v.index, []).append((body.vertex_groups[gr.group].name, gr.weight))
    for g, src in garments:
        for k, si in enumerate(src):
            for nm, w in bw.get(int(si), []):
                vg = g.vertex_groups.get(nm) or g.vertex_groups.new(name=nm)
                vg.add([k], w, "REPLACE")
        md = g.modifiers.new("rig", "ARMATURE"); md.object = rig
        g.parent = rig


def hide_under(body, deep):
    """delete the body faces whose vertices are all deep under clothes"""
    import bmesh
    bm = bmesh.new(); bm.from_mesh(body.data); bm.verts.ensure_lookup_table()
    kill = [f for f in bm.faces if all(deep[v.index] for v in f.verts)]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(body.data); bm.free()
    return len(kill)
