"""Look-dev render of head2 (the landmark-fitted head): front, three-quarter and side, plain skin + eyeballs.
usage: bpyenv/bin/python tools/blender/gcchar/preview_head2.py -- OUT.png [gender=1] [slider=value ...] [res=320]
"""
import bpy, sys, os, math
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import head2

a = sys.argv[sys.argv.index("--") + 1:]
OUT = a[0]; kv = dict(x.split("=", 1) for x in a[1:] if "=" in x)
res = int(kv.pop("res", 320)); tone = kv.pop("tone", "b07a5e"); clay = kv.pop("clay", "0") == "1"
prm = {k: float(v) for k, v in kv.items()}
V, F, caps, L, eye = head2.build(prm, nth=res, nph=int(res * 0.75))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
faces = [tuple(f) for f in F] + [(c[0], c[1], c[2]) for c in caps]
me = bpy.data.meshes.new("head"); me.from_pydata(V.tolist(), [], faces); me.update()
me.validate()
for p in me.polygons: p.use_smooth = True
ob = bpy.data.objects.new("head", me); sc.collection.objects.link(ob)
# make normals point out
bpy.context.view_layer.objects.active = ob; ob.select_set(True)
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode="OBJECT")
rgb = tuple((int(tone[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
m = bpy.data.materials.new("skin"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (*rgb, 1) if not clay else (0.6, 0.6, 0.6, 1)
b.inputs["Roughness"].default_value = 0.5
if not clay:
    b.inputs["Subsurface Weight"].default_value = 0.2; b.inputs["Subsurface Radius"].default_value = (0.012, 0.004, 0.0025)
me.materials.append(m)
import ears as EA
_eo = EA.build(prm, L, np.zeros(3), 1.0, rgb if not clay else (0.6, 0.6, 0.6))
em = bpy.data.materials.new("eye"); em.use_nodes = True; N = em.node_tree.nodes; Lk = em.node_tree.links; eb = N["Principled BSDF"]
tc = N.new("ShaderNodeTexCoord"); sep = N.new("ShaderNodeSeparateXYZ"); Lk.new(tc.outputs["Generated"], sep.inputs[0])
ramp = N.new("ShaderNodeValToRGB"); Lk.new(sep.outputs[2], ramp.inputs[0]); Lk.new(ramp.outputs[0], eb.inputs["Base Color"])
el = ramp.color_ramp.elements
el[0].position = 0.0; el[0].color = (0.85, 0.82, 0.78, 1); el[1].position = 0.905; el[1].color = (0.88, 0.86, 0.83, 1)
e3 = el.new(0.917); e3.color = (0.05, 0.03, 0.02, 1); e4 = el.new(0.93); e4.color = (0.16, 0.09, 0.05, 1)
e5 = el.new(0.972); e5.color = (0.24, 0.14, 0.07, 1); e6 = el.new(0.976); e6.color = (0.004, 0.004, 0.004, 1)
eb.inputs["Roughness"].default_value = 0.05
for s in (1, -1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=head2.EYE_R, location=(s * eye[0], eye[1], eye[2]), segments=48, ring_count=24)
    e = bpy.context.object; e.rotation_euler = (math.pi / 2, 0, 0); e.data.materials.append(em)
    for p in e.data.polygons: p.use_smooth = True
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.52, 0.55, 0.6, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
for nm, rotd, en in (("key", (55, 0, 35), 3.0), ("fill", (70, 0, -60), 1.0), ("rim", (60, 0, 160), 2.2)):
    ld = bpy.data.lights.new(nm, "SUN"); ld.energy = en; ld.angle = 0.3; lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo)
    lo.rotation_euler = [math.radians(x) for x in rotd]
sc.render.engine = "CYCLES"; sc.cycles.samples = 24; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 520, 640
cd = bpy.data.cameras.new("c"); cd.lens = 85; c = bpy.data.objects.new("c", cd); sc.collection.objects.link(c); sc.camera = c
t = Vector((0, -0.01, 0.105))
from PIL import Image
ims = []
for i, ang in enumerate((0, 35, 90)):
    r = math.radians(ang); c.location = t + Vector((0.9 * math.sin(r), -0.9 * math.cos(r), 0.02))
    c.rotation_euler = (t - c.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = "/tmp/_ph2_%d.png" % i; bpy.ops.render.render(write_still=True); ims.append(Image.open(sc.render.filepath))
out = Image.new("RGB", (520 * 3, 640))
for i, im in enumerate(ims): out.paste(im, (520 * i, 0))
out.save(OUT); print("saved", OUT, len(V))
