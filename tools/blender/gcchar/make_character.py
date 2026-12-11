"""Make one GLASS CITY character from a spec (our own code; Blender built-ins only).

usage: bpyenv/bin/python tools/blender/gcchar/make_character.py -- SPEC.json OUT.(blend|glb) [preview=PNG] [template=T.blend]
SPEC.json: {"name": ..., "body": {body.py params}, "head": {head.py params}, "skin": {...}, "eyes": {...}, ...}

Steps: the template (build_template.py) is loaded; every vertex is moved onto this character's signed-distance
surface (Newton steps along the field's gradient), then lightly relaxed so spacing stays even; eyeballs are placed
in the sockets; the skin is painted (skin.py); hair, clothes and the rig follow (hair.py, clothes.py, rig.py).
"""
import bpy, bmesh, sys, os, json, math
import numpy as np
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from body import body_sdf, joints
from head import eye_centres
from mesher import project_to_sdf, fix_folds

a = sys.argv[sys.argv.index("--") + 1:]
SPEC = json.load(open(a[0])); OUT = a[1]
kv = dict(x.split("=", 1) for x in a[2:] if "=" in x)
TEMPLATE = kv.get("template", os.path.join(os.environ.get("GC_CHAR_LIB", "/home/claude/gcwork/gcchar"), "template.blend"))
bp_ = SPEC.get("body", {}); hp_ = SPEC.get("head", {})

bpy.ops.wm.open_mainfile(filepath=TEMPLATE)
sc = bpy.context.scene
o = bpy.data.objects["gc_template"]; meta = json.loads(o["gc_template"])
o.name = SPEC.get("name", "character")
me = o.data
co = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)

# the template stands at the neutral proportions; first scale it to this character's height so the projection
# only has to cover shape differences, not size
J0 = joints(meta["neutral"]); J = joints(bp_)
from warp import warp
import head2
chin = J["chin"]; hs = J["hh"] / 0.23; H = J["H"]
O = np.array([0, chin[1] + 0.005, chin[2]], np.float32)        # head space origin (head2: menton level)
zc = chin[2] - 0.035 * hs
grid = np.zeros(len(me.vertices), np.int32); me.attributes["gc_grid"].data.foreach_get("value", grid)
isb = grid < 0
# the head: the landmark-fitted head2 surface for this character, on the template's grid (same vertex order)
hprm = dict(hp_); hprm.setdefault("gender", float(bp_.get("gender", 0.5)))
VH, _f, _caps, LH, EYE = head2.build(hprm, **meta.get("grid", {}))
co_h = O + VH[grid[~isb]] * hs
# the body: skeletal warp, then onto this character's body field
fb = lambda P: body_sdf(P, bp_, with_head=False)
cb = warp(co[isb], J0, J)
cb = project_to_sdf(cb, fb, iters=6)
co[isb] = cb; co[~isb] = co_h
hf = head2.field(hprm)
fh = lambda P: hf((np.asarray(P, np.float32) - O) / hs) * hs
def fn(P):
    P = np.asarray(P, np.float32)
    return np.minimum(fb(P), fh(P))
me.vertices.foreach_set("co", co.ravel()); me.update()
# relax the body (head vertices are exact), then smooth a band across the neck seam so body and head meet cleanly
bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
nb = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
P = np.array([v.co for v in bm.verts], np.float32)
band = np.abs(P[:, 2] - zc) < 0.03 * hs
wr = np.where(isb, 0.5, 0.0).astype(np.float32)
for it in range(3):
    avg = np.array([P[n].mean(0) if n else P[i] for i, n in enumerate(nb)], np.float32)
    P = P + (avg - P) * wr[:, None]
    P[isb] = project_to_sdf(P[isb], fb, iters=3)
for it in range(6):
    avg = np.array([P[n].mean(0) if n else P[i] for i, n in enumerate(nb)], np.float32)
    P[band] = P[band] * 0.4 + avg[band] * 0.6
for v, p in zip(bm.verts, P): v.co = p
print("folds left", fix_folds(bm))
bm.to_mesh(me); bm.free()
for p in me.polygons: p.use_smooth = True

# eyes (head2 places them behind the lids)
eye_objs = []
for sx in (1, -1):
    wc = Vector(O + np.array([sx * EYE[0], EYE[1], EYE[2]]) * hs)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=head2.EYE_R * hs, location=wc, segments=32, ring_count=16)
    e = bpy.context.object; e.name = "eye"; e.rotation_euler = (math.pi / 2, 0, 0)
    for p in e.data.polygons: p.use_smooth = True
    eye_objs.append(e)

import ears as EA
from skin import srgb2lin, hexrgb
ear_o = EA.build(hprm, LH, O, hs, tuple(srgb2lin(hexrgb(SPEC.get("skin", {}).get("tone", "#b98a6e")))), name=o.name + "_ears")
sys.argv = [sys.argv[0]]
import skin as SK
SK.paint(o, eye_objs, SPEC, J, hp_)
if kv.get("bake", "1") == "1":
    import bake as BK
    BK.bake_head_normals(o, hprm, O, hs, zc, res=int(SPEC.get("skin", {}).get("res", 1024)))
o["gc_spec"] = json.dumps(SPEC)
hair_o = None
if SPEC.get("hair", {}).get("style", "bald") != "bald":
    import hair as HR
    hair_o = HR.build(fn, J, SPEC["hair"], name=o.name + "_hair")
garments = []
if SPEC.get("clothes"):
    import clothes as CL
    garments = CL.build(o, fn, J, SPEC)
    deep = CL.build.deep
if kv.get("rig", "1") == "1":
    from rig import build_rig
    from body import bp as _bp
    build_rig(o, eye_objs, J, _bp(bp_, "weight"), name=o.name + "_rig", rigid=[(x, "head") for x in (hair_o, ear_o) if x])
    if garments:
        CL.attach(o, bpy.data.objects[o.name + "_rig"], garments)
if garments:
    print("hidden body faces", CL.hide_under(o, deep))

if kv.get("preview"):
    import preview_lib as PV
    PV.lookdev(kv["preview"], J)
if OUT.endswith(".blend"):
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
elif OUT.endswith(".glb"):
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_skins=True,
                              export_animations=False, export_image_format="JPEG")
print("made", SPEC.get("name"), OUT)
