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
from mesher import project_to_sdf, blurred_field, fix_folds
from head import blur_weight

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
co = warp(co, J0, J)
# landmark warp of the face: the template's eyes, nose, mouth, jaw and ears go to this character's places first,
# so the projection below only has millimetres to cover (head space = (P - chin point) / head scale)
from head import landmarks, landmark_warp
_c = np.array([0, J["chin"][1] + 0.005, J["chin"][2]], np.float32); _hs = J["hh"] / 0.23
_zc = J["chin"][2] - 0.045 * _hs
_hd = co[:, 2] > _zc - 0.03
if _hd.any():
    th = np.linspace(0, 2 * np.pi, 12, endpoint=False)
    anc = np.stack([0.05 * np.cos(th), 0.03 + 0.05 * np.sin(th), np.full(12, (_zc - 0.03 - _c[2]) / _hs)], -1).astype(np.float32)
    Q = (co[_hd] - _c) / _hs
    co[_hd] = landmark_warp(Q, landmarks({}), landmarks(hp_), anc) * _hs + _c
fn0 = lambda P: body_sdf(P, bp_, hp_)
# the head and neck read a blurred copy of the field (the same feature-aware melt the template was meshed with)
chin = J["chin"]; hs = J["hh"] / 0.23; zc = chin[2] - 0.045 * hs; H = J["H"]
def hb(P):
    Ph = (P - np.array([0, chin[1] + 0.005, chin[2]], np.float32)) / hs
    return blur_weight(Ph, hp_) * np.clip((P[..., 2] - zc - 0.01) / 0.05, 0, 1)
fn = blurred_field(fn0, (-0.11 * hs, chin[1] - 0.17 * hs, zc - 0.03), (0.11 * hs, chin[1] + 0.15 * hs, H + 0.012), 0.0016, hb)
new = project_to_sdf(co, fn, iters=6)
me.vertices.foreach_set("co", new.ravel()); me.update()
# relax: a few rounds of tangential smoothing re-projected onto the surface, so stretched areas even out
bm = bmesh.new(); bm.from_mesh(me)
# relax strength per vertex: full on the body and the melted parts of the head, none at the eyes, lips, nose and
# ears (smoothing there rounds the lid openings and purses the lips)
P0 = np.array([v.co for v in bm.verts], np.float32)
Ph = (P0 - np.array([0, chin[1] + 0.005, chin[2]], np.float32)) / hs
wr = np.where(P0[:, 2] > zc, blur_weight(Ph, hp_), 1.0).astype(np.float32) * 0.5
for it in range(3):
    P = np.array([v.co for v in bm.verts], np.float32)
    nb = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts] if it == 0 else nb
    avg = np.array([P[n].mean(0) if n else P[i] for i, n in enumerate(nb)], np.float32)
    P = P + (avg - P) * wr[:, None]
    P = project_to_sdf(P, fn, iters=3)
    for v, p in zip(bm.verts, P): v.co = p
print("folds left", fix_folds(bm, fn))
bm.to_mesh(me); bm.free()
for p in me.polygons: p.use_smooth = True

# eyes
(e1, e2), er = eye_centres(hp_)
chin = J["chin"]; hs = J["hh"] / 0.23
eye_objs = []
for c in (e1, e2):
    wc = Vector((c[0] * hs, chin[1] + 0.005 + (c[1] + 0.0015) * hs, chin[2] + c[2] * hs))   # 1.5 mm back: the lids lap over the ball
    bpy.ops.mesh.primitive_uv_sphere_add(radius=er * hs * 0.97, location=wc, segments=32, ring_count=16)
    e = bpy.context.object; e.name = "eye"; e.rotation_euler = (math.pi / 2, 0, 0)
    for p in e.data.polygons: p.use_smooth = True
    eye_objs.append(e)

sys.argv = [sys.argv[0]]
import skin as SK
SK.paint(o, eye_objs, SPEC, J, hp_)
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
    build_rig(o, eye_objs, J, _bp(bp_, "weight"), name=o.name + "_rig", rigid=[(hair_o, "head")] if hair_o else [])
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
