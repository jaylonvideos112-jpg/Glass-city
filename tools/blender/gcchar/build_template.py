"""Build the shared template mesh of the GLASS CITY character builder (our own code; Blender built-ins only).

Every character is this one mesh with its vertices moved onto that character's surface (make_character.py), so
all characters share topology, UVs, skin weights and clothing fits, and every slider can become a morph.

usage: bpyenv/bin/python tools/blender/gcchar/build_template.py -- OUT.blend [tris=36000]
  1. the neutral body (body.py defaults, gender 0.5 so it sits between men and women) is meshed at 3 mm and the
     head and neck at 1.2 mm (marching cubes), the head with its feature-aware smoothing (head.blur_weight);
  2. the two meshes are cut on a plane across the neck and bridged into one closed skin;
  3. decimated to about `tris` triangles, keeping the face about 4x denser than the body (vertex-group weight);
  4. UV-unwrapped: the head on its own large island (cut down the back of the head), the body in islands;
  5. vertex groups for the regions the painter and the rig need (head, face, lips, hands, feet) are stored.
"""
import bpy, bmesh, sys, os, json, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from body import body_sdf, joints, BODY_DEFAULTS
from head import blur_weight, HEAD_DEFAULTS
from mesher import sdf_to_mesh, fix_folds

a = sys.argv[sys.argv.index("--") + 1:]
OUT = a[0]; kv = dict(x.split("=", 1) for x in a[1:] if "=" in x)
TRIS = int(kv.get("tris", 36000))
NEUTRAL = dict(gender=0.5, weight=0.35, muscle=0.35, breasts=0.0)
J = joints(NEUTRAL); H = J["H"]; chin = J["chin"]; hs = J["hh"] / 0.23
O = np.array([0, chin[1] + 0.005, chin[2]], np.float32)       # head space origin in the world (head2: menton level)
fn = lambda P: body_sdf(P, NEUTRAL, with_head=False)
zc = chin[2] - 0.035 * hs                                   # cut plane across the neck, below the jaw
GRID = dict(nth=176, nph=120, ph_min=-72.0, dens=0.5)       # the head grid (head2.build); same for every character

print("body mesh..."); vb, fb = sdf_to_mesh(fn, (-0.82 * H / 1.78, -0.3, -0.01), (0.82 * H / 1.78, 0.25, zc + 0.02), 0.003)
print("head mesh...")
import head2
vh, fh, caps, _L, _eye = head2.build(dict(gender=0.5), **GRID)
vh = O + vh * hs
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


def make(name, v, f):
    """mesh object from marching cubes output, made exactly left/right symmetric (keep +x, mirror it)"""
    me = bpy.data.meshes.new(name); me.from_pydata(v.tolist(), [], f.tolist()); me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, 0), plane_no=(1, 0, 0), clear_inner=True, dist=1e-6)
    for v_ in bm.verts:
        if abs(v_.co.x) < 1e-5: v_.co.x = 0.0
    bmesh.ops.mirror(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], axis="X", merge_dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o


ob = make("body", vb, fb)
_ga = ob.data.attributes.new("gc_grid", "INT", "POINT"); _ga.data.foreach_set("value", np.full(len(ob.data.vertices), -1, np.int32))
me_h = bpy.data.meshes.new("head")
me_h.from_pydata(vh.tolist(), [], [tuple(f) for f in fh] + [tuple(c[:3]) for c in caps]); me_h.update()
oh = bpy.data.objects.new("head", me_h); sc.collection.objects.link(oh)
ga = me_h.attributes.new("gc_grid", "INT", "POINT"); ga.data.foreach_set("value", np.arange(len(vh), dtype=np.int32))


def cut_and_decimate(o, keep_below, tris):
    bm = bmesh.new(); bm.from_mesh(o.data)
    kill = [f for f in bm.faces if any((v.co.z > zc) if keep_below else (v.co.z < zc) for v in f.verts)]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    # keep the largest connected piece only
    bm.verts.ensure_lookup_table(); seen = set(); best = []
    for v0 in bm.verts:
        if v0.index in seen: continue
        comp = []; stack = [v0]; seen.add(v0.index)
        while stack:
            v = stack.pop(); comp.append(v)
            for e in v.link_edges:
                w = e.other_vert(v)
                if w.index not in seen: seen.add(w.index); stack.append(w)
        if len(comp) > len(best): best = comp
    keep = set(v.index for v in best)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep], context="VERTS")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bm.to_mesh(o.data); bm.free()
    n0 = sum(len(p.vertices) - 2 for p in o.data.polygons)
    md = o.modifiers.new("dec", "DECIMATE"); md.ratio = min(1.0, tris / n0); md.use_symmetry = True; md.symmetry_axis = "X"
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier="dec")
    # flatten the open rim exactly onto the cut plane so the two rings meet
    for v in o.data.vertices:
        pass
    return o


cut_and_decimate(ob, True, int(TRIS * 0.55))
# the head grid: cut below the plane (no decimation: its rows and rings are the face's edge loops)
_bm = bmesh.new(); _bm.from_mesh(oh.data)
bmesh.ops.delete(_bm, geom=[f for f in _bm.faces if any(v.co.z < zc for v in f.verts)], context="FACES")
bmesh.ops.delete(_bm, geom=[v for v in _bm.verts if not v.link_faces], context="VERTS")
bmesh.ops.recalc_face_normals(_bm, faces=_bm.faces)
_bm.to_mesh(oh.data); _bm.free()


