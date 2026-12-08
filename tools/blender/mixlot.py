# usage: bpyenv/bin/python -I tools/blender/mixlot.py -- OUT.png CAR.blend ...   a parking lot of different cars
# (collection instances, so each copy picks its own paint and dirt)
import bpy, sys, math
a = sys.argv[sys.argv.index("--") + 1:]; out, cars = a[0], a[1:]
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
for i, path in enumerate(cars):
    with bpy.data.libraries.load(path) as (src, dst): dst.objects = [n for n in src.objects if n not in ("cam", "Camera", "ground", "sun", "Sun")]
    col = bpy.data.collections.new("car%d" % i); sc.collection.children.link(col)
    for o in dst.objects:
        if o is not None and o.type in ("MESH", "EMPTY", "CURVE") and not o.name.lower().startswith(("ground", "plane")): col.objects.link(o)
    bpy.context.view_layer.layer_collection.children[col.name].exclude = True
    e = bpy.data.objects.new("park_%d" % i, None); e.instance_type = "COLLECTION"; e.instance_collection = col
    e.location = ((i % 6) * 2.9 - 7.25, (i // 6) * 7.5 - 3.75, 0); e.rotation_euler = (0, 0, math.radians(90 if i // 6 == 0 else -90)); sc.collection.objects.link(e)
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 32
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.62, 0.75, 1)
sd = bpy.data.lights.new("sun", "SUN"); sd.energy = 4.0; so = bpy.data.objects.new("sun", sd); so.rotation_euler = (math.radians(40), 0, math.radians(30)); sc.collection.objects.link(so)
bpy.ops.mesh.primitive_plane_add(size=80); g = bpy.context.object; gm = bpy.data.materials.new("asph"); gm.use_nodes = True
gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.08, 0.08, 0.08, 1); gm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85; g.data.materials.append(gm)
cd = bpy.data.cameras.new("c"); cd.lens = 28; cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0, -17, 9.5); cam.rotation_euler = (math.radians(62), 0, 0)
sc.render.resolution_x, sc.render.resolution_y = 1600, 900; sc.render.filepath = out
bpy.ops.render.render(write_still=True)
