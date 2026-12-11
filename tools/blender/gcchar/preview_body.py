"""Look-dev render of a whole body (body.py): front, three-quarter and side, plain clay skin.
usage: bpyenv/bin/python tools/blender/gcchar/preview_body.py -- OUT.png [step=0.004] [param=value ...]
"""
import bpy, sys, os, math
import numpy as np
from mathutils import Vector
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from body import body_sdf, joints
from head import eye_centres
from mesher import sdf_to_mesh

a = sys.argv[sys.argv.index("--") + 1:]
OUT = a[0]; kv = dict(x.split("=", 1) for x in a[1:] if "=" in x)
step = float(kv.pop("step", 0.004)); tone = kv.pop("tone", "#b07a5e").lstrip("#")
prm = {k: float(v) for k, v in kv.items()}

J = joints(prm)
v, f = sdf_to_mesh(lambda P: body_sdf(P, prm), (-0.82 * J["H"] / 1.78, -0.3, -0.01), (0.82 * J["H"] / 1.78, 0.25, J["H"] + 0.02), step)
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
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.53, 0.57, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
for nm, rotd, en in (("key", (50, 0, 40), 3.5), ("fill", (70, 0, -55), 1.0), ("rim", (60, 0, 165), 2.5)):
    ld = bpy.data.lights.new(nm, "SUN"); ld.energy = en; ld.angle = 0.2; lo = bpy.data.objects.new(nm, ld); sc.collection.objects.link(lo)
    lo.rotation_euler = [math.radians(x) for x in rotd]
sc.render.engine = "CYCLES"; sc.cycles.samples = 24; sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 420, 760
shots = []
for i, ang in enumerate((0, 35, 90)):
    cd = bpy.data.cameras.new("c"); cd.lens = 50; c = bpy.data.objects.new("c", cd); sc.collection.objects.link(c)
    t = Vector((0, 0, J['H'] / 2)); a_ = math.radians(ang)
    c.location = t + Vector((4.0 * math.sin(a_), -4.0 * math.cos(a_), 0.1))
    c.rotation_euler = (t - c.location).to_track_quat("-Z", "Y").to_euler(); sc.camera = c
    fp = OUT.replace(".png", "_%d.png" % i); sc.render.filepath = fp; bpy.ops.render.render(write_still=True); shots.append(fp)
from PIL import Image
ims = [Image.open(x) for x in shots]; o = Image.new("RGB", (sum(i.width for i in ims), ims[0].height)); x = 0
for im in ims: o.paste(im, (x, 0)); x += im.width
o.save(OUT); print("saved", OUT, len(v), "verts")