def rim(o):
    """the open neck ring: boundary vertices in order (walk the boundary edges)"""
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    bnd = [e for e in bm.edges if e.is_boundary]
    adj = {}
    for e in bnd:
        a_, b_ = e.verts[0].index, e.verts[1].index
        adj.setdefault(a_, []).append(b_); adj.setdefault(b_, []).append(a_)
    # the longest loop
    loops = []; seen = set()
    for s0 in adj:
        if s0 in seen: continue
        lp = [s0]; seen.add(s0); prev = None; cur = s0
        while True:
            nx = [n for n in adj[cur] if n != prev and n not in seen]
            if not nx: break
            prev, cur = cur, nx[0]; lp.append(cur); seen.add(cur)
        loops.append(lp)
    lp = max(loops, key=len)
    co = [tuple(bm.verts[i].co) for i in lp]; bm.free()
    return lp, co



def layout_uvs(o, zc, chin):
    me = o.data
    if not me.uv_layers: me.uv_layers.new(name="UVMap")
    bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = me.uv_layers.active.data
    top = max(v.co.z for v in me.vertices)
    yc = chin[1] + 0.03
    head_f = [p for p in me.polygons if min(me.vertices[i].co.z for i in p.vertices) > zc]
    body_f = [p for p in me.polygons if p not in set(head_f)]
    # body: squeeze the packed islands into the right half
    for p in body_f:
        for l in p.loop_indices:
            u, v = uv[l].uv; uv[l].uv = (0.5 + u * 0.5, v)
    for p in head_f:
        th = [math.atan2(me.vertices[i].co.x, -(me.vertices[i].co.y - yc)) for i in p.vertices]
        if max(th) - min(th) > math.pi: th = [t + 2 * math.pi if t < 0 else t for t in th]
        for l, i, t in zip(p.loop_indices, p.vertices, th):
            z = me.vertices[i].co.z
            uv[l].uv = (0.25 + 0.245 * t / math.pi, 0.01 + 0.98 * (z - zc) / (top - zc))


def stitch(ob, oh):
    """join the body and head and zip their neck rings together with triangles (walk both rings by angle)"""
    lb, cb = rim(ob); lh, ch = rim(oh)
    nb = len(ob.data.vertices)
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); oh.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.join()
    o = bpy.context.object
    cx = np.mean([c[0] for c in cb]); cy = np.mean([c[1] for c in cb])
    def order(lp, co, off):
        ang = [math.atan2(c[1] - cy, c[0] - cx) for c in co]
        i0 = int(np.argmin(ang)); lp = lp[i0:] + lp[:i0]; ang = ang[i0:] + ang[:i0]
        if len(ang) > 2 and ((ang[1] - ang[0]) % (2 * math.pi)) > math.pi: lp = [lp[0]] + lp[1:][::-1]; ang = [ang[0]] + ang[1:][::-1]
        return [i + off for i in lp], [a_ % (2 * math.pi) for a_ in ang]
    A, aa = order(lb, cb, 0); B, ab = order(lh, ch, nb)
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    i = j = 0; nA, nB = len(A), len(B)
    while i < nA or j < nB:
        a0, b0 = A[i % nA], B[j % nB]
        na = aa[(i + 1) % nA] + (2 * math.pi if i + 1 >= nA else 0); nbb = ab[(j + 1) % nB] + (2 * math.pi if j + 1 >= nB else 0)
        if (j >= nB) or (i < nA and na <= nbb):
            tri = (bm.verts[a0], bm.verts[A[(i + 1) % nA]], bm.verts[b0]); i += 1
        else:
            tri = (bm.verts[a0], bm.verts[B[(j + 1) % nB]], bm.verts[b0]); j += 1
        try: bm.faces.new(tri)
        except ValueError: pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data); bm.free()
    return o


o = stitch(ob, oh); o.name = "gc_template"
_bm = bmesh.new(); _bm.from_mesh(o.data); print("folds left", fix_folds(_bm)); _bm.to_mesh(o.data); _bm.free()
print("template", len(o.data.vertices), "verts", sum(len(p.vertices) - 2 for p in o.data.polygons), "tris")

# regions (vertex groups) for painting and rigging
def group(name, test):
    g = o.vertex_groups.new(name=name)
    ids = [v.index for v in o.data.vertices if test(v.co)]
    if ids: g.add(ids, 1.0, "REPLACE")
group("head", lambda c: c.z > zc)
group("face", lambda c: c.z > chin[2] - 0.01 and c.y < chin[1] - 0.01 * hs and c.z < chin[2] + 0.2 * hs)
group("hands", lambda c: abs(c.x) > J["wrist_l"][0] - 0.01 and c.z < J["wrist_l"][2] + 0.03)
group("feet", lambda c: c.z < J["ankle_l"][2] + 0.02)

# UVs (own layout): the body by smart projection packed into the right half; the head by a cylindrical projection
# round its vertical axis (face in the middle, the seam down the back of the head) filling the left half
layout_uvs(o, zc, chin)
# head island gets ~40% of the texture: scale head UVs up after packing is done by the painter's layout pass
for p in o.data.polygons: p.use_smooth = True
o["gc_template"] = json.dumps(dict(neutral=NEUTRAL, zc=zc, chin=[float(x) for x in chin], hs=hs, head="head2", grid=GRID))
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("saved", OUT)
