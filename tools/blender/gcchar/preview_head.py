"""Look-dev render of the head SDF: front, three-quarter and side, with eyeballs and a plain skin shader.
usage: bpyenv/bin/python tools/blender/gcchar/preview_head.py -- OUT.png [step=0.0012] [param=value ...] [tone=#a0705a]
"""
import bpy, sys, os, math
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from head import head_sdf, eye_centres, blur_weight
from mesher import sdf_to_mesh

a = sys.argv[sys.argv.index("--") + 1:]
OUT = a[0]; kv = dict(x.split("=", 1) for x in a[1:] if "=" in x)
step = float(kv.pop("step", 0.0012)); tone = kv.pop("tone", "#b07a5e").lstrip("#")
prm = {k: float(v) for k, v in kv.items()}

v, f = sdf_to_mesh(lambda P: head_sdf(P, prm), (-0.095, -0.15, -0.12), (0.095, 0.13, 0.25), step, smooth=lambda P: blur_weight(P, prm))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
me = bpy.data.meshes.new("head"); me.from_pydata(v.tolist(), [], f.tolist()); me.update()
for p in me.polygons: p.use_smooth = True
ob = bpy.data.objects.new("head", me); sc.collection.objects.link(ob)
rgb = tuple((int(tone[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
m = bpy.data.materials.new("skin"); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = 0.5
b.inputs["Subsurface Weight"].default_value = 0.25; b.inputs["Subsurface Radius"].default_value = (0.012, 0.004, 0.0025)
me.materials.append(m)
(e1, e2), er = eye_centres(prm)
em = bpy.data.materials.new("eye"); em.use_nodes = True; N = em.node_tree.nodes; L = em.node_tree.links; eb = N["Principled BSDF"]
tc = N.new("ShaderNodeTexCoord"); gr = N.new("ShaderNodeTexGradient"); gr.gradient_type = "SPHERICAL"
mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / 0.0075, 1 / 0.0075, 1 / 0.0075)
L.new(tc.outputs["Object"], mp.inputs["Vector"])
cr = N.new("ShaderNodeValToRGB"); cr.color_ramp.elements[0].position = 0.0; cr.color_ramp.elements[0].color = (0.92, 0.9, 0.86, 1)
cr.color_ramp.elements[1].position = 0.25; cr.color_ramp.elements[1].color = (0.12, 0.06, 0.03, 1)
e3 = cr.color_ramp.elements.new(0.62); e3.color = (0.02, 0.01, 0.005, 1)
# iris disc: a gradient on the object's local -y axis (the eye looks toward -y)
sep = N.new("ShaderNodeSeparateXYZ"); L.new(tc.outputs["Object"], sep.inputs[0])
mth = N.new("ShaderNodeMath"); mth.operation = "MULTIPLY_ADD"; mth.inputs[1].default_value = -1 / er; mth.inputs[2].default_value = 0.0
L.new(sep.outputs["Y"], mth.inputs[0])
cr2 = N.new("ShaderNodeValToRGB"); el = cr2.color_ramp.elements
el[0].position = 0.80; el[0].color = (0.93, 0.91, 0.87, 1); el[1].position = 0.82; el[1].color = (0.22, 0.12, 0.05, 1)
x3 = el.new(0.95); x3.color = (0.05, 0.025, 0.01, 1); x4 = el.new(0.955); x4.color = (0.01, 0.01, 0.01, 1)
L.new(mth.outputs[0], cr2.inputs[0]); L.new(cr2.outputs[0], eb.inputs["Base Color"]); eb.inputs["Roughness"].default_value = 0.05
for c in (e1, e2):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=er, location=c, segments=32, ring_count=16)
    e = bpy.context.object; e.data.materials.append(em)
    for p in e.data.polygons: p.use_smooth = True
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.53, 0.57, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
for nm, rotd, en in (("key", (50, 0, 40), 3.5), ("fill", (70, 0, -55), 1.0), ("rim", (60, 0, 165), 2.5)):
    ld = bpy.data.lights.new(nm, "SUN"); ld.energy = en; ld.angle = 0.2; lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo)
    lo.rotation_euler = [math.radians(x) for x in rotd]
sc.render.engine = "CYCLES"; sc.cycles.samples = 24; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 520, 640
shots = []
for i, ang in enumerate((0, 35, 90)):
    cd = bpy.data.cameras.new("c"); cd.lens = 85; c = bpy.data.objects.new("c", cd); sc.collection.objects.link(c)
    t = Vector((0, 0, 0.11)); a_ = math.radians(ang)
    c.location = t + Vector((1.05 * math.sin(a_), -1.05 * math.cos(a_), 0.02))
    c.rotation_euler = (t - c.location).to_track_quat("-Z", "Y").to_euler(); sc.camera = c
    fp = OUT.replace(".png", "_%d.png" % i); sc.render.filepath = fp; bpy.ops.render.render(write_still=True); shots.append(fp)
from PIL import Image
ims = [Image.open(x) for x in shots]; o = Image.new("RGB", (sum(i.width for i in ims), ims[0].height)); x = 0
for im in ims: o.paste(im, (x, 0)); x += im.width
o.save(OUT); print("saved", OUT, len(v), "verts")
